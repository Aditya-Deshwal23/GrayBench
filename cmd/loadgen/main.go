// Command loadgen is the GrayBench open-loop load generator (task P-M1.6). It reads one run spec, precomputes the
// schedule, sends it open loop and writes requests.jsonl.gz and loadgen_summary.json into the spec's out_dir. Flags
// and wiring only; the logic is in internal/loadgen.
package main

import (
	"context"
	"flag"
	"fmt"
	"io"
	"log/slog"
	"os"
	"os/signal"
	"syscall"

	"graybench/internal/classes"
	"graybench/internal/loadgen"
)

// version is set at build time (-ldflags "-X main.version=…", make images).
var version = "dev"

// Exit codes.
const (
	exitOK         = 0
	exitError      = 1
	exitUsage      = 2
	exitIncomplete = 3 // cancelled before every arrival was dispatched; the files are still written
)

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	code := run(ctx, os.Args[1:], os.Stdout, os.Stderr)
	stop()
	os.Exit(code)
}

func run(ctx context.Context, args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("loadgen", flag.ContinueOnError)
	fs.SetOutput(stderr)
	specPath := fs.String("spec", "", "path of the run spec JSON (required)")
	showVersion := fs.Bool("version", false, "print the version and exit")
	if err := fs.Parse(args); err != nil {
		return exitUsage
	}
	if *showVersion {
		_, _ = fmt.Fprintln(stdout, version)
		return exitOK
	}
	if *specPath == "" || fs.NArg() != 0 {
		_, _ = fmt.Fprintln(stderr, "usage: loadgen -spec <run-spec.json>")
		return exitUsage
	}
	log := slog.New(slog.NewJSONHandler(stderr, nil)).With("component", "loadgen", "version", version)
	complete, err := execute(ctx, *specPath, log)
	if err != nil {
		log.Error("run failed", "err", err.Error())
		return exitError
	}
	if !complete {
		return exitIncomplete
	}
	return exitOK
}

func execute(ctx context.Context, specPath string, log *slog.Logger) (bool, error) {
	specBytes, err := os.ReadFile(specPath)
	if err != nil {
		return false, err
	}
	spec, err := loadgen.ParseSpec(specBytes)
	if err != nil {
		return false, err
	}
	table, err := classes.Load(spec.ClassesPath)
	if err != nil {
		return false, err
	}
	plans, err := loadgen.PlanClasses(table)
	if err != nil {
		return false, err
	}
	sched, err := loadgen.BuildSchedule(spec, plans)
	if err != nil {
		return false, err
	}
	out, err := loadgen.CreateOutputFiles(spec.OutDir)
	if err != nil {
		return false, err
	}
	log.Info("schedule ready", "run_id", spec.RunID, "scenario", spec.Scenario, "seed", spec.Seed,
		"arrivals", len(sched.Arrivals), "schedule_hash", sched.Hash, "classes_hash", table.Hash(),
		"targets", len(spec.Targets), "out_dir", spec.OutDir)

	res := loadgen.NewSender(spec, sched, loadgen.NewMonoClock()).Run(ctx)
	summary := loadgen.Summarize(loadgen.SummaryInput{
		Version: version, Spec: spec, SpecBytes: specBytes, ClassesHash: table.Hash(),
		ClassesSchemaVersion: classes.SchemaVersion, Schedule: sched,
	}, res)
	if err := out.Commit(res.Records, summary); err != nil {
		out.Abort()
		return false, err
	}
	log.Info("run done", "complete", summary.Complete, "scheduled", summary.Scheduled,
		"dispatched", summary.Dispatched, "sent", summary.Sent,
		"dropped_client_overload", summary.DroppedClientOverload,
		"measured_rate_per_s", summary.MeasuredWindow.AchievedRatePerS, "send_lag_p99_us", summary.SendLagP99Us,
		"counts_by_status", summary.CountsByStatus, "counts_by_err", summary.CountsByErr)
	if !summary.Complete {
		log.Warn("run cancelled before every arrival was dispatched")
	}
	return summary.Complete, nil
}
