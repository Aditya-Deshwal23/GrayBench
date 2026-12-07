//go:build graybench_testbed

package main

import (
	"errors"
	"flag"
	"log/slog"
	"time"

	"graybench/internal/picker"
)

// testbedOptions are the testbed-only flags (build tag graybench_testbed; the testbed image, make images).
type testbedOptions struct {
	injectDelayMs   int
	debugRecvHeader bool
}

func registerTestbedFlags(fs *flag.FlagSet, o *testbedOptions) {
	fs.IntVar(&o.injectDelayMs, "inject-delay-ms", 0, "TESTBED: sleep this long before every ext_proc reply (AT-I03)")
	fs.BoolVar(&o.debugRecvHeader, "debug-received-headers", false,
		"TESTBED: log the names of the headers in each ext_proc request, values as HMACs, to "+
			"<data-dir>/<GRAYBENCH_RUN_ID>/picker-received-headers-<POD_NAME>.jsonl (AT-I09)")
}

func (o testbedOptions) needsKey() bool     { return o.debugRecvHeader }
func (o testbedOptions) needsDataDir() bool { return o.debugRecvHeader }

func (o testbedOptions) validate() error {
	if o.injectDelayMs < 0 || o.injectDelayMs > 10_000 {
		return errors.New("--inject-delay-ms must be in [0, 10000]")
	}
	return nil
}

func enableTestbed(srv *picker.Server, o options, log *slog.Logger) (func() error, error) {
	var recv *picker.JSONLWriter
	if o.tb.debugRecvHeader {
		path, err := picker.RunFile(o.dataDir, o.runID, "picker-received-headers-"+o.podTag+".jsonl")
		if err != nil {
			return nil, err
		}
		if recv, err = picker.OpenJSONL(path, decisionQueue); err != nil {
			return nil, err
		}
		log.Warn("TESTBED: received-header log on", "path", path)
	}
	if o.tb.injectDelayMs > 0 {
		log.Warn("TESTBED: injected reply delay", "delay_ms", o.tb.injectDelayMs)
	}
	if err := srv.EnableTestbed(time.Duration(o.tb.injectDelayMs)*time.Millisecond, recv); err != nil {
		return nil, err
	}
	return func() error {
		w, d := recv.Counts()
		log.Info("received-header log", "written", w, "dropped", d)
		return recv.Close()
	}, nil
}
