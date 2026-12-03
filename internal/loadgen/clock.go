package loadgen

import (
	"context"
	"time"
)

// LoadgenMonoUs is a reading of the loadgen monotonic clock in microseconds (code-standards §4 rule 3). Values from
// this clock are only ever subtracted from each other; they are never converted to another host's clock.
type LoadgenMonoUs int64 //nolint:revive // the name is fixed by code-standards §4 rule 3

// Clock is the loadgen monotonic clock. The sender takes all its timestamps from one Clock.
type Clock interface {
	// NowUs returns the current reading.
	NowUs() LoadgenMonoUs
	// SleepUntil blocks until NowUs() >= t or ctx is done; it returns ctx.Err() in the latter case.
	SleepUntil(ctx context.Context, t LoadgenMonoUs) error
}

// MonoClock is the real clock: microseconds since the clock was created, measured with Go's monotonic time.
type MonoClock struct{ origin time.Time }

// NewMonoClock returns a clock whose zero is now.
func NewMonoClock() *MonoClock { return &MonoClock{origin: time.Now()} }

// NowUs implements Clock.
func (c *MonoClock) NowUs() LoadgenMonoUs { return LoadgenMonoUs(time.Since(c.origin).Microseconds()) }

// SleepUntil implements Clock.
func (c *MonoClock) SleepUntil(ctx context.Context, t LoadgenMonoUs) error {
	d := time.Duration(t-c.NowUs()) * time.Microsecond
	if d <= 0 {
		return ctx.Err()
	}
	timer := time.NewTimer(d)
	defer timer.Stop()
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-timer.C:
		return nil
	}
}
