package loadgen

import (
	"bufio"
	"context"
	"errors"
	"io"
	"net"
	"net/http"
	"os"
	"sync"
	"syscall"
	"time"

	"graybench/internal/feedback"
)

// Error classes recorded in the err field (brief §E9). An empty err means a complete HTTP response was read.
const (
	ErrTimeout        = "timeout"
	ErrReset          = "reset"
	ErrRefused        = "refused"
	ErrOther          = "other"
	ErrClientOverload = "client_overload"
)

// Response headers loadgen records.
const (
	headerRequestID = "x-request-id"
	headerPod       = "x-graybench-pod"
	headerLoadgenID = "x-loadgen-id"
)

// hostClient is a minimal HTTP/1.1 keep-alive client for one target address. It exists because net/http's Transport
// transparently re-sends idempotent requests that fail on a reused connection; loadgen never retries (brief §R3,
// code-standards §4 rule 6). Every call has an explicit deadline that covers dial, write and the full body read.
type hostClient struct {
	addr    string
	host    string
	maxIdle int

	mu   sync.Mutex
	idle []*clientConn // LIFO: the most recently used connection is reused first
}

type clientConn struct {
	nc net.Conn
	br *bufio.Reader
}

type response struct {
	status         int
	requestID      string
	pod            string
	feedbackHeader bool
}

func newHostClient(addr, host string, maxIdle int) *hostClient {
	return &hostClient{addr: addr, host: host, maxIdle: maxIdle}
}

func (h *hostClient) get() *clientConn {
	h.mu.Lock()
	defer h.mu.Unlock()
	n := len(h.idle)
	if n == 0 {
		return nil
	}
	c := h.idle[n-1]
	h.idle = h.idle[:n-1]
	return c
}

func (h *hostClient) put(c *clientConn) {
	h.mu.Lock()
	if len(h.idle) < h.maxIdle {
		h.idle = append(h.idle, c)
		h.mu.Unlock()
		return
	}
	h.mu.Unlock()
	_ = c.nc.Close()
}

func (h *hostClient) closeIdle() {
	h.mu.Lock()
	idle := h.idle
	h.idle = nil
	h.mu.Unlock()
	for _, c := range idle {
		_ = c.nc.Close()
	}
}

// do sends "GET target" with the given x-loadgen-id and reads the whole response before deadline. It never retries.
func (h *hostClient) do(ctx context.Context, deadline time.Time, target, lid string) (response, error) {
	c := h.get()
	if c == nil {
		d := net.Dialer{Deadline: deadline}
		nc, err := d.DialContext(ctx, "tcp", h.addr)
		if err != nil {
			return response{}, err
		}
		c = &clientConn{nc: nc, br: bufio.NewReaderSize(nc, 4096)}
	}
	resp, reusable, err := c.roundTrip(deadline, h.host, target, lid)
	if err != nil || !reusable {
		_ = c.nc.Close()
		return resp, err
	}
	h.put(c)
	return resp, nil
}

func (c *clientConn) roundTrip(deadline time.Time, host, target, lid string) (response, bool, error) {
	if err := c.nc.SetDeadline(deadline); err != nil {
		return response{}, false, err
	}
	req := "GET " + target + " HTTP/1.1\r\nHost: " + host + "\r\n" + headerLoadgenID + ": " + lid +
		"\r\nUser-Agent: graybench-loadgen\r\n\r\n"
	if _, err := io.WriteString(c.nc, req); err != nil {
		return response{}, false, err
	}
	resp, err := http.ReadResponse(c.br, &http.Request{Method: http.MethodGet})
	if err != nil {
		return response{}, false, err
	}
	out := response{
		status: resp.StatusCode, requestID: resp.Header.Get(headerRequestID), pod: resp.Header.Get(headerPod),
		feedbackHeader: resp.Header.Get(feedback.HeaderName) != "",
	}
	_, err = io.Copy(io.Discard, resp.Body)
	_ = resp.Body.Close()
	if err != nil {
		return out, false, err
	}
	if resp.Close || c.br.Buffered() != 0 {
		return out, false, nil
	}
	if err := c.nc.SetDeadline(time.Time{}); err != nil {
		return out, false, nil
	}
	return out, true, nil
}

// classifyErr maps a transport error to timeout | reset | refused | other.
func classifyErr(err error) string {
	var ne net.Error
	switch {
	case errors.Is(err, context.DeadlineExceeded), errors.Is(err, os.ErrDeadlineExceeded),
		errors.As(err, &ne) && ne.Timeout():
		return ErrTimeout
	case errors.Is(err, syscall.ECONNREFUSED):
		return ErrRefused
	case errors.Is(err, syscall.ECONNRESET), errors.Is(err, syscall.EPIPE), errors.Is(err, io.EOF),
		errors.Is(err, io.ErrUnexpectedEOF):
		// The peer closed or reset the connection before the response was complete.
		return ErrReset
	default:
		return ErrOther
	}
}
