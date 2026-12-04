package feedback

import (
	"encoding/json"
	"os"
	"strings"
	"testing"
)

// TestEarlyRemovedRequestHeaders: lowercase, unique, the override header first-class member, every x-graybench-*
// constant of this package listed.
func TestEarlyRemovedRequestHeaders(t *testing.T) {
	seen := map[string]bool{}
	for _, h := range EarlyRemovedRequestHeaders() {
		if h != strings.ToLower(h) || seen[h] {
			t.Fatalf("header %q not lowercase or duplicated", h)
		}
		if h != HeaderDestinationEndpoint && !strings.HasPrefix(h, "x-graybench-") {
			t.Fatalf("header %q is neither the override header nor x-graybench-*", h)
		}
		seen[h] = true
	}
	for _, h := range []string{HeaderDestinationEndpoint, HeaderName, HeaderPod, HeaderClass} {
		if !seen[h] {
			t.Fatalf("%q missing from EarlyRemovedRequestHeaders", h)
		}
	}
}

// TestHeadersXLangDump writes the list for runner/tests/test_headers_xlang.py when GRAYBENCH_HEADERS_XLANG_OUT is set.
func TestHeadersXLangDump(t *testing.T) {
	out := os.Getenv("GRAYBENCH_HEADERS_XLANG_OUT")
	b, err := json.Marshal(EarlyRemovedRequestHeaders())
	if err != nil {
		t.Fatal(err)
	}
	if out == "" {
		return
	}
	if err := os.WriteFile(out, b, 0o600); err != nil {
		t.Fatal(err)
	}
}
