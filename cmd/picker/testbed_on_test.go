//go:build graybench_testbed

package main

import (
	"io"
	"testing"
)

func TestTestbedBuildHasTheTestbedFlags(t *testing.T) {
	envs := env(map[string]string{"GRAYBENCH_RUN_ID": "r1", "POD_NAME": "p"})
	o, err := parseFlags([]string{"--classes=c", "--seed=1", "--inject-delay-ms=50"}, io.Discard, envs)
	if err != nil || o.tb.injectDelayMs != 50 {
		t.Fatalf("%+v %v", o.tb, err)
	}
	if _, err := parseFlags([]string{"--classes=c", "--seed=1", "--debug-received-headers"}, io.Discard, envs); err == nil {
		t.Fatal("received-header log without key and data dir accepted")
	}
	o, err = parseFlags([]string{"--classes=c", "--seed=1", "--debug-received-headers", "--data-dir=/d",
		"--hmac-key-file=/k"}, io.Discard, envs)
	if err != nil || !o.tb.debugRecvHeader {
		t.Fatalf("%+v %v", o.tb, err)
	}
	if _, err := parseFlags([]string{"--classes=c", "--seed=1", "--inject-delay-ms=-1"}, io.Discard, envs); err == nil {
		t.Fatal("negative delay accepted")
	}
}
