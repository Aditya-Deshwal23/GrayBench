package svc

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"graybench/internal/feedback"
)

const receiptQueueCapacity = 4096

// ReceiptLogRecord is one readable JSON Lines record from the svc pod.
type ReceiptLogRecord struct {
	feedback.Receipt
	LID    string             `json:"lid"`
	TPodUs feedback.PodMonoUs `json:"t_pod_us"`
}

// ReceiptLogStatus exposes the asynchronous writer's drop count and any write failure.
type ReceiptLogStatus struct {
	Dropped uint64 `json:"dropped"`
	Error   string `json:"error,omitempty"`
}

// ReceiptLogger has one buffered writer goroutine and a bounded, non-blocking request queue.
type ReceiptLogger struct {
	queue chan ReceiptLogRecord
	stop  chan struct{}
	done  chan struct{}

	mu       sync.RWMutex
	closed   bool
	errMu    sync.RWMutex
	writeErr error
	failed   atomic.Bool
	dropped  atomic.Uint64
	file     *os.File
}

// SwitchRun closes the old receipt file and opens the new run file without holding queued records across files.
func (l *ReceiptLogger) SwitchRun(runID, podUID, dataDir string) error {
	l.mu.Lock()
	defer l.mu.Unlock()
	if runID == "" || !safePathPart(runID) || runID == "none" {
		return errors.New("svc: unsafe run_id")
	}
	if podUID == "" || !safePathPart(podUID) {
		return errors.New("svc: unsafe pod UID")
	}
	l.closed = true
	close(l.stop)
	<-l.done
	runDir := filepath.Join(dataDir, runID)
	if err := os.MkdirAll(runDir, 0o750); err != nil {
		return err
	}
	path := filepath.Join(runDir, "receipts-"+podUID+".jsonl")
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		return err
	}
	l.queue = make(chan ReceiptLogRecord, receiptQueueCapacity)
	l.stop = make(chan struct{})
	l.done = make(chan struct{})
	l.closed = false
	l.failed.Store(false)
	l.writeErr = nil
	l.file = file
	go l.writeLoop()
	return nil
}

// NewReceiptLogger creates an exclusive plain-JSONL file for one run and pod.
func NewReceiptLogger(dataDir, runID, podUID string) (*ReceiptLogger, error) {
	if !safePathPart(runID) || runID == "none" {
		return nil, errors.New("svc: receipt logging requires a safe GRAYBENCH_RUN_ID other than none")
	}
	if !safePathPart(podUID) {
		return nil, errors.New("svc: receipt logging requires a safe POD_UID")
	}
	if dataDir == "" {
		return nil, errors.New("svc: receipt logging requires --data-dir")
	}
	runDir := filepath.Join(dataDir, runID)
	if err := os.MkdirAll(runDir, 0o750); err != nil {
		return nil, fmt.Errorf("svc: create receipt directory: %w", err)
	}
	path := filepath.Join(runDir, "receipts-"+podUID+".jsonl")
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		return nil, fmt.Errorf("svc: open receipt log: %w", err)
	}
	l := &ReceiptLogger{
		queue: make(chan ReceiptLogRecord, receiptQueueCapacity),
		stop:  make(chan struct{}),
		done:  make(chan struct{}),
		file:  file,
	}
	go l.writeLoop()
	return l, nil
}

func safePathPart(value string) bool {
	if value == "" || value == "." || value == ".." || filepath.IsAbs(value) || filepath.Base(value) != value {
		return false
	}
	return strings.IndexFunc(value, func(r rune) bool {
		switch {
		case r >= 'a' && r <= 'z', r >= 'A' && r <= 'Z', r >= '0' && r <= '9', r == '-', r == '_', r == '.':
			return false
		default:
			return true
		}
	}) < 0
}

// Record enqueues without waiting for disk; a full or closed queue increments the drop counter.
func (l *ReceiptLogger) Record(record ReceiptLogRecord) {
	l.mu.RLock()
	defer l.mu.RUnlock()
	if l.closed || l.failed.Load() {
		l.dropped.Add(1)
		return
	}
	select {
	case l.queue <- record:
	default:
		l.dropped.Add(1)
	}
}

// Status returns the current counter and the first asynchronous write error, if any.
func (l *ReceiptLogger) Status() ReceiptLogStatus {
	status := ReceiptLogStatus{Dropped: l.dropped.Load()}
	l.errMu.RLock()
	if l.writeErr != nil {
		status.Error = l.writeErr.Error()
	}
	l.errMu.RUnlock()
	return status
}

// Close drains queued records and flushes/closes the file.
func (l *ReceiptLogger) Close() error {
	l.mu.Lock()
	if !l.closed {
		l.closed = true
		close(l.stop)
	}
	l.mu.Unlock()
	<-l.done
	l.errMu.RLock()
	defer l.errMu.RUnlock()
	return l.writeErr
}

func (l *ReceiptLogger) writeLoop() {
	defer close(l.done)
	writer := bufio.NewWriterSize(l.file, 64*1024)
	encoder := json.NewEncoder(writer)
	encoder.SetEscapeHTML(false)
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()
	for {
		select {
		case record := <-l.queue:
			l.writeRecord(encoder, record)
		case <-ticker.C:
			l.flush(writer)
		case <-l.stop:
			for {
				select {
				case record := <-l.queue:
					l.writeRecord(encoder, record)
				default:
					l.flush(writer)
					l.setError(l.file.Close())
					return
				}
			}
		}
	}
}

func (l *ReceiptLogger) writeRecord(encoder *json.Encoder, record ReceiptLogRecord) {
	if l.failed.Load() {
		l.dropped.Add(1)
		return
	}
	if err := encoder.Encode(record); err != nil {
		l.dropped.Add(1)
		l.setError(err)
	}
}

func (l *ReceiptLogger) flush(writer *bufio.Writer) {
	if l.failed.Load() {
		return
	}
	l.setError(writer.Flush())
}

func (l *ReceiptLogger) setError(err error) {
	if err == nil {
		return
	}
	l.failed.Store(true)
	l.errMu.Lock()
	if l.writeErr == nil {
		l.writeErr = err
	}
	l.errMu.Unlock()
}
