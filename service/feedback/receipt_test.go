package feedback

import (
	"math"
	"reflect"
	"testing"
	"time"
)

// The receipt carries exactly the documented field names, in the documented spelling.
func TestReceiptFieldNamesAreTheDocumentedOnes(t *testing.T) {
	want := []string{"pod", "epoch", "wait_us", "svc_us", "inf", "acnt"}
	typ := reflect.TypeOf(Receipt{})
	if typ.NumField() != len(want) {
		t.Fatalf("Receipt has %d fields, want %d", typ.NumField(), len(want))
	}
	for i, name := range want {
		if got := typ.Field(i).Tag.Get("receipt"); got != name {
			t.Errorf("field %d tag = %q, want %q", i, got, name)
		}
	}
}

func TestReceiptFieldTypes(t *testing.T) {
	typ := reflect.TypeOf(Receipt{})
	u64 := reflect.TypeOf(uint64(0))
	u64p := reflect.TypeOf((*uint64)(nil))
	str := reflect.TypeOf("")
	want := map[string]reflect.Type{
		"pod": str, "epoch": str,
		"svc_us": u64, "acnt": u64, // acnt is uint64 (code-standards rule 11)
		"wait_us": u64p, "inf": u64p, // not measured yet: nil means "not measured"
	}
	for i := 0; i < typ.NumField(); i++ {
		f := typ.Field(i)
		if f.Type != want[f.Tag.Get("receipt")] {
			t.Errorf("%s has type %v, want %v", f.Tag.Get("receipt"), f.Type, want[f.Tag.Get("receipt")])
		}
	}
}

// Receipts carry durations and counters only. A timestamp field would let a receiver on
// another host subtract it from its own clock, which the clock rule forbids.
func TestReceiptCarriesNoTimestamps(t *testing.T) {
	typ := reflect.TypeOf(Receipt{})
	for i := 0; i < typ.NumField(); i++ {
		ft := typ.Field(i).Type
		if ft.Kind() == reflect.Pointer {
			ft = ft.Elem()
		}
		if ft == reflect.TypeOf(time.Time{}) || ft == reflect.TypeOf(Instant{}) {
			t.Errorf("Receipt field %s is a timestamp type %v", typ.Field(i).Name, ft)
		}
	}
}

func TestHeaderNameIsDocumented(t *testing.T) {
	if HeaderName != "x-graybench-feedback" {
		t.Fatalf("HeaderName = %q", HeaderName)
	}
}

func TestAcntDeltaModular(t *testing.T) {
	cases := []struct{ prev, cur, want uint64 }{
		{0, 0, 0},
		{10, 18, 8},
		{math.MaxUint64 - 2, 5, 8}, // wraps through zero
		{math.MaxUint64, 0, 1},
	}
	for _, c := range cases {
		if got := AcntDelta(c.prev, c.cur); got != c.want {
			t.Errorf("AcntDelta(%d, %d) = %d, want %d", c.prev, c.cur, got, c.want)
		}
	}
}
