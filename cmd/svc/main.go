// Command svc is the GrayBench test backend (task P-M1.3): --role=service serves the four request classes of
// deploy/classes.yaml on distinct real resources; --role=depstub runs the dependency stub. Flags and wiring only; the
// logic is in internal/svc. Unknown flags, and flags that do not belong to the chosen role, are errors.
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"log/slog"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"runtime"
	"syscall"
	"time"

	"graybench/internal/classes"
	"graybench/internal/faultd"
	"graybench/internal/svc"
)

// version is set at build time (-ldflags "-X main.version=…", make images).
var version = "dev"

// Exit codes.
const (
	exitOK    = 0
	exitError = 1
	exitUsage = 2
)

// Fixed pod-local Toxiproxy settings (P-M1.3 step 4): API on 127.0.0.1:8474, proxy "dep".
const (
	toxiproxyAPI   = "http://127.0.0.1:8474"
	toxiproxyProxy = "dep"
)

const (
	roleService = "service"
	roleDepstub = "depstub"
)

// options are the parsed and validated flags.
type options struct {
	role           string
	classesPath    string
	listen         string
	adminListen    string // reserved for faultd (P-M1.5): validated, not opened
	faultTokenFile string
	concurrency    int
	dbDSNFile      string
	depURL         string
	cacheCapacity  int
	echoPod        bool
	feedbackMode   string
	dataDir        string
	listBaseRows   int64
	searchBaseIter int64
	depBaseDelayMs float64
	headerLog      bool
	headerKeyFile  string
	showVersion    bool
}

// roleFlags lists the flags that only one role accepts (the others apply to both or are generic).
var roleFlags = map[string]string{
	"classes": roleService, "admin-listen": roleService, "concurrency": roleService, "db-dsn-file": roleService,
	"dep-url": roleService, "cache-capacity": roleService, "echo-pod": roleService, "feedback": roleService,
	"data-dir": roleService, "list-base-rows": roleService, "search-base-iters": roleService,
	"fault-token-file": roleService,
	"debug-header-log": roleService, "debug-header-key-file": roleService,
	"dep-base-delay-ms": roleDepstub,
}

func parseFlags(args []string, stderr io.Writer) (options, error) {
	var o options
	fs := flag.NewFlagSet("svc", flag.ContinueOnError)
	fs.SetOutput(stderr)
	fs.StringVar(&o.role, "role", roleService, "service | depstub")
	fs.StringVar(&o.classesPath, "classes", "", "class table (deploy/classes.yaml); required for --role=service")
	fs.StringVar(&o.listen, "listen", ":8080", "HTTP listen address")
	fs.StringVar(&o.adminListen, "admin-listen", "127.0.0.1:9091", "faultd admin address (reserved for P-M1.5; not opened)")
	fs.StringVar(&o.faultTokenFile, "fault-token-file", "/var/run/graybench/faultd-token/token", "mounted faultd bearer-token file")
	fs.IntVar(&o.concurrency, "concurrency", 8, "admission semaphore size C")
	fs.StringVar(&o.dbDSNFile, "db-dsn-file", "", "file holding the Postgres DSN (from Secret graybench/postgres-auth); required for --role=service")
	fs.StringVar(&o.depURL, "dep-url", "http://127.0.0.1:20001", "dependency link (the pod's Toxiproxy proxy)")
	fs.IntVar(&o.cacheCapacity, "cache-capacity", 0, "read LRU capacity in entries; 0 = classes.yaml params.lru_capacity")
	fs.BoolVar(&o.echoPod, "echo-pod", false, "echo the pod UID in x-graybench-pod (testbed only)")
	fs.StringVar(&o.feedbackMode, "feedback", "off", "receipt delivery: off | header | log | both")
	fs.StringVar(&o.dataDir, "data-dir", "", "directory for run data (required by log and both modes)")
	fs.Int64Var(&o.listBaseRows, "list-base-rows", 0, "calibration: list rows at mean work (≥ 1); required for --role=service")
	fs.Int64Var(&o.searchBaseIter, "search-base-iters", 0, "calibration: search SHA-256 rounds at mean work (≥ 1); required for --role=service")
	fs.Float64Var(&o.depBaseDelayMs, "dep-base-delay-ms", 0, "calibration: depstub base delay in ms (> 0); required for --role=depstub")
	fs.BoolVar(&o.headerLog, "debug-header-log", false, "TESTBED: log received header names with HMAC'd values to <data-dir>/<GRAYBENCH_RUN_ID>/svc-headers-<POD_UID>.jsonl (AT-I01/AT-I09 ITs; off by default)")
	fs.StringVar(&o.headerKeyFile, "debug-header-key-file", "", "per-run HMAC key file for --debug-header-log")
	fs.BoolVar(&o.showVersion, "version", false, "print the version and exit")
	if err := fs.Parse(args); err != nil {
		return o, err
	}
	if o.showVersion {
		return o, nil
	}
	if fs.NArg() != 0 {
		return o, fmt.Errorf("unexpected arguments %q", fs.Args())
	}
	if o.role != roleService && o.role != roleDepstub {
		return o, fmt.Errorf("--role=%q: want %s or %s", o.role, roleService, roleDepstub)
	}
	var wrong []string
	fs.Visit(func(f *flag.Flag) {
		if r, ok := roleFlags[f.Name]; ok && r != o.role {
			wrong = append(wrong, "--"+f.Name)
		}
	})
	if len(wrong) > 0 {
		return o, fmt.Errorf("flags %v do not apply to --role=%s", wrong, o.role)
	}
	if err := checkAddr("--listen", o.listen); err != nil {
		return o, err
	}
	if o.role == roleDepstub {
		if !(o.depBaseDelayMs > 0) || o.depBaseDelayMs > 60_000 {
			return o, errors.New("--dep-base-delay-ms must be in (0, 60000]")
		}
		return o, nil
	}
	if err := checkAddr("--admin-listen", o.adminListen); err != nil {
		return o, err
	}
	host, _, err := net.SplitHostPort(o.adminListen)
	if err != nil || host != "127.0.0.1" {
		return o, errors.New("--admin-listen must be 127.0.0.1:port")
	}
	switch {
	case o.classesPath == "":
		return o, errors.New("--classes is required")
	case o.dbDSNFile == "":
		return o, errors.New("--db-dsn-file is required")
	case o.concurrency < 1:
		return o, errors.New("--concurrency must be ≥ 1")
	case o.cacheCapacity < 0:
		return o, errors.New("--cache-capacity must be ≥ 0")
	case o.listBaseRows < 1:
		return o, errors.New("--list-base-rows must be ≥ 1")
	case o.searchBaseIter < 1:
		return o, errors.New("--search-base-iters must be ≥ 1")
	}
	if u, err := url.Parse(o.depURL); err != nil || u.Scheme != "http" || u.Host == "" || (u.Path != "" && u.Path != "/") {
		return o, fmt.Errorf("--dep-url=%q: want http://host:port", o.depURL)
	}
	mode, err := svc.ParseFeedbackMode(o.feedbackMode)
	if err != nil {
		return o, err
	}
	if (mode == svc.FeedbackLog || mode == svc.FeedbackBoth) && o.dataDir == "" {
		return o, fmt.Errorf("--feedback=%s requires --data-dir", mode)
	}
	if o.headerLog && (o.dataDir == "" || o.headerKeyFile == "") {
		return o, errors.New("--debug-header-log requires --data-dir and --debug-header-key-file")
	}
	if o.dataDir != "" {
		st, err := os.Stat(o.dataDir)
		if err != nil || !st.IsDir() {
			return o, fmt.Errorf("--data-dir=%q is not a directory", o.dataDir)
		}
	}
	return o, nil
}

func checkAddr(name, addr string) error {
	if _, port, err := net.SplitHostPort(addr); err != nil || port == "" {
		return fmt.Errorf("%s=%q: want host:port", name, addr)
	}
	return nil
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	code := run(ctx, os.Args[1:], os.Stdout, os.Stderr, os.Getenv)
	stop()
	os.Exit(code)
}

func run(ctx context.Context, args []string, stdout, stderr io.Writer, getenv func(string) string) int {
	o, err := parseFlags(args, stderr)
	if err != nil {
		if !errors.Is(err, flag.ErrHelp) {
			_, _ = fmt.Fprintln(stderr, "svc:", err)
		}
		return exitUsage
	}
	if o.showVersion {
		_, _ = fmt.Fprintln(stdout, version)
		return exitOK
	}
	log := slog.New(slog.NewJSONHandler(stderr, nil)).With("component", "svc", "role", o.role, "version", version,
		"gomaxprocs", runtime.GOMAXPROCS(0))
	if err := serve(ctx, o, getenv, log); err != nil {
		log.Error("exit", "err", err.Error())
		return exitError
	}
	return exitOK
}

func serve(ctx context.Context, o options, getenv func(string) string, log *slog.Logger) (retErr error) {
	var handler http.Handler
	writeTimeout := 10 * time.Second
	if o.role == roleDepstub {
		d, err := svc.NewDepStub(o.depBaseDelayMs)
		if err != nil {
			return err
		}
		handler = d.Handler()
		log.Info("depstub ready", "listen", o.listen, "dep_base_delay_ms", o.depBaseDelayMs,
			"export_unit_bytes", svc.ExportUnitBytes)
	} else {
		feedbackMode, err := svc.ParseFeedbackMode(o.feedbackMode)
		if err != nil {
			return err
		}
		runID := getenv("GRAYBENCH_RUN_ID")
		if runID == "" {
			runID = "none"
		}
		if (feedbackMode == svc.FeedbackLog || feedbackMode == svc.FeedbackBoth) && runID == "none" {
			return errors.New("log feedback requires GRAYBENCH_RUN_ID to be set (not none)")
		}
		podUID := getenv("POD_UID")
		if podUID == "" {
			return errors.New("POD_UID (downward API) is required in the service role")
		}
		epoch := time.Now().Unix()
		table, err := classes.Load(o.classesPath)
		if err != nil {
			return err
		}
		poolSize := int32(0)
		var maxTimeoutMs int64
		for _, c := range table.Classes() {
			if c.Resource == classes.ResourceDBPool {
				poolSize = int32(c.Params.PoolSize)
			}
			maxTimeoutMs = max(maxTimeoutMs, c.RouteTimeoutMs)
		}
		if poolSize == 0 {
			poolSize = 8
		}
		writeTimeout = time.Duration(maxTimeoutMs)*time.Millisecond + 5*time.Second
		dsn, err := os.ReadFile(o.dbDSNFile)
		if err != nil {
			return fmt.Errorf("--db-dsn-file: %w", err)
		}
		store, err := svc.NewPGStore(ctx, string(dsn), poolSize)
		if err != nil {
			return err
		}
		defer store.Close()
		s, err := svc.New(svc.Config{
			Table: table, Store: store, PodUID: podUID, EchoPod: o.echoPod, Concurrency: o.concurrency,
			CacheCapacity: o.cacheCapacity, DepURL: o.depURL, ToxiproxyAPI: toxiproxyAPI,
			ToxiproxyProxy: toxiproxyProxy, ListBaseRows: o.listBaseRows, SearchBaseIter: o.searchBaseIter,
			HTTPClient: svc.NewDepClient(), FeedbackMode: feedbackMode, DataDir: o.dataDir, RunID: runID, Epoch: epoch,
			Clock: svc.NewPodClock(), OnFeedbackError: func(err error) {
				log.Error("feedback error", "err", err.Error())
			},
		})
		if err != nil {
			return err
		}
		defer func() {
			closeErr := s.Close()
			status := s.ReceiptLogStatus()
			if feedbackMode == svc.FeedbackLog || feedbackMode == svc.FeedbackBoth {
				log.Info("receipt log stopped", "dropped", status.Dropped)
			}
			if closeErr != nil {
				log.Error("receipt log close failed", "err", closeErr.Error())
				if retErr == nil {
					retErr = closeErr
				}
			}
		}()
		manager, err := faultd.NewManager(o.faultTokenFile, o.dataDir, runID, podUID, s.PodClock(), s)
		if err != nil {
			return fmt.Errorf("faultd: %w", err)
		}
		cgroup := faultd.LinuxCgroup{}
		manager.Register("F-CPU", faultd.NewCPUFault("F-CPU", manager.Logger(), cgroup))
		manager.Register("F-POOL", faultd.NewPoolFault("F-POOL", manager.Logger(), store))
		manager.Register("F-LOCK", faultd.NewLockFault("F-LOCK", manager.Logger(), s.ExportMutex()))
		manager.Register("F-DEP", faultd.NewDepFault("F-DEP", manager.Logger(), svc.NewDepClient(), toxiproxyAPI, toxiproxyProxy))
		if cache := s.Cache("read"); cache != nil {
			manager.Register("F-CACHE", faultd.NewCacheFault("F-CACHE", manager.Logger(), cache))
		}
		manager.Register("F-MEM", faultd.NewMemFault("F-MEM", manager.Logger(), cgroup))
		adminServer, adminListener, err := faultd.ListenLoopback(o.adminListen, manager.Handler())
		if err != nil {
			return err
		}
		go func() {
			if err := adminServer.Serve(adminListener); err != nil && !errors.Is(err, http.ErrServerClosed) {
				log.Error("faultd admin server stopped", "err", err.Error())
			}
		}()
		defer func() {
			shutdownCtx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
			defer cancel()
			if err := adminServer.Shutdown(shutdownCtx); err != nil && retErr == nil {
				retErr = err
			}
		}()
		handler = s.Handler()
		if o.headerLog {
			if runID == "none" {
				return errors.New("--debug-header-log requires GRAYBENCH_RUN_ID to be set (not none)")
			}
			key, err := svc.LoadHeaderLogKey(o.headerKeyFile)
			if err != nil {
				return err
			}
			hl, err := svc.NewHeaderLog(o.dataDir, runID, podUID, key)
			if err != nil {
				return err
			}
			defer func() {
				log.Info("TESTBED: header log stopped", "written", hl.Written())
				if err := hl.Close(); err != nil && retErr == nil {
					retErr = err
				}
			}()
			handler = hl.Wrap(handler)
			log.Warn("TESTBED: header log on", "run_id", runID)
		}
		log.Info("service ready", "listen", o.listen, "classes_hash", table.Hash(), "concurrency", o.concurrency,
			"db_pool", poolSize, "echo_pod", o.echoPod, "list_base_rows", o.listBaseRows,
			"search_base_iters", o.searchBaseIter, "export_unit_bytes", svc.ExportUnitBytes, "feedback", feedbackMode,
			"run_id", runID)
	}
	srv := &http.Server{
		Addr: o.listen, Handler: handler, ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second,
		WriteTimeout: writeTimeout, IdleTimeout: 120 * time.Second,
		ErrorLog: slog.NewLogLogger(log.Handler(), slog.LevelWarn),
	}
	errc := make(chan error, 1)
	go func() { errc <- srv.ListenAndServe() }()
	select {
	case err := <-errc:
		return err
	case <-ctx.Done():
	}
	shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil {
		return err
	}
	log.Info("stopped")
	return nil
}
