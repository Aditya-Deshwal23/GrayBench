package feedback

import (
	"math"
	"reflect"
	"testing"
)

func TestClockTypesAreDistinct(t *testing.T) {
	types := []any{PodMonoUs(0), PodDurUs(0), PickerMonoMs(0), PickerDurUs(0), LoadgenMonoUs(0)}
	for i := range types {
		for j := i + 1; j < len(types); j++ {
			if reflect.TypeOf(types[i]) == reflect.TypeOf(types[j]) {
				t.Errorf("%T and %T are the same type", types[i], types[j])
			}
		}
	}
}

func TestSubUsesMatchingClockType(t *testing.T) {
	if got := PodMonoUs(3100).Sub(PodMonoUs(100)); got != 3000 {
		t.Fatalf("pod duration = %d, want 3000", got)
	}
	if got := PickerMonoMs(9).Sub(PickerMonoMs(4)); got != 5000 {
		t.Fatalf("picker duration = %d, want 5000", got)
	}
	if got := PodDurUs(17).Sub(PodDurUs(5)); got != 12 {
		t.Fatalf("pod duration difference = %d, want 12", got)
	}
	if got := PickerDurUs(20).Sub(PickerDurUs(8)); got != 12 {
		t.Fatalf("picker duration difference = %d, want 12", got)
	}
}

func TestPlausibleServiceWorkedNumbers(t *testing.T) {
	cases := []struct {
		name string
		l    PickerDurUs
		w, s PodDurUs
		want PodDurUs
	}{
		{name: "delta floor", l: 500, w: 100, s: 0, want: 0},
		{name: "proportional delta", l: 3_000_000, w: 100_000, s: 1_000_000, want: 2_897_000},
		{name: "picker latency below wait", l: 5_000, w: 6_000, s: 1_200, want: 1_200},
		{name: "reported service dominates", l: 10_000, w: 2_000, s: 8_000, want: 8_000},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := PlausibleService(tc.l, tc.w, tc.s); got != tc.want {
				t.Fatalf("PlausibleService(%d, %d, %d) = %d, want %d", tc.l, tc.w, tc.s, got, tc.want)
			}
		})
	}
	if got := PlausibleService(PickerDurUs(math.MaxInt64), 0, 0); got <= 0 {
		t.Fatalf("large picker duration produced %d", got)
	}
}

func TestAcntDeltaModular(t *testing.T) {
	cases := []struct{ prev, cur, want uint64 }{
		{0, 0, 0},
		{10, 18, 8},
		{math.MaxUint64 - 2, 5, 8},
		{math.MaxUint64, 0, 1},
	}
	for _, c := range cases {
		if got := AcntDelta(c.prev, c.cur); got != c.want {
			t.Errorf("AcntDelta(%d, %d) = %d, want %d", c.prev, c.cur, got, c.want)
		}
	}
}
