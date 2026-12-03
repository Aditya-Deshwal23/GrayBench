package svc

import (
	"net/http"
	"net/http/httptest"
	"strconv"
	"testing"
	"time"
)

func TestDepStubDelayAndBytes(t *testing.T) {
	d, err := NewDepStub(250)
	if err != nil {
		t.Fatal(err)
	}
	var asked []time.Duration
	d.after = func(dur time.Duration) <-chan time.Time {
		asked = append(asked, dur)
		c := make(chan time.Time, 1)
		c <- time.Time{}
		return c
	}
	for _, n := range []int{1, ExportUnitBytes, 3 * ExportUnitBytes / 2} {
		rec := httptest.NewRecorder()
		d.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/dep?bytes="+strconv.Itoa(n), nil))
		if rec.Code != http.StatusOK || rec.Body.Len() != n {
			t.Fatalf("bytes=%d: %d, %d bytes", n, rec.Code, rec.Body.Len())
		}
	}
	want := []time.Duration{15 * time.Microsecond, 250 * time.Millisecond, 375 * time.Millisecond}
	for i := range want {
		if asked[i] != want[i] {
			t.Errorf("delay %d: %v, want %v", i, asked[i], want[i])
		}
	}
}

func TestDepStubWaitsOnTimer(t *testing.T) {
	d, err := NewDepStub(40) // 40 ms per unit
	if err != nil {
		t.Fatal(err)
	}
	start := time.Now()
	rec := httptest.NewRecorder()
	d.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/dep?bytes="+strconv.Itoa(ExportUnitBytes), nil))
	if el := time.Since(start); rec.Code != http.StatusOK || el < 40*time.Millisecond {
		t.Fatalf("status %d after %v, want ≥ 40 ms", rec.Code, el)
	}
}

func TestDepStubBadInput(t *testing.T) {
	d, _ := NewDepStub(10)
	for _, q := range []string{"", "bytes=0", "bytes=-3", "bytes=x", "bytes=1048577"} {
		rec := httptest.NewRecorder()
		d.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/dep?"+q, nil))
		if rec.Code != http.StatusBadRequest {
			t.Errorf("%q: %d", q, rec.Code)
		}
	}
	for _, v := range []float64{0, -1} {
		if _, err := NewDepStub(v); err == nil {
			t.Errorf("base delay %g accepted", v)
		}
	}
}
