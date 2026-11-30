// Command faultd injects faults into the GrayBench testbed (testbed only; never part of a
// product chart — refinement report §5, T11).
//
// Status: skeleton only. Only three of the five Gate B0 fault types are named in the
// documents present (F-DBPOOL, F-CPU, F-LOCK; see PLAN.md §3.2), so nothing is
// implemented here yet.
package main

import (
	"fmt"
	"os"
)

const component = "faultd"

func banner() string {
	return fmt.Sprintf("graybench %s: skeleton, not implemented", component)
}

func main() {
	fmt.Fprintln(os.Stderr, banner())
	os.Exit(2)
}
