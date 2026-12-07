package picker

import (
	"bufio"
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sync"
	"sync/atomic"
)

// MinHMACKeyBytes is the shortest accepted per-run HMAC key.
const MinHMACKeyBytes = 32

// Hasher computes HMAC-SHA-256 under a per-run key (T16: decision traces never hold a raw request id, query string,
// header value or client IP; values are joined offline only by their HMAC under the same run key).
type Hasher struct{ key []byte }

// LoadHasher reads the key file (surrounding whitespace removed); the key must have at least MinHMACKeyBytes bytes.
func LoadHasher(path string) (*Hasher, error) {
	b, err := os.ReadFile(path) // #nosec G304 -- operator-supplied path (flag)
	if err != nil {
		return nil, fmt.Errorf("picker: HMAC key: %w", err)
	}
	b = bytes.TrimSpace(b)
	if len(b) < MinHMACKeyBytes {
		return nil, fmt.Errorf("picker: HMAC key has %d bytes, want ≥ %d", len(b), MinHMACKeyBytes)
	}
	return &Hasher{key: b}, nil
}

// NewHasher returns a Hasher for key (tests).
func NewHasher(key []byte) *Hasher { return &Hasher{key: bytes.Clone(key)} }

// Sum returns the lowercase hex HMAC-SHA-256 of v.
func (h *Hasher) Sum(v []byte) string {
	m := hmac.New(sha256.New, h.key)
	_, _ = m.Write(v)
	return hex.EncodeToString(m.Sum(nil))
}

// DecisionRecord is one line of the optional decision log (report §8 decision trace, stub fields only).
type DecisionRecord struct {
	PickerMonoNs int64  `json:"picker_mono_ns"` // since picker start, monotonic
	RIDHash      string `json:"rid_hash"`       // HMAC of x-request-id; "" if the header was absent
	Gateway      string `json:"gateway"`        // peer address of the ext_proc connection
	Class        string `json:"class"`
	Chosen       string `json:"chosen"`
	Reason       Reason `json:"reason"`
}

var safePart = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`)

// RunFile returns dataDir/runID/name after checking that runID and name are safe single path parts.
func RunFile(dataDir, runID, name string) (string, error) {
	if dataDir == "" || !safePart.MatchString(runID) || runID == "none" || !safePart.MatchString(name) {
		return "", errors.New("picker: unsafe data dir, run id or file name")
	}
	return filepath.Join(dataDir, runID, name), nil
}

// JSONLWriter writes JSON lines from one goroutine through a bounded queue; a full queue drops the record (counted),
// so the request path never blocks on disk.
type JSONLWriter struct {
	queue   chan any
	done    chan struct{}
	dropped atomic.Uint64
	written atomic.Uint64
	closeMu sync.Mutex
	closed  bool
	errMu   sync.Mutex
	err     error
}

// OpenJSONL creates path's directory and opens path for appending.
func OpenJSONL(path string, capacity int) (*JSONLWriter, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o750); err != nil {
		return nil, err
	}
	f, err := os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o640) // #nosec G304 -- RunFile-checked
	if err != nil {
		return nil, err
	}
	w := &JSONLWriter{queue: make(chan any, capacity), done: make(chan struct{})}
	go w.loop(f)
	return w, nil
}

// Write queues v; it never blocks.
func (w *JSONLWriter) Write(v any) {
	if w == nil {
		return
	}
	w.closeMu.Lock()
	defer w.closeMu.Unlock()
	if w.closed {
		w.dropped.Add(1)
		return
	}
	select {
	case w.queue <- v:
	default:
		w.dropped.Add(1)
	}
}

// Close drains the queue, flushes and closes the file; it returns the first write error.
func (w *JSONLWriter) Close() error {
	if w == nil {
		return nil
	}
	w.closeMu.Lock()
	if !w.closed {
		w.closed = true
		close(w.queue)
	}
	w.closeMu.Unlock()
	<-w.done
	w.errMu.Lock()
	defer w.errMu.Unlock()
	return w.err
}

// Counts returns the records written and dropped so far.
func (w *JSONLWriter) Counts() (written, dropped uint64) {
	if w == nil {
		return 0, 0
	}
	return w.written.Load(), w.dropped.Load()
}

func (w *JSONLWriter) loop(f *os.File) {
	defer close(w.done)
	bw := bufio.NewWriterSize(f, 64<<10)
	enc := json.NewEncoder(bw)
	for v := range w.queue {
		if err := enc.Encode(v); err != nil {
			w.setErr(err)
			continue
		}
		w.written.Add(1)
		if len(w.queue) == 0 {
			w.setErr(bw.Flush())
		}
	}
	w.setErr(bw.Flush())
	w.setErr(f.Close())
}

func (w *JSONLWriter) setErr(err error) {
	if err == nil {
		return
	}
	w.errMu.Lock()
	if w.err == nil {
		w.err = err
	}
	w.errMu.Unlock()
}
