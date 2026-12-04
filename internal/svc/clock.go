package svc

import (
	"time"

	"graybench/internal/feedback"
)

type podMonoClock struct{ origin time.Time }

// NewPodClock creates the svc-owned monotonic clock source for one process.
func NewPodClock() feedback.PodClock { return &podMonoClock{origin: time.Now()} }

func (c *podMonoClock) NowUs() feedback.PodMonoUs {
	return feedback.PodMonoUs(time.Since(c.origin).Microseconds())
}
