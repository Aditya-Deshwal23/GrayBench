package feedback

import (
	"errors"
	"reflect"
	"testing"
	"time"
)

// fakeSource is a manually advanced monotonic source.
type fakeSource struct{ now time.Duration }

func (f *fakeSource) read() time.Duration { return f.now }

func TestElapsedSameClock(t *testing.T) {
	src := &fakeSource{now: 5 * time.Second}
	c := newClockWithSource(src.read)
	start := c.Now()
	src.now += 1234 * time.Microsecond
	end := c.Now()

	d, err := Elapsed(start, end)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d != 1234*time.Microsecond {
		t.Fatalf("elapsed = %v, want 1.234ms", d)
	}
}

// The clock rule: durations are never computed from timestamps taken in different clock
// domains (different hosts, or different processes on one host). Two Clocks with the very
// same underlying source still form different domains.
func TestElapsedRejectsDifferentClockDomains(t *testing.T) {
	src := &fakeSource{}
	podA := newClockWithSource(src.read)
	podB := newClockWithSource(src.read)

	start := podA.Now()
	src.now += time.Millisecond
	end := podB.Now()

	if _, err := Elapsed(start, end); !errors.Is(err, ErrCrossDomain) {
		t.Fatalf("err = %v, want ErrCrossDomain", err)
	}
	if _, err := Elapsed(end, start); !errors.Is(err, ErrCrossDomain) {
		t.Fatalf("reversed: err = %v, want ErrCrossDomain", err)
	}
}

func TestElapsedRejectsRestartedProcess(t *testing.T) {
	// A restarted process gets a new Clock, so readings before and after a restart cannot be
	// subtracted even on the same pod.
	before := NewClock().Now()
	after := NewClock().Now()
	if _, err := Elapsed(before, after); !errors.Is(err, ErrCrossDomain) {
		t.Fatalf("err = %v, want ErrCrossDomain", err)
	}
}

func TestElapsedRejectsInstantsNotFromAClock(t *testing.T) {
	c := NewClock()
	if _, err := Elapsed(Instant{}, c.Now()); !errors.Is(err, ErrZeroInstant) {
		t.Fatalf("err = %v, want ErrZeroInstant", err)
	}
	if _, err := Elapsed(c.Now(), Instant{}); !errors.Is(err, ErrZeroInstant) {
		t.Fatalf("err = %v, want ErrZeroInstant", err)
	}
}

func TestElapsedRejectsNegative(t *testing.T) {
	src := &fakeSource{now: time.Second}
	c := newClockWithSource(src.read)
	later := c.Now()
	src.now -= time.Millisecond
	earlier := c.Now()
	if _, err := Elapsed(later, earlier); !errors.Is(err, ErrNegativeElapsed) {
		t.Fatalf("err = %v, want ErrNegativeElapsed", err)
	}
}

func TestRealClockIsMonotonic(t *testing.T) {
	c := NewClock()
	prev := c.Now()
	for i := 0; i < 10000; i++ {
		cur := c.Now()
		if _, err := Elapsed(prev, cur); err != nil {
			t.Fatalf("iteration %d: %v", i, err)
		}
		prev = cur
	}
}

// Instant must not be constructible from a wall-clock time: it exposes no time.Time and no
// exported field, so a value received from another host cannot be turned into an Instant.
func TestInstantExposesNoWallClockOrExportedFields(t *testing.T) {
	typ := reflect.TypeOf(Instant{})
	for i := 0; i < typ.NumField(); i++ {
		f := typ.Field(i)
		if f.IsExported() {
			t.Errorf("Instant has exported field %s", f.Name)
		}
		if f.Type == reflect.TypeOf(time.Time{}) {
			t.Errorf("Instant field %s is a time.Time (wall clock)", f.Name)
		}
	}
}
