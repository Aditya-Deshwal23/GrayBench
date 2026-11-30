package main

import (
	"strings"
	"testing"
)

// Skeleton check only: confirms the package builds and identifies itself.
func TestBannerIdentifiesSkeleton(t *testing.T) {
	b := banner()
	if !strings.Contains(b, component) || !strings.Contains(b, "not implemented") {
		t.Fatalf("unexpected banner %q", b)
	}
}
