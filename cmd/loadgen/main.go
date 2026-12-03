// Command loadgen generates the GrayBench workload and measures latency at the client.
//
// Status: skeleton only. The workload mix and request classes are defined in documents
// that are not yet in the workspace (see docs/history/PLAN_2026-11-30.md §3), so nothing is implemented here yet.
package main

import (
	"fmt"
	"os"
)

const component = "loadgen"

func banner() string {
	return fmt.Sprintf("graybench %s: skeleton, not implemented", component)
}

func main() {
	fmt.Fprintln(os.Stderr, banner())
	os.Exit(2)
}
