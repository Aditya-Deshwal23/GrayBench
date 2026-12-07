//go:build !graybench_testbed

package picker

import (
	"reflect"
	"testing"
)

// The default build has no testbed hooks: TestbedBuild is false and the hook type has no fields (no delay, no
// received-header log), so nothing can enable them (D-037). cmd/picker checks the flags and the binary.
func TestDefaultBuildHasNoTestbedHooks(t *testing.T) {
	if TestbedBuild {
		t.Fatal("TestbedBuild is true in the default build")
	}
	if n := reflect.TypeOf(testbedHooks{}).NumField(); n != 0 {
		t.Fatalf("testbedHooks has %d fields in the default build", n)
	}
	if _, ok := reflect.TypeOf(&Server{}).MethodByName("EnableTestbed"); ok {
		t.Fatal("EnableTestbed exists in the default build")
	}
}
