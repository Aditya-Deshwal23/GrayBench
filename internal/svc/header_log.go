package svc

import (
	"bufio"
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
)

// MinHeaderLogKeyBytes is the shortest accepted per-run HMAC key of the header log.
const MinHeaderLogKeyBytes = 32

// HeaderLogRecord is one line of the testbed header log: the names of the headers svc received on one request and the
// HMAC-SHA-256 of each value under the run key — never a raw value (T16). The same key is used by the picker's decision
// log, so x-request-id and x-gateway-destination-endpoint can be compared offline by hash (AT-I01, AT-I09).
type HeaderLogRecord struct {
	PodUID  string              `json:"pod_uid"`
	Headers map[string][]string `json:"headers"` // lowercase name → HMACs of its values, in received order
}

// HeaderLog is a testbed-only request-header log (svc --debug-header-log; off by default, never in the product
// profile). It writes synchronously and flushes per record; it is meant for integration tests at low rates.
type HeaderLog struct {
	key    []byte
	podUID string

	mu   sync.Mutex
	file *os.File
	bw   *bufio.Writer
	err  error
	n    uint64
}

// LoadHeaderLogKey reads a key file (surrounding whitespace removed) of at least MinHeaderLogKeyBytes bytes.
func LoadHeaderLogKey(path string) ([]byte, error) {
	b, err := os.ReadFile(path) // #nosec G304 -- operator-supplied path (flag)
	if err != nil {
		return nil, fmt.Errorf("svc: header-log key: %w", err)
	}
	b = bytes.TrimSpace(b)
	if len(b) < MinHeaderLogKeyBytes {
		return nil, fmt.Errorf("svc: header-log key has %d bytes, want ≥ %d", len(b), MinHeaderLogKeyBytes)
	}
	return b, nil
}

// NewHeaderLog opens <dataDir>/<runID>/svc-headers-<podUID>.jsonl for appending.
func NewHeaderLog(dataDir, runID, podUID string, key []byte) (*HeaderLog, error) {
	if dataDir == "" || !safePathPart(runID) || runID == "none" || !safePathPart(podUID) {
		return nil, errors.New("svc: header log needs --data-dir, a safe GRAYBENCH_RUN_ID other than none and a pod UID")
	}
	if len(key) < MinHeaderLogKeyBytes {
		return nil, errors.New("svc: header log key too short")
	}
	dir := filepath.Join(dataDir, runID)
	if err := os.MkdirAll(dir, 0o750); err != nil {
		return nil, err
	}
	f, err := os.OpenFile(filepath.Join(dir, "svc-headers-"+podUID+".jsonl"), // #nosec G304 -- parts checked above
		os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o640)
	if err != nil {
		return nil, err
	}
	return &HeaderLog{key: bytes.Clone(key), podUID: podUID, file: f, bw: bufio.NewWriter(f)}, nil
}

// Sum returns the lowercase hex HMAC-SHA-256 of v under the run key.
func (l *HeaderLog) Sum(v string) string {
	m := hmac.New(sha256.New, l.key)
	_, _ = m.Write([]byte(v))
	return hex.EncodeToString(m.Sum(nil))
}

// Record returns the record for the received headers h.
func (l *HeaderLog) Record(h http.Header) HeaderLogRecord {
	m := make(map[string][]string, len(h))
	for name, vals := range h {
		k := strings.ToLower(name)
		for _, v := range vals {
			m[k] = append(m[k], l.Sum(v))
		}
	}
	return HeaderLogRecord{PodUID: l.podUID, Headers: m}
}

// Wrap logs the headers of every request, then calls next.
func (l *HeaderLog) Wrap(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		l.write(l.Record(r.Header))
		next.ServeHTTP(w, r)
	})
}

func (l *HeaderLog) write(rec HeaderLogRecord) {
	b, err := json.Marshal(rec)
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.err != nil || l.file == nil {
		return
	}
	if err == nil {
		_, err = l.bw.Write(append(b, '\n'))
	}
	if err == nil {
		err = l.bw.Flush()
	}
	if err != nil {
		l.err = err
		return
	}
	l.n++
}

// Close flushes and closes the file; it returns the first write error. Records written: Written.
func (l *HeaderLog) Close() error {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.file == nil {
		return l.err
	}
	ferr := l.bw.Flush()
	cerr := l.file.Close()
	l.file = nil
	return errors.Join(l.err, ferr, cerr)
}

// Written returns the number of records written.
func (l *HeaderLog) Written() uint64 {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.n
}
