package svc

import (
	"bytes"
	"context"
	"errors"
	"net/http"
	"net/url"
	"time"

	"graybench/internal/classes"
	"graybench/internal/feedback"
)

type requestTiming struct {
	waitUs feedback.PodDurUs
	svcUs  feedback.PodDurUs
	acnt   uint64
}

type responseCapture struct {
	header http.Header
	body   bytes.Buffer
	status int
}

type responseStatusWriter struct {
	http.ResponseWriter
	status int
}

func newResponseCapture(w http.ResponseWriter) *responseCapture {
	header := make(http.Header, len(w.Header()))
	for key, values := range w.Header() {
		header[key] = append([]string(nil), values...)
	}
	return &responseCapture{header: header}
}

func (w *responseStatusWriter) WriteHeader(status int) {
	if w.status == 0 {
		w.status = status
	}
	w.ResponseWriter.WriteHeader(status)
}

func (w *responseStatusWriter) Write(b []byte) (int, error) {
	if w.status == 0 {
		w.status = http.StatusOK
	}
	return w.ResponseWriter.Write(b)
}

func (w *responseStatusWriter) statusCode() int {
	if w.status == 0 {
		return http.StatusOK
	}
	return w.status
}

func (w *responseCapture) Header() http.Header { return w.header }

func (w *responseCapture) WriteHeader(status int) {
	if w.status == 0 {
		w.status = status
	}
}

func (w *responseCapture) Write(b []byte) (int, error) {
	if w.status == 0 {
		w.status = http.StatusOK
	}
	return w.body.Write(b)
}

func (w *responseCapture) statusCode() int {
	if w.status == 0 {
		return http.StatusOK
	}
	return w.status
}

func (w *responseCapture) flushTo(dst http.ResponseWriter) error {
	for key, values := range w.header {
		dst.Header()[key] = append([]string(nil), values...)
	}
	dst.WriteHeader(w.statusCode())
	_, err := dst.Write(w.body.Bytes())
	return err
}

// admit measures server acceptance to semaphore acquisition separately from handler service time.
func (s *Service) admit(c classes.Class, h func(context.Context, url.Values) (any, error)) http.Handler {
	timeout := time.Duration(c.RouteTimeoutMs) * time.Millisecond
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if s.cfg.FeedbackMode == FeedbackOff {
			s.serveAdmitted(w, r, c, h, timeout, nil, 0)
			return
		}

		entryUs := s.clock.NowUs()
		var captured *responseCapture
		var statusWriter *responseStatusWriter
		var responseWriter http.ResponseWriter
		if s.cfg.FeedbackMode.hasHeader() {
			captured = newResponseCapture(w)
			responseWriter = captured
		} else {
			statusWriter = &responseStatusWriter{ResponseWriter: w}
			responseWriter = statusWriter
		}
		timing := &requestTiming{}
		s.serveAdmitted(responseWriter, r, c, h, timeout, timing, entryUs)

		outcome := feedback.OutcomeOK
		if r.Context().Err() != nil {
			outcome = feedback.OutcomeCancel
		} else if responseStatus(captured, statusWriter) >= http.StatusInternalServerError {
			outcome = feedback.OutcomeError
		}
		inf := s.inflight.Load()
		if inf < 0 {
			inf = 0
		}
		receipt := feedback.Receipt{
			Version: 2, RID: r.Header.Get("x-request-id"), Pod: s.cfg.PodUID, Epoch: s.cfg.Epoch,
			Class: c.Name, SvcUs: timing.svcUs, WaitUs: timing.waitUs,
			Qlen: s.admission.Waiting(), Inf: inf, Acnt: timing.acnt, Outcome: outcome,
		}
		if s.cfg.FeedbackMode.hasHeader() {
			header, err := feedback.EncodeHeader(receipt)
			if err != nil {
				s.reportFeedbackError(err)
			} else {
				captured.Header().Set(feedback.HeaderName, header)
			}
		}
		if captured != nil {
			if err := captured.flushTo(w); err != nil {
				s.reportFeedbackError(err)
			}
		}
		if s.cfg.FeedbackMode.hasLog() && s.receipts != nil {
			s.receipts.Record(ReceiptLogRecord{
				Receipt: receipt, LID: r.Header.Get("x-loadgen-id"), TPodUs: s.clock.NowUs(),
			})
		}
	})
}

func responseStatus(captured *responseCapture, statusWriter *responseStatusWriter) int {
	if captured != nil {
		return captured.statusCode()
	}
	return statusWriter.statusCode()
}

func (s *Service) serveAdmitted(
	w http.ResponseWriter,
	r *http.Request,
	c classes.Class,
	h func(context.Context, url.Values) (any, error),
	timeout time.Duration,
	timing *requestTiming,
	entryUs feedback.PodMonoUs,
) {
	ctx, cancel := context.WithTimeout(r.Context(), timeout)
	defer cancel()
	if err := s.admission.Acquire(ctx); err != nil {
		if timing != nil {
			timing.waitUs = s.clock.NowUs().Sub(entryUs)
			timing.acnt = s.acnt.Load()
		}
		writeText(w, http.StatusServiceUnavailable, "admission: "+err.Error())
		return
	}
	if timing != nil {
		startUs := s.clock.NowUs()
		timing.waitUs = startUs.Sub(entryUs)
		timing.acnt = s.acnt.Add(1)
		s.inflight.Add(1)
		defer s.inflight.Add(-1)
	}
	defer s.admission.Release()

	var handlerStart feedback.PodMonoUs
	if timing != nil {
		handlerStart = s.clock.NowUs()
	}
	body, err := h(ctx, r.URL.Query())
	if timing != nil {
		timing.svcUs = s.clock.NowUs().Sub(handlerStart)
	}
	var bad errBadRequest
	switch {
	case errors.As(err, &bad):
		writeText(w, http.StatusBadRequest, bad.msg)
	case err != nil && ctx.Err() != nil:
		writeText(w, http.StatusServiceUnavailable, c.Name+": "+ctx.Err().Error())
	case err != nil:
		writeText(w, http.StatusInternalServerError, c.Name+": internal error")
	default:
		writeJSON(w, body)
	}
}

func (s *Service) reportFeedbackError(err error) {
	if s.cfg.OnFeedbackError != nil {
		s.cfg.OnFeedbackError(err)
	}
}
