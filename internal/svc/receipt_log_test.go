package svc

import (
	"bufio"
	"os"
	"path/filepath"
	"sync"
	"testing"
)

func TestReceiptLoggerQueueDropIsNonBlockingAndCounted(t *testing.T) {
	logger := &ReceiptLogger{queue: make(chan ReceiptLogRecord, 1)}
	logger.Record(ReceiptLogRecord{})
	logger.Record(ReceiptLogRecord{})
	if got := logger.Status().Dropped; got != 1 {
		t.Fatalf("dropped = %d, want 1", got)
	}
}

func TestReceiptLoggerWritesReadableJSONLOnClose(t *testing.T) {
	logger, err := NewReceiptLogger(t.TempDir(), "run-1", "pod-1")
	if err != nil {
		t.Fatal(err)
	}
	logger.Record(ReceiptLogRecord{LID: "91120-1"})
	if err := logger.Close(); err != nil {
		t.Fatal(err)
	}
	f, err := os.Open(logger.file.Name())
	if err != nil {
		t.Fatal(err)
	}
	defer func() {
		if err := f.Close(); err != nil {
			t.Errorf("close receipt file: %v", err)
		}
	}()
	line, err := bufio.NewReader(f).ReadString('\n')
	if err != nil {
		t.Fatal(err)
	}
	if line != "{\"v\":0,\"rid\":\"\",\"pod\":\"\",\"ep\":0,\"cls\":\"\",\"svc_us\":0,\"wait_us\":0,\"qlen\":0,\"inf\":0,\"acnt\":0,\"out\":\"\",\"lid\":\"91120-1\",\"t_pod_us\":0}\n" {
		t.Fatalf("receipt JSONL = %q", line)
	}
}

func TestReceiptLoggerRejectsUnsafePathParts(t *testing.T) {
	for _, runID := range []string{"", "none", "../run", "a/b", "/absolute"} {
		if _, err := NewReceiptLogger(t.TempDir(), runID, "pod"); err == nil {
			t.Errorf("run ID %q accepted", runID)
		}
	}
}

func TestReceiptLoggerRunSwitchNoLostConcurrentRecords(t *testing.T) {
	dir := t.TempDir()
	logger, err := NewReceiptLogger(dir, "run-a", "pod-1")
	if err != nil {
		t.Fatal(err)
	}
	var wg sync.WaitGroup
	for i := 0; i < 100; i++ {
		wg.Add(1)
		go func(_ int) {
			defer wg.Done()
			logger.Record(ReceiptLogRecord{LID: "old"})
		}(i)
	}
	if err := logger.SwitchRun("run-b", "pod-1", dir); err != nil {
		t.Fatal(err)
	}
	for i := 0; i < 100; i++ {
		wg.Add(1)
		go func(_ int) {
			defer wg.Done()
			logger.Record(ReceiptLogRecord{LID: "new"})
		}(i)
	}
	wg.Wait()
	if err := logger.Close(); err != nil {
		t.Fatal(err)
	}
	for _, run := range []string{"run-a", "run-b"} {
		_, err := os.Stat(filepath.Join(dir, run, "receipts-pod-1.jsonl"))
		if err != nil {
			t.Fatal(err)
		}
	}
	if logger.Status().Dropped != 0 {
		t.Fatalf("dropped=%d", logger.Status().Dropped)
	}
}
