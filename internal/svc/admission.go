package svc

import (
	"context"
	"sync/atomic"
)

// Admission is the per-pod admission semaphore of size C (architecture §5.1; brief §S2: C = 8) in front of every
// class handler. In P-M1.3 it only bounds concurrency; the receipts that report its wait and queue length come in
// P-M1.4. A waiting request leaves when its context ends (route timeout or client cancel); nothing is rejected.
type Admission struct {
	slots   chan struct{}
	waiting atomic.Int64
}

// NewAdmission returns a semaphore with size slots (size ≥ 1).
func NewAdmission(size int) *Admission {
	if size < 1 {
		size = 1
	}
	return &Admission{slots: make(chan struct{}, size)}
}

// Acquire blocks until a slot is free or ctx is done (then it returns ctx.Err() and holds no slot).
func (a *Admission) Acquire(ctx context.Context) error {
	select {
	case a.slots <- struct{}{}:
		return nil
	default:
	}
	a.waiting.Add(1)
	defer a.waiting.Add(-1)
	select {
	case a.slots <- struct{}{}:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}

// Release frees a slot taken by a successful Acquire.
func (a *Admission) Release() { <-a.slots }

// Size returns the number of slots.
func (a *Admission) Size() int { return cap(a.slots) }

// InUse returns the number of slots held now.
func (a *Admission) InUse() int { return len(a.slots) }

// Waiting returns the number of requests waiting for a slot now.
func (a *Admission) Waiting() int64 { return a.waiting.Load() }
