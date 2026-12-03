package main

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"graybench/internal/loadgen"
)

func TestUsage(t *testing.T) {
	var out, errb bytes.Buffer
	if code := run(context.Background(), nil, &out, &errb); code != exitUsage {
		t.Fatalf("no flags: exit %d", code)
	}
	if code := run(context.Background(), []string{"-version"}, &out, &errb); code != exitOK || strings.TrimSpace(out.String()) != version {
		t.Fatalf("-version: exit %d, %q", code, out.String())
	}
	if code := run(context.Background(), []string{"-spec", filepath.Join(t.TempDir(), "missing.json")}, &out, &errb); code != exitError {
		t.Fatalf("missing spec: exit %d", code)
	}
}

// TestRunEndToEnd: a short run against an in-process server writes both files with the expected content.
func TestRunEndToEnd(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusNotFound)
	}))
	defer srv.Close()
	u, err := url.Parse(srv.URL)
	if err != nil {
		t.Fatal(err)
	}
	classesPath, err := filepath.Abs("../../deploy/classes.yaml")
	if err != nil {
		t.Fatal(err)
	}
	outDir := filepath.Join(t.TempDir(), "out")
	spec := map[string]any{
		"run_id": "unit-e2e", "scenario": "unit", "seed": 69003, "classes_path": classesPath,
		"phases":     []any{map[string]any{"start_s": 0, "rate_per_s": 100}},
		"duration_s": 1, "warmup_s": 0,
		"targets":     []any{map[string]any{"gateway_id": "gw-a", "addr": u.Host, "share": 1}},
		"host_header": "graybench.test", "max_inflight": 64, "out_dir": outDir,
	}
	b, err := json.Marshal(spec)
	if err != nil {
		t.Fatal(err)
	}
	specPath := filepath.Join(t.TempDir(), "spec.json")
	if err := os.WriteFile(specPath, b, 0o600); err != nil {
		t.Fatal(err)
	}
	var out, errb bytes.Buffer
	if code := run(context.Background(), []string{"-spec", specPath}, &out, &errb); code != exitOK {
		t.Fatalf("exit %d: %s", code, errb.String())
	}
	sb, err := os.ReadFile(filepath.Join(outDir, loadgen.SummaryFile))
	if err != nil {
		t.Fatal(err)
	}
	var sum loadgen.Summary
	if err := json.Unmarshal(sb, &sum); err != nil {
		t.Fatal(err)
	}
	f, err := os.Open(filepath.Join(outDir, loadgen.RequestsFile))
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = f.Close() }()
	recs, err := loadgen.ReadJSONL(f)
	if err != nil {
		t.Fatal(err)
	}
	if !sum.Complete || sum.Sent != sum.Scheduled || len(recs) != sum.Scheduled || sum.CountsByStatus["404"] != sum.Sent ||
		sum.ClassesHash != "232d0370463661564714986a0d05579678d32ecdc70cf0105cea26d0f75c8f63" || sum.T0Us <= 0 {
		t.Fatalf("summary %s", sb)
	}
	// A second run into the same out_dir is refused.
	if code := run(context.Background(), []string{"-spec", specPath}, &out, &errb); code != exitError {
		t.Fatalf("rerun: exit %d", code)
	}
}
