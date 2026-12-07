//go:build !graybench_testbed

package main

import (
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

var testbedFlags = []string{"inject-delay-ms", "debug-received-headers"}

// The default build has neither testbed flag (D-037): the parser rejects them, and the binary built without the tag
// does not even contain their names.
func TestDefaultBuildHasNoTestbedFlags(t *testing.T) {
	for _, f := range testbedFlags {
		_, err := parseFlags([]string{"--classes=c", "--seed=1", "--" + f + "=1"}, io.Discard, env(nil))
		if err == nil || !strings.Contains(err.Error(), "flag provided but not defined") {
			t.Fatalf("--%s: %v", f, err)
		}
	}
	bin := filepath.Join(t.TempDir(), "picker")
	cmd := exec.Command("go", "build", "-o", bin, ".") // #nosec G204 -- fixed arguments
	cmd.Env = append(os.Environ(), "CGO_ENABLED=0")
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	raw, err := os.ReadFile(bin) // #nosec G304 -- test temp file
	if err != nil {
		t.Fatal(err)
	}
	for _, s := range append(testbedFlags, "TESTBED:", "picker-received-headers-") {
		if strings.Contains(string(raw), s) {
			t.Fatalf("default binary contains %q", s)
		}
	}
}
