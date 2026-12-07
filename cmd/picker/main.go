// Command picker is the GrayBench picker behind Envoy Gateway ext_proc (internal/picker). P-M5.1: the stub — a
// uniformly random Ready endpoint of the target Service, fail-open on everything else. Flags and wiring only.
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
	"os"
	"os/signal"
	"syscall"
	"time"

	extprocv3 "github.com/envoyproxy/go-control-plane/envoy/service/ext_proc/v3"
	"google.golang.org/grpc"
	"k8s.io/client-go/kubernetes"
	"k8s.io/client-go/rest"

	"graybench/internal/classes"
	"graybench/internal/picker"
)

// version is set at build time (-ldflags "-X main.version=…", make images).
var version = "dev"

const (
	exitOK    = 0
	exitError = 1
	exitUsage = 2
)

// decisionQueue is the decision-log queue length (records); a full queue drops records and the count is logged.
const decisionQueue = 1 << 16

type options struct {
	classesPath   string
	listen        string
	httpListen    string
	namespace     string
	service       string
	servicePort   int
	seed          uint64
	mode          string
	budgetMs      float64
	dataDir       string
	decisionLog   bool
	hmacKeyFile   string
	statsEveryS   int
	showVersion   bool
	tb            testbedOptions
	seedGiven     bool
	runID, podTag string
}

func parseFlags(args []string, stderr io.Writer, getenv func(string) string) (options, error) {
	var o options
	fs := flag.NewFlagSet("picker", flag.ContinueOnError)
	fs.SetOutput(stderr)
	fs.StringVar(&o.classesPath, "classes", "", "class table (deploy/classes.yaml); required")
	fs.StringVar(&o.listen, "listen", ":9002", "ext_proc gRPC listen address")
	fs.StringVar(&o.httpListen, "http-listen", ":9090", "HTTP address for /healthz, /readyz and /metrics")
	fs.StringVar(&o.namespace, "namespace", "graybench", "namespace of the target Service")
	fs.StringVar(&o.service, "service", "svc", "target Service name (allow-list = its Ready EndpointSlice endpoints)")
	fs.IntVar(&o.servicePort, "service-port", 8080, "target Service port (the HTTPRoute backendRef port)")
	fs.Uint64Var(&o.seed, "seed", 0, "seed of the endpoint draw (I10); required and logged")
	fs.StringVar(&o.mode, "mode", string(picker.ModeEnforce), "enforce | baseline (baseline: never return a header)")
	fs.Float64Var(&o.budgetMs, "budget-ms", float64(picker.DefaultBudget/time.Millisecond), "processing budget per request in ms (I9)")
	fs.StringVar(&o.dataDir, "data-dir", "", "run-data directory for the decision log (testbed)")
	fs.BoolVar(&o.decisionLog, "decision-log", false, "write <data-dir>/<GRAYBENCH_RUN_ID>/picker-decisions-<POD_NAME>.jsonl (testbed; needs --hmac-key-file)")
	fs.StringVar(&o.hmacKeyFile, "hmac-key-file", "", "per-run HMAC-SHA-256 key for rid_hash (T16)")
	fs.IntVar(&o.statsEveryS, "stats-every-s", 10, "seconds between stream-statistics log lines (0 = off)")
	fs.BoolVar(&o.showVersion, "version", false, "print the version and exit")
	registerTestbedFlags(fs, &o.tb)
	if err := fs.Parse(args); err != nil {
		return o, err
	}
	if o.showVersion {
		return o, nil
	}
	fs.Visit(func(f *flag.Flag) {
		if f.Name == "seed" {
			o.seedGiven = true
		}
	})
	o.runID, o.podTag = getenv("GRAYBENCH_RUN_ID"), getenv("POD_NAME")
	switch {
	case fs.NArg() != 0:
		return o, fmt.Errorf("unexpected arguments %q", fs.Args())
	case o.classesPath == "":
		return o, errors.New("--classes is required")
	case !o.seedGiven:
		return o, errors.New("--seed is required")
	case o.namespace == "" || o.service == "":
		return o, errors.New("--namespace and --service must not be empty")
	case o.servicePort < 1 || o.servicePort > 65535:
		return o, errors.New("--service-port must be in [1, 65535]")
	case !(o.budgetMs > 0) || o.budgetMs > 1000:
		return o, errors.New("--budget-ms must be in (0, 1000]")
	case o.statsEveryS < 0:
		return o, errors.New("--stats-every-s must be ≥ 0")
	}
	if _, ok := picker.ParseMode(o.mode); !ok {
		return o, fmt.Errorf("--mode=%q: want enforce or baseline", o.mode)
	}
	for _, a := range []struct{ name, v string }{{"--listen", o.listen}, {"--http-listen", o.httpListen}} {
		if _, port, err := net.SplitHostPort(a.v); err != nil || port == "" {
			return o, fmt.Errorf("%s=%q: want host:port", a.name, a.v)
		}
	}
	needKey := o.decisionLog || o.tb.needsKey()
	if needKey && o.hmacKeyFile == "" {
		return o, errors.New("the decision log and the received-header log need --hmac-key-file")
	}
	if o.decisionLog || o.tb.needsDataDir() {
		if o.dataDir == "" {
			return o, errors.New("the decision log and the received-header log need --data-dir")
		}
		if _, err := picker.RunFile(o.dataDir, o.runID, "x"); err != nil {
			return o, errors.New("the decision log needs GRAYBENCH_RUN_ID (a safe name other than none)")
		}
		if _, err := picker.RunFile(o.dataDir, "x", "picker-decisions-"+o.podTag+".jsonl"); err != nil || o.podTag == "" {
			return o, errors.New("the decision log needs POD_NAME")
		}
	}
	return o, o.tb.validate()
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	code := run(ctx, os.Args[1:], os.Stdout, os.Stderr, os.Getenv)
	stop()
	os.Exit(code)
}

func run(ctx context.Context, args []string, stdout, stderr io.Writer, getenv func(string) string) int {
	o, err := parseFlags(args, stderr, getenv)
	if err != nil {
		if !errors.Is(err, flag.ErrHelp) {
			_, _ = fmt.Fprintln(stderr, "picker:", err)
		}
		return exitUsage
	}
	if o.showVersion {
		_, _ = fmt.Fprintln(stdout, version)
		return exitOK
	}
	log := slog.New(slog.NewJSONHandler(stderr, nil)).With("component", "picker", "version", version)
	if err := serve(ctx, o, log); err != nil {
		log.Error("exit", "err", err.Error())
		return exitError
	}
	return exitOK
}

func serve(ctx context.Context, o options, log *slog.Logger) error {
	start := time.Now()
	table, err := classes.Load(o.classesPath)
	if err != nil {
		return err
	}
	var hasher *picker.Hasher
	if o.hmacKeyFile != "" {
		if hasher, err = picker.LoadHasher(o.hmacKeyFile); err != nil {
			return err
		}
	}
	var decisions *picker.JSONLWriter
	if o.decisionLog {
		path, err := picker.RunFile(o.dataDir, o.runID, "picker-decisions-"+o.podTag+".jsonl")
		if err != nil {
			return err
		}
		if decisions, err = picker.OpenJSONL(path, decisionQueue); err != nil {
			return err
		}
		log.Info("decision log on", "path", path)
	}
	cfg, err := rest.InClusterConfig()
	if err != nil {
		return fmt.Errorf("picker: in-cluster Kubernetes config: %w", err)
	}
	client, err := kubernetes.NewForConfig(cfg)
	if err != nil {
		return err
	}
	allow := picker.NewAllowList(time.Now, picker.StaleAfterS*time.Second)
	metrics := picker.NewMetrics()
	srv, err := picker.NewServer(picker.ServerConfig{
		Classes: table, Allow: allow, Chooser: picker.NewChooser(o.seed), Mode: picker.Mode(o.mode),
		Budget: time.Duration(o.budgetMs * float64(time.Millisecond)), Metrics: metrics, Decisions: decisions,
		Hasher: hasher, Log: log, Start: start,
	})
	if err != nil {
		return err
	}
	closeTB, err := enableTestbed(srv, o, log)
	if err != nil {
		return err
	}
	log.Info("start", "seed", o.seed, "mode", o.mode, "budget_ms", o.budgetMs, "classes_hash", table.Hash(),
		"target", fmt.Sprintf("%s/%s:%d", o.namespace, o.service, o.servicePort), "testbed_build", picker.TestbedBuild,
		"run_id", o.runID)

	runCtx, cancel := context.WithCancel(ctx)
	defer cancel()
	watchErr := make(chan error, 1)
	go func() {
		w := &picker.Watcher{Client: client, Namespace: o.namespace, Service: o.service,
			ServicePort: int32(o.servicePort), Allow: allow, Log: log} // #nosec G115 -- range-checked in parseFlags
		watchErr <- w.Run(runCtx)
	}()

	lis, err := net.Listen("tcp", o.listen)
	if err != nil {
		return err
	}
	gs := grpc.NewServer()
	extprocv3.RegisterExternalProcessorServer(gs, srv)
	grpcErr := make(chan error, 1)
	go func() { grpcErr <- gs.Serve(lis) }()

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { _, _ = io.WriteString(w, "ok\n") })
	mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, _ *http.Request) {
		if !allow.Ready() {
			w.WriteHeader(http.StatusServiceUnavailable)
			_, _ = io.WriteString(w, "allow-list not synced or stale\n")
			return
		}
		_, _ = io.WriteString(w, "ready\n")
	})
	mux.Handle("GET /metrics", metrics.Handler())
	hs := &http.Server{Addr: o.httpListen, Handler: mux, ReadHeaderTimeout: 5 * time.Second}
	httpErr := make(chan error, 1)
	go func() { httpErr <- hs.ListenAndServe() }()

	var tick <-chan time.Time
	if o.statsEveryS > 0 {
		t := time.NewTicker(time.Duration(o.statsEveryS) * time.Second)
		defer t.Stop()
		tick = t.C
	}
	var runErr error
loop:
	for {
		select {
		case <-ctx.Done():
			break loop
		case err := <-watchErr:
			runErr = err
			break loop
		case err := <-grpcErr:
			runErr = err
			break loop
		case err := <-httpErr:
			runErr = err
			break loop
		case <-tick:
			logStats(log, srv, allow, decisions)
		}
	}
	cancel()
	stopped := make(chan struct{})
	go func() { gs.GracefulStop(); close(stopped) }()
	select {
	case <-stopped:
	case <-time.After(5 * time.Second):
		gs.Stop()
	}
	sctx, scancel := context.WithTimeout(context.Background(), 2*time.Second)
	_ = hs.Shutdown(sctx)
	scancel()
	logStats(log, srv, allow, decisions)
	if err := decisions.Close(); err != nil && runErr == nil {
		runErr = err
	}
	if err := closeTB(); err != nil && runErr == nil {
		runErr = err
	}
	log.Info("stop")
	return runErr
}

func logStats(log *slog.Logger, srv *picker.Server, allow *picker.AllowList, decisions *picker.JSONLWriter) {
	st := srv.Stats()
	written, dropped := decisions.Counts()
	log.Info("stats", "streams_opened", st.StreamsOpened, "streams_open", st.StreamsOpen, "messages", st.Messages,
		"peers", st.Peers, "allowlist_age_s", allow.AgeS(), "decisions_written", written, "decisions_dropped", dropped)
}
