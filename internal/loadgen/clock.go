package loadgen

import (
	"context"
	"time"

	"graybench/internal/feedback"
)

// MonoUs aliases the feedback-owned loadgen monotonic time type, avoiding a duplicate clock-domain type.
type MonoUs = feedback.LoadgenMonoUs

// Clock is the loadgen monotonic clock. The sender takes all its timestamps from one Clock.
type Clock interface {
	// NowUs returns the current reading.
	NowUs() MonoUs
	// SleepUntil blocks until NowUs() >= t or ctx is done; it returns ctx.Err() in the latter case.
	SleepUntil(ctx context.Context, t MonoUs) error
}

// MonoClock is the real clock: microseconds since the clock was created, measured with Go's monotonic time.
type MonoClock struct{ origin time.Time }

// NewMonoClock returns a clock whose zero is now.
func NewMonoClock() *MonoClock { return &MonoClock{origin: time.Now()} }

// NowUs implements Clock.
func (c *MonoClock) NowUs() MonoUs {
	return MonoUs(time.Since(c.origin).Microseconds())
}

// SleepUntil implements Clock.
func (c *MonoClock) SleepUntil(ctx context.Context, t MonoUs) error {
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
