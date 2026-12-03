package svc

import (
	"context"
	"errors"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// TestAdmissionBound: with C slots, never more than C holders at once, and every request is served eventually.
func TestAdmissionBound(t *testing.T) {
	const size, n = 3, 40
	a := NewAdmission(size)
	var cur, peak, done atomic.Int64
	var wg sync.WaitGroup
	for i := 0; i < n; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if err := a.Acquire(context.Background()); err != nil {
				t.Error(err)
				return
			}
			v := cur.Add(1)
			for {
				p := peak.Load()
				if v <= p || peak.CompareAndSwap(p, v) {
					break
				}
			}
			time.Sleep(2 * time.Millisecond)
			cur.Add(-1)
			a.Release()
			done.Add(1)
		}()
	}
	wg.Wait()
	if peak.Load() > size {
		t.Fatalf("peak holders %d > %d", peak.Load(), size)
	}
	if peak.Load() != size {
		t.Fatalf("peak holders %d: the semaphore never filled", peak.Load())
	}
	if done.Load() != n || a.InUse() != 0 || a.Waiting() != 0 {
		t.Fatalf("done %d, in use %d, waiting %d", done.Load(), a.InUse(), a.Waiting())
	}
}

func TestAdmissionWaitEndsWithContext(t *testing.T) {
	a := NewAdmission(1)
	if err := a.Acquire(context.Background()); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Millisecond)
	defer cancel()
	errc := make(chan error, 1)
	go func() { errc <- a.Acquire(ctx) }()
	deadline := time.Now().Add(time.Second)
	for a.Waiting() != 1 && time.Now().Before(deadline) {
		time.Sleep(time.Millisecond)
	}
	if a.Waiting() != 1 {
		t.Fatalf("waiting %d, want 1", a.Waiting())
	}
	if err := <-errc; !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("err %v", err)
	}
	if a.InUse() != 1 || a.Waiting() != 0 {
		t.Fatalf("in use %d, waiting %d", a.InUse(), a.Waiting())
	}
	a.Release()
	if a.Size() != 1 || a.InUse() != 0 {
		t.Fatalf("size %d in use %d", a.Size(), a.InUse())
	}
}
