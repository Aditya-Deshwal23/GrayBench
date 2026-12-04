package loadgen

import (
	"bufio"
	"bytes"
	"compress/gzip"
	"encoding/json"
	"errors"
	"fmt"
	"io"
)

// Record is one line of requests.jsonl.gz (brief §E9): one per arrival. t_send_us and t_done_us are MonoUs;
// latency = t_done_us − t_send_us. status is 0 when no response was read; rid is the x-request-id response header (empty
// if absent); pod is the x-graybench-pod response header (testbed only); feedback_header records whether a client
// response carried x-graybench-feedback; err is "" on a complete response, else timeout | reset | refused | other |
// client_overload.
type Record struct {
	RID            string  `json:"rid"`
	LID            string  `json:"lid"`
	Class          string  `json:"class"`
	Size           float64 `json:"size"`
	Gateway        string  `json:"gateway"`
	TSendUs        MonoUs  `json:"t_send_us"`
	TDoneUs        MonoUs  `json:"t_done_us"`
	Status         int     `json:"status"`
	Pod            string  `json:"pod"`
	Err            string  `json:"err"`
	FeedbackHeader bool    `json:"feedback_header"`
}

// RecordFields are the JSONL keys, in the order Record writes them.
var RecordFields = []string{
	"rid", "lid", "class", "size", "gateway", "t_send_us", "t_done_us", "status", "pod", "err", "feedback_header",
}

// WriteJSONL writes records as gzip-compressed JSON Lines.
func WriteJSONL(w io.Writer, records []Record) error {
	zw := gzip.NewWriter(w)
	bw := bufio.NewWriterSize(zw, 1<<16)
	enc := json.NewEncoder(bw)
	enc.SetEscapeHTML(false)
	for i := range records {
		if err := enc.Encode(&records[i]); err != nil {
			return fmt.Errorf("jsonl: record %d: %w", i, err)
		}
	}
	if err := bw.Flush(); err != nil {
		return fmt.Errorf("jsonl: %w", err)
	}
	if err := zw.Close(); err != nil {
		return fmt.Errorf("jsonl: %w", err)
	}
	return nil
}

// ReadJSONL reads gzip-compressed JSON Lines written by WriteJSONL. Unknown or missing keys are errors.
func ReadJSONL(r io.Reader) ([]Record, error) {
	zr, err := gzip.NewReader(r)
	if err != nil {
		return nil, fmt.Errorf("jsonl: %w", err)
	}
	defer func() { _ = zr.Close() }()
	sc := bufio.NewScanner(zr)
	sc.Buffer(make([]byte, 0, 1<<16), 1<<20)
	var out []Record
	for line := 1; sc.Scan(); line++ {
		var keys map[string]json.RawMessage
		if err := json.Unmarshal(sc.Bytes(), &keys); err != nil {
			return nil, fmt.Errorf("jsonl: line %d: %w", line, err)
		}
		if len(keys) != len(RecordFields) {
			return nil, fmt.Errorf("jsonl: line %d: %d keys, want %d", line, len(keys), len(RecordFields))
		}
		for _, k := range RecordFields {
			if _, ok := keys[k]; !ok {
				return nil, fmt.Errorf("jsonl: line %d: missing key %q", line, k)
			}
		}
		dec := json.NewDecoder(bytes.NewReader(sc.Bytes()))
		dec.DisallowUnknownFields()
		var rec Record
		if err := dec.Decode(&rec); err != nil {
			return nil, fmt.Errorf("jsonl: line %d: %w", line, err)
		}
		out = append(out, rec)
	}
	if err := sc.Err(); err != nil {
		return nil, fmt.Errorf("jsonl: %w", err)
	}
	if err := zr.Close(); err != nil && !errors.Is(err, io.EOF) {
		return nil, fmt.Errorf("jsonl: %w", err)
	}
	return out, nil
}
