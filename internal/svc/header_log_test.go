package svc

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

var headerLogKey = []byte("0123456789abcdef0123456789abcdef-svc-test")

func TestHeaderLogNamesAndHashesOnly(t *testing.T) {
	dir := t.TempDir()
	l, err := NewHeaderLog(dir, "run-1", "uid-1", headerLogKey)
	if err != nil {
		t.Fatal(err)
	}
	served := 0
	h := l.Wrap(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { served++; w.WriteHeader(204) }))
	req := httptest.NewRequest("GET", "/api/read?size=1&key=0", nil)
	req.Header.Set("X-Request-Id", "raw-rid-1")
	req.Header.Set("X-Gateway-Destination-Endpoint", "10.244.1.5:8080")
	req.Header.Add("X-Multi", "a")
	req.Header.Add("X-Multi", "b")
	h.ServeHTTP(httptest.NewRecorder(), req)
	if served != 1 || l.Written() != 1 {
		t.Fatalf("served %d written %d", served, l.Written())
	}
	if err := l.Close(); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(filepath.Join(dir, "run-1", "svc-headers-uid-1.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	for _, s := range []string{"raw-rid-1", "10.244.1.5", "size=1"} {
		if strings.Contains(string(raw), s) {
			t.Fatalf("header log contains raw value %q", s)
		}
	}
	var rec HeaderLogRecord
	if err := json.Unmarshal(raw, &rec); err != nil {
		t.Fatal(err)
	}
	if rec.PodUID != "uid-1" || len(rec.Headers["x-request-id"]) != 1 ||
		rec.Headers["x-request-id"][0] != l.Sum("raw-rid-1") ||
		rec.Headers["x-gateway-destination-endpoint"][0] != l.Sum("10.244.1.5:8080") ||
		len(rec.Headers["x-multi"]) != 2 {
		t.Fatalf("record %+v", rec)
	}
}

func TestHeaderLogRejectsUnsafeSetup(t *testing.T) {
	dir := t.TempDir()
	for _, c := range []struct{ dir, run, uid string }{{"", "r", "u"}, {dir, "none", "u"}, {dir, "../x", "u"},
		{dir, "r", ""}, {dir, "r", "a/b"}} {
		if _, err := NewHeaderLog(c.dir, c.run, c.uid, headerLogKey); err == nil {
			t.Fatalf("%+v accepted", c)
		}
	}
	if _, err := NewHeaderLog(dir, "r", "u", []byte("short")); err == nil {
		t.Fatal("short key accepted")
	}
	short := filepath.Join(dir, "k")
	_ = os.WriteFile(short, []byte("short\n"), 0o600)
	if _, err := LoadHeaderLogKey(short); err == nil {
		t.Fatal("short key file accepted")
	}
}
