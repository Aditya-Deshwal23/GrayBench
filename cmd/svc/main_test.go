package main

import (
	"bytes"
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func serviceArgs(t *testing.T, extra ...string) []string {
	t.Helper()
	dsn := filepath.Join(t.TempDir(), "dsn")
	if err := os.WriteFile(dsn, []byte("postgres://u@127.0.0.1:1/db\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	return append([]string{"--classes=../../deploy/classes.yaml", "--db-dsn-file=" + dsn, "--list-base-rows=100",
		"--search-base-iters=100"}, extra...)
}

func TestParseFlagsValid(t *testing.T) {
	o, err := parseFlags(serviceArgs(t, "--echo-pod=true", "--concurrency=4", "--cache-capacity=10",
		"--data-dir="+t.TempDir()), &bytes.Buffer{})
	if err != nil {
		t.Fatal(err)
	}
	if o.role != roleService || o.listen != ":8080" || o.adminListen != "127.0.0.1:9091" || o.concurrency != 4 ||
		o.depURL != "http://127.0.0.1:20001" || !o.echoPod || o.feedbackMode != "off" || o.cacheCapacity != 10 {
		t.Fatalf("parsed %+v", o)
	}
	d, err := parseFlags([]string{"--role=depstub", "--dep-base-delay-ms=250"}, &bytes.Buffer{})
	if err != nil || d.depBaseDelayMs != 250 {
		t.Fatalf("depstub: %+v %v", d, err)
	}
	if o.headerLog {
		t.Fatal("header log must be off by default")
	}
	h, err := parseFlags(serviceArgs(t, "--debug-header-log", "--data-dir="+t.TempDir(), "--debug-header-key-file=/k"),
		&bytes.Buffer{})
	if err != nil || !h.headerLog || h.headerKeyFile != "/k" {
		t.Fatalf("header log flags: %+v %v", h, err)
	}
	for _, mode := range []string{"off", "header", "log", "both"} {
		args := serviceArgs(t, "--feedback="+mode)
		if mode == "log" || mode == "both" {
			args = append(args, "--data-dir="+t.TempDir())
		}
		if _, err := parseFlags(args, &bytes.Buffer{}); err != nil {
			t.Errorf("feedback=%s: %v", mode, err)
		}
	}
}

func TestParseFlagsRejects(t *testing.T) {
	cases := map[string][]string{
		"unknown flag":       serviceArgs(t, "--nope=1"),
		"bad role":           {"--role=worker"},
		"no classes":         {"--db-dsn-file=x", "--list-base-rows=1", "--search-base-iters=1"},
		"no dsn":             {"--classes=c", "--list-base-rows=1", "--search-base-iters=1"},
		"feedback mode":      serviceArgs(t, "--feedback=invalid"),
		"feedback log dir":   serviceArgs(t, "--feedback=log"),
		"concurrency 0":      serviceArgs(t, "--concurrency=0"),
		"negative capacity":  serviceArgs(t, "--cache-capacity=-1"),
		"no base rows":       {"--classes=c", "--db-dsn-file=x", "--search-base-iters=1"},
		"no base iters":      {"--classes=c", "--db-dsn-file=x", "--list-base-rows=1"},
		"dep url":            serviceArgs(t, "--dep-url=127.0.0.1:20001"),
		"dep url path":       serviceArgs(t, "--dep-url=http://127.0.0.1:20001/x"),
		"listen":             serviceArgs(t, "--listen=8080"),
		"admin listen":       serviceArgs(t, "--admin-listen=nowhere"),
		"data dir missing":   serviceArgs(t, "--data-dir=/nonexistent/graybench"),
		"echo-pod value":     serviceArgs(t, "--echo-pod=maybe"),
		"depstub flag":       serviceArgs(t, "--dep-base-delay-ms=10"),
		"service flag":       {"--role=depstub", "--dep-base-delay-ms=10", "--echo-pod=true"},
		"depstub no delay":   {"--role=depstub"},
		"depstub huge delay": {"--role=depstub", "--dep-base-delay-ms=60001"},
		"positional":         append(serviceArgs(t), "extra"),
		"header log no key":  serviceArgs(t, "--debug-header-log", "--data-dir="+t.TempDir()),
		"header log no dir":  serviceArgs(t, "--debug-header-log", "--debug-header-key-file=/k"),
		"header log depstub": {"--role=depstub", "--dep-base-delay-ms=10", "--debug-header-log"},
	}
	for name, args := range cases {
		if _, err := parseFlags(args, &bytes.Buffer{}); err == nil {
			t.Errorf("%s: accepted %v", name, args)
		}
	}
}

func TestRunRequiresPodUID(t *testing.T) {
	var stderr bytes.Buffer
	code := run(context.Background(), serviceArgs(t), &bytes.Buffer{}, &stderr, func(string) string { return "" })
	if code != exitError || !strings.Contains(stderr.String(), "POD_UID") {
		t.Fatalf("exit %d, stderr %q", code, stderr.String())
	}
}

func TestRunRequiresFeedbackRunID(t *testing.T) {
	var stderr bytes.Buffer
	args := serviceArgs(t, "--feedback=log", "--data-dir="+t.TempDir())
	code := run(context.Background(), args, &bytes.Buffer{}, &stderr, func(name string) string {
		if name == "POD_UID" {
			return "pod-uid"
		}
		return ""
	})
	if code != exitError || !strings.Contains(stderr.String(), "GRAYBENCH_RUN_ID") {
		t.Fatalf("exit %d, stderr %q", code, stderr.String())
	}
}

func TestRunUsageAndVersion(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run(context.Background(), []string{"--bogus"}, &stdout, &stderr, os.Getenv); code != exitUsage {
		t.Fatalf("unknown flag: exit %d", code)
	}
	if code := run(context.Background(), []string{"--version"}, &stdout, &stderr, os.Getenv); code != exitOK ||
		strings.TrimSpace(stdout.String()) != version {
		t.Fatalf("version: exit %d, %q", code, stdout.String())
	}
}
