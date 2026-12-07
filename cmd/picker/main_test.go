package main

import (
	"io"
	"strings"
	"testing"
)

func env(m map[string]string) func(string) string { return func(k string) string { return m[k] } }

func TestParseFlags(t *testing.T) {
	ok := []string{"--classes=c.yaml", "--seed=91500"}
	o, err := parseFlags(ok, io.Discard, env(nil))
	if err != nil || o.seed != 91500 || o.mode != "enforce" || o.budgetMs != 5 || o.service != "svc" ||
		o.namespace != "graybench" || o.servicePort != 8080 || o.decisionLog {
		t.Fatalf("defaults: %+v %v", o, err)
	}
	bad := map[string][]string{
		"no seed":         {"--classes=c.yaml"},
		"no classes":      {"--seed=1"},
		"bad mode":        {"--classes=c", "--seed=1", "--mode=shadow"},
		"bad budget":      {"--classes=c", "--seed=1", "--budget-ms=0"},
		"bad port":        {"--classes=c", "--seed=1", "--service-port=0"},
		"bad listen":      {"--classes=c", "--seed=1", "--listen=9002"},
		"log without key": {"--classes=c", "--seed=1", "--decision-log", "--data-dir=/d"},
		"log without dir": {"--classes=c", "--seed=1", "--decision-log", "--hmac-key-file=/k"},
		"extra arg":       {"--classes=c", "--seed=1", "x"},
	}
	for name, args := range bad {
		if _, err := parseFlags(args, io.Discard, env(map[string]string{"GRAYBENCH_RUN_ID": "r1", "POD_NAME": "p"})); err == nil {
			t.Errorf("%s: accepted", name)
		}
	}
	logArgs := []string{"--classes=c", "--seed=1", "--decision-log", "--data-dir=/d", "--hmac-key-file=/k"}
	if _, err := parseFlags(logArgs, io.Discard, env(map[string]string{"GRAYBENCH_RUN_ID": "none", "POD_NAME": "p"})); err == nil {
		t.Error("decision log with run id none accepted")
	}
	if _, err := parseFlags(logArgs, io.Discard, env(map[string]string{"GRAYBENCH_RUN_ID": "r1"})); err == nil {
		t.Error("decision log without POD_NAME accepted")
	}
	if _, err := parseFlags(logArgs, io.Discard, env(map[string]string{"GRAYBENCH_RUN_ID": "r1", "POD_NAME": "picker-1"})); err != nil {
		t.Errorf("valid decision-log flags rejected: %v", err)
	}
}

func TestVersion(t *testing.T) {
	var out strings.Builder
	if code := run(t.Context(), []string{"--version"}, &out, io.Discard, env(nil)); code != exitOK || out.String() != "dev\n" {
		t.Fatalf("code %d out %q", code, out.String())
	}
	if code := run(t.Context(), []string{"--seed=1"}, io.Discard, io.Discard, env(nil)); code != exitUsage {
		t.Fatalf("usage error gave %d", code)
	}
}
