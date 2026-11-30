// Command service is the GrayBench test backend (svc) with its feedback middleware.
//
// Status: skeleton only. The request classes, routes, receipt format and fault hooks
// are defined in documents that are not yet in the workspace (see PLAN.md §3), so
// nothing is implemented here yet.
package main

import (
	"fmt"
	"os"
)

const component = "service"

func banner() string {
	return fmt.Sprintf("graybench %s: skeleton, not implemented", component)
}

func main() {
	fmt.Fprintln(os.Stderr, banner())
	os.Exit(2)
}
