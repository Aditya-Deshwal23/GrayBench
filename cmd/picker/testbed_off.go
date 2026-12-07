//go:build !graybench_testbed

package main

import (
	"flag"
	"log/slog"

	"graybench/internal/picker"
)

// testbedOptions is empty in the default build: --inject-delay-ms and --debug-received-headers do not exist here.
type testbedOptions struct{}

func registerTestbedFlags(*flag.FlagSet, *testbedOptions) {}

func (testbedOptions) needsKey() bool     { return false }
func (testbedOptions) needsDataDir() bool { return false }
func (testbedOptions) validate() error    { return nil }

func enableTestbed(*picker.Server, options, *slog.Logger) (func() error, error) {
	return func() error { return nil }, nil
}
