// Package feedback holds the pieces of the svc feedback middleware that the documents in the
// workspace specify: service time measured on the pod's monotonic clock, the per-epoch
// admission counter acnt, and the receipt field set. The receipt wire encoding is defined in
// documents that are not in the workspace (06_FINAL_SYSTEM_ARCHITECTURE.md §4,
// architecture.md §5.2) and is deliberately not implemented.
//
// Clock rule (AMENDMENT_architecture.md A3; AMENDMENT_code-standards.md §4 rule 3):
// timestamps from different clock domains are never subtracted. This package enforces it by
// construction: an Instant can only be produced by a Clock, carries that Clock's domain, and
// Elapsed refuses to subtract Instants from different domains. Receipts carry durations and
// counters only, never timestamps.
package feedback

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"time"
)

// ErrCrossDomain is returned when two Instants from different clock domains are subtracted.
var ErrCrossDomain = errors.New("feedback: instants come from different clock domains")

// ErrZeroInstant is returned when an Instant was not produced by a Clock.
var ErrZeroInstant = errors.New("feedback: instant was not produced by a clock")

// ErrNegativeElapsed is returned when end precedes start on the same monotonic clock.
var ErrNegativeElapsed = errors.New("feedback: end precedes start")

// Clock is one monotonic clock domain: one process on one pod. A restarted process is a new
// domain, because its monotonic clock restarts.
type Clock struct {
	domain string
	mono   func() time.Duration
}

// Instant is a reading of one Clock. Its fields are unexported so that an Instant cannot be
// built from a wall-clock time or from a value received from another host.
type Instant struct {
	domain string
	mono   time.Duration
}

// NewClock returns a Clock reading this process's monotonic clock. time.Since uses Go's
// monotonic clock reading, so wall-clock steps (NTP, manual changes) do not affect it.
func NewClock() *Clock {
	base := time.Now()
	return newClockWithSource(func() time.Duration { return time.Since(base) })
}

// newClockWithSource builds a Clock over an arbitrary monotonic source (tests use it).
func newClockWithSource(src func() time.Duration) *Clock {
	return &Clock{domain: newDomainID(), mono: src}
}

func newDomainID() string {
	var b [16]byte
	if _, err := rand.Read(b[:]); err != nil {
		panic("feedback: cannot create clock domain id: " + err.Error())
	}
	return hex.EncodeToString(b[:])
}

// Now reads the clock.
func (c *Clock) Now() Instant {
	return Instant{domain: c.domain, mono: c.mono()}
}

// Elapsed returns end - start. Both Instants must come from the same Clock.
func Elapsed(start, end Instant) (time.Duration, error) {
	if start.domain == "" || end.domain == "" {
		return 0, ErrZeroInstant
	}
	if start.domain != end.domain {
		return 0, ErrCrossDomain
	}
	d := end.mono - start.mono
	if d < 0 {
		return 0, ErrNegativeElapsed
	}
	return d, nil
}
