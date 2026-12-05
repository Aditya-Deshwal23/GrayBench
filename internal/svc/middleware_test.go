package svc

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"graybench/internal/classes"
	"graybench/internal/feedback"
)

type fakePodClock struct{ now atomic.Int64 }

func (c *fakePodClock) NowUs() feedback.PodMonoUs   { return feedback.PodMonoUs(c.now.Load()) }
func (c *fakePodClock) advance(d feedback.PodDurUs) { c.now.Add(int64(d)) }

func newFeedbackService(t *testing.T, mode FeedbackMode, clock feedback.PodClock, concurrency int) *Service {
	t.Helper()
	s := &Service{
		cfg: Config{
			PodUID: "pod-uid-test", Epoch: 1_733_323_200, FeedbackMode: mode,
		},
		admission: NewAdmission(concurrency),
		clock:     clock,
	}
	if mode.hasLog() {
		var err error
		s.receipts, err = NewReceiptLogger(t.TempDir(), "run-test", s.cfg.PodUID)
		if err != nil {
			t.Fatal(err)
		}
	}
	t.Cleanup(func() {
		if err := s.Close(); err != nil {
			t.Errorf("close receipt log: %v", err)
		}
	})
	return s
}

func fakeClass() classes.Class {
	return classes.Class{Name: "read", Method: http.MethodGet, Path: "/fake", RouteTimeoutMs: 100}
}

func fakeHandler(fn func(context.Context) error) func(context.Context, url.Values) (any, error) {
	return func(ctx context.Context, _ url.Values) (any, error) {
		if fn != nil {
			if err := fn(ctx); err != nil {
				return nil, err
			}
		}
		return map[string]bool{"ok": true}, nil
	}
}

func feedbackRequest() *http.Request {
	r := httptest.NewRequest(http.MethodGet, "/fake?size=1&token=query-secret", nil)
	r.Header.Set("x-request-id", "rid-123")
	r.Header.Set("x-loadgen-id", "91120-1")
	r.Header.Set("Authorization", "Bearer auth-secret")
	r.Header.Set("Cookie", "session=cookie-secret")
	r.RemoteAddr = "192.0.2.5:1234"
	r.Header.Set("Authorization", "Bearer test-auth-value")
	return r
}

func decodeReceiptHeader(t *testing.T, rec *httptest.ResponseRecorder) feedback.Receipt {
	t.Helper()
	wire := rec.Header().Get(feedback.HeaderName)
	if wire == "" {
		t.Fatal("feedback header is absent")
	}
	receipt, err := feedback.ParseHeader(wire)
	if err != nil {
		t.Fatalf("parse feedback header: %v", err)
	}
	return receipt
}

func TestFeedbackModesAndLogMatchesHeader(t *testing.T) {
	cases := []struct {
		mode       FeedbackMode
		wantHeader bool
		wantLog    bool
	}{
		{mode: FeedbackOff},
		{mode: FeedbackHeader, wantHeader: true},
		{mode: FeedbackLog, wantLog: true},
		{mode: FeedbackBoth, wantHeader: true, wantLog: true},
	}
	for _, tc := range cases {
		t.Run(string(tc.mode), func(t *testing.T) {
			clock := &fakePodClock{}
			s := newFeedbackService(t, tc.mode, clock, 8)
			h := s.admit(fakeClass(), fakeHandler(func(context.Context) error {
				clock.advance(2500)
				return nil
			}))
			rec := httptest.NewRecorder()
			h.ServeHTTP(rec, feedbackRequest())
			if rec.Code != http.StatusOK {
				t.Fatalf("status %d: %s", rec.Code, rec.Body.String())
			}
			gotHeader := rec.Header().Get(feedback.HeaderName) != ""
			if gotHeader != tc.wantHeader {
				t.Fatalf("feedback header present=%v, want %v", gotHeader, tc.wantHeader)
			}
			if !tc.wantLog {
				return
			}

			headerReceipt := feedback.Receipt{}
			if tc.wantHeader {
				headerReceipt = decodeReceiptHeader(t, rec)
			}
			if err := s.Close(); err != nil {
				t.Fatal(err)
			}
			data, err := os.ReadFile(s.receipts.file.Name())
			if err != nil {
				t.Fatal(err)
			}
			if strings.Contains(string(data), "query-secret") || strings.Contains(string(data), "test-auth-value") ||
				strings.Contains(string(data), "cookie-secret") || strings.Contains(string(data), "192.0.2.5") {
				t.Fatalf("receipt log contains request-sensitive data: %s", data)
			}
			var logged ReceiptLogRecord
			if err := json.Unmarshal([]byte(strings.TrimSpace(string(data))), &logged); err != nil {
				t.Fatal(err)
			}
			if logged.RID != "rid-123" || logged.Pod != s.cfg.PodUID || logged.Epoch != s.cfg.Epoch ||
				logged.Class != "read" || logged.SvcUs != 2500 || logged.WaitUs != 0 ||
				logged.LID != "91120-1" || logged.TPodUs != 2500 || logged.Outcome != feedback.OutcomeOK ||
				logged.Version != 2 || logged.Acnt != 1 {
				t.Fatalf("receipt log record: %+v", logged)
			}
			if tc.wantHeader && !equalReceipt(headerReceipt, logged.Receipt) {
				t.Fatalf("header %+v differs from log %+v", headerReceipt, logged.Receipt)
			}
		})
	}
}

func equalReceipt(a, b feedback.Receipt) bool { return a == b }

func TestFeedbackAdmissionWaitAndHandlerDurationBoundaries(t *testing.T) {
	clock := &fakePodClock{}
	s := newFeedbackService(t, FeedbackHeader, clock, 1)
	if err := s.admission.Acquire(context.Background()); err != nil {
		t.Fatal(err)
	}
	done := make(chan *httptest.ResponseRecorder, 1)
	go func() {
		rec := httptest.NewRecorder()
		s.admit(fakeClass(), fakeHandler(func(context.Context) error {
			clock.advance(2000)
			return nil
		})).ServeHTTP(rec, feedbackRequest())
		done <- rec
	}()
	deadline := time.Now().Add(time.Second)
	for s.admission.Waiting() != 1 && time.Now().Before(deadline) {
		time.Sleep(time.Millisecond)
	}
	if s.admission.Waiting() != 1 {
		t.Fatal("request did not wait for admission")
	}
	clock.advance(1000)
	s.admission.Release()
	rec := <-done
	receipt := decodeReceiptHeader(t, rec)
	if receipt.WaitUs != 1000 || receipt.SvcUs != 2000 || receipt.Qlen != 0 || receipt.Inf != 0 {
		t.Fatalf("receipt boundaries: wait=%d svc=%d qlen=%d inf=%d",
			receipt.WaitUs, receipt.SvcUs, receipt.Qlen, receipt.Inf)
	}
}

func TestFeedbackOutcomes(t *testing.T) {
	t.Run("cancel", func(t *testing.T) {
		clock := &fakePodClock{}
		s := newFeedbackService(t, FeedbackHeader, clock, 1)
		ctx, cancel := context.WithCancel(context.Background())
		done := make(chan *httptest.ResponseRecorder, 1)
		go func() {
			req := feedbackRequest().WithContext(ctx)
			rec := httptest.NewRecorder()
			s.admit(fakeClass(), func(ctx context.Context, _ url.Values) (any, error) {
				<-ctx.Done()
				return nil, ctx.Err()
			}).ServeHTTP(rec, req)
			done <- rec
		}()
		cancel()
		rec := <-done
		if got := decodeReceiptHeader(t, rec).Outcome; got != feedback.OutcomeCancel {
			t.Fatalf("outcome %q, want cancel", got)
		}
	})
	t.Run("handler error", func(t *testing.T) {
		s := newFeedbackService(t, FeedbackHeader, &fakePodClock{}, 1)
		rec := httptest.NewRecorder()
		s.admit(fakeClass(), func(context.Context, url.Values) (any, error) {
			return nil, errors.New("private backend detail")
		}).ServeHTTP(rec, feedbackRequest())
		if rec.Code != http.StatusInternalServerError {
			t.Fatalf("status %d, want 500", rec.Code)
		}
		if got := decodeReceiptHeader(t, rec).Outcome; got != feedback.OutcomeError {
			t.Fatalf("outcome %q, want err", got)
		}
	})
	t.Run("log handler error", func(t *testing.T) {
		s := newFeedbackService(t, FeedbackLog, &fakePodClock{}, 1)
		rec := httptest.NewRecorder()
		s.admit(fakeClass(), func(context.Context, url.Values) (any, error) {
			return nil, errors.New("private backend detail")
		}).ServeHTTP(rec, feedbackRequest())
		if rec.Code != http.StatusInternalServerError {
			t.Fatalf("status %d, want 500", rec.Code)
		}
		if err := s.Close(); err != nil {
			t.Fatal(err)
		}
		data, err := os.ReadFile(s.receipts.file.Name())
		if err != nil {
			t.Fatal(err)
		}
		var logged ReceiptLogRecord
		if err := json.Unmarshal([]byte(strings.TrimSpace(string(data))), &logged); err != nil {
			t.Fatal(err)
		}
		if logged.Outcome != feedback.OutcomeError {
			t.Fatalf("logged outcome %q, want err", logged.Outcome)
		}
	})
	t.Run("admission rejected", func(t *testing.T) {
		s := newFeedbackService(t, FeedbackHeader, &fakePodClock{}, 1)
		if err := s.admission.Acquire(context.Background()); err != nil {
			t.Fatal(err)
		}
		defer s.admission.Release()
		class := fakeClass()
		class.RouteTimeoutMs = 1
		rec := httptest.NewRecorder()
		s.admit(class, fakeHandler(nil)).ServeHTTP(rec, feedbackRequest())
		if rec.Code != http.StatusServiceUnavailable {
			t.Fatalf("status %d, want 503", rec.Code)
		}
		got := decodeReceiptHeader(t, rec)
		if got.Outcome != feedback.OutcomeError || got.Acnt != 0 || got.Inf != 0 {
			t.Fatalf("rejected receipt: %+v", got)
		}
	})
}

func TestFeedbackCountersUnderConcurrentRequests(t *testing.T) {
	const n = 1000
	clock := &fakePodClock{}
	s := newFeedbackService(t, FeedbackLog, clock, 16)
	class := fakeClass()
	class.RouteTimeoutMs = 60_000 // Keep queued requests from timing out before they acquire admission.
	h := s.admit(class, fakeHandler(func(context.Context) error {
		return nil
	}))
	var wg sync.WaitGroup
	for i := 0; i < n; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			h.ServeHTTP(httptest.NewRecorder(), feedbackRequest())
		}()
	}
	wg.Wait()
	if err := s.Close(); err != nil {
		t.Fatal(err)
	}
	data, err := os.ReadFile(s.receipts.file.Name())
	if err != nil {
		t.Fatal(err)
	}
	seen := make(map[uint64]bool, n)
	for _, line := range strings.Split(strings.TrimSpace(string(data)), "\n") {
		var r ReceiptLogRecord
		if err := json.Unmarshal([]byte(line), &r); err != nil {
			t.Fatal(err)
		}
		if r.Acnt == 0 || r.Acnt > n || seen[r.Acnt] {
			t.Fatalf("duplicate or invalid acnt %d", r.Acnt)
		}
		seen[r.Acnt] = true
		if r.Inf < 0 || r.Inf > 16 || r.Qlen < 0 || r.SvcUs != 0 {
			t.Fatalf("inconsistent receipt counters: %+v", r)
		}
	}
	if len(seen) != n || s.ReceiptLogStatus().Dropped != 0 {
		t.Fatalf("records %d, dropped %d; want %d and 0", len(seen), s.ReceiptLogStatus().Dropped, n)
	}
}
