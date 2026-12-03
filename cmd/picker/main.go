// Command picker is the GrayBench picker (C3-CG2.1 behind Envoy Gateway ext_proc; see internal/picker).
//
// Status: skeleton only. The picker is not needed for Gate B0 (decision R-017); its stub and integration spike
// are task P-M5.1, so nothing is implemented here yet.
package main

import (
	"fmt"
	"os"
)

const component = "picker"

func banner() string {
	return fmt.Sprintf("graybench %s: skeleton, not implemented", component)
}

func main() {
	fmt.Fprintln(os.Stderr, banner())
	os.Exit(2)
}
