package loadgen

import (
	"bytes"
	"compress/gzip"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func sampleRecords() []Record {
	return []Record{
		{RID: "6f1c-ä", LID: "69000-0", Class: "read", Size: 1.234567, Gateway: "gw-a", TSendUs: 10, TDoneUs: 1510,
			Status: 200, Pod: "svc-0", Err: "", FeedbackHeader: true},
		{RID: "", LID: "69000-1", Class: "export", Size: 20, Gateway: "gw-b", TSendUs: 20, TDoneUs: 5_000_020,
			Status: 0, Pod: "", Err: ErrTimeout},
		{RID: "", LID: "69000-2", Class: "list", Size: 0.05, Gateway: "gw-a", TSendUs: 30, TDoneUs: 30, Status: 0,
			Pod: "", Err: ErrClientOverload},
	}
}

func TestJSONLRoundTrip(t *testing.T) {
	var buf bytes.Buffer
	in := sampleRecords()
	if err := WriteJSONL(&buf, in); err != nil {
		t.Fatal(err)
	}
	out, err := ReadJSONL(bytes.NewReader(buf.Bytes()))
	if err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(in, out) {
		t.Fatalf("round trip:\n%+v\n%+v", in, out)
	}
	// Key order on the wire is the §E9 order.
	zr, err := gzip.NewReader(bytes.NewReader(buf.Bytes()))
	if err != nil {
		t.Fatal(err)
	}
	var plain bytes.Buffer
	if _, err := plain.ReadFrom(zr); err != nil {
		t.Fatal(err)
	}
	first := strings.SplitN(plain.String(), "\n", 2)[0]
	want := `{"rid":"6f1c-ä","lid":"69000-0","class":"read","size":1.234567,"gateway":"gw-a","t_send_us":10,` +
		`"t_done_us":1510,"status":200,"pod":"svc-0","err":"","feedback_header":true}`
	if first != want {
		t.Fatalf("line 1:\n%s\nwant\n%s", first, want)
	}
}

func TestReadJSONLRejects(t *testing.T) {
	good, err := json.Marshal(sampleRecords()[0])
	if err != nil {
		t.Fatal(err)
	}
	for name, line := range map[string]string{
		"extra key":   strings.Replace(string(good), `"err":""`, `"err":"","x":1`, 1),
		"missing key": strings.Replace(string(good), `,"pod":"svc-0"`, ``, 1),
		"wrong type":  strings.Replace(string(good), `"status":200`, `"status":"200"`, 1),
		"not json":    "{",
	} {
		var buf bytes.Buffer
		zw := gzip.NewWriter(&buf)
		_, _ = zw.Write([]byte(line + "\n"))
		_ = zw.Close()
		if _, err := ReadJSONL(&buf); err == nil {
			t.Errorf("%s: accepted %s", name, line)
		}
	}
}

func TestSummarize(t *testing.T) {
	s := baseSpec()
	s.DurationS = 4
	s.WarmupS = 1
	s.Phases = []Phase{{StartS: 0, RatePerS: 10}, {StartS: 2, RatePerS: 20}}
	sched := &Schedule{
		Classes:  classPlans(t),
		Gateways: []string{"gw-a", "gw-b"},
		Hash:     "h",
		Arrivals: []Arrival{
			{OffsetUs: 500_000, Gateway: 0}, {OffsetUs: 1_500_000, Gateway: 1}, {OffsetUs: 2_500_000, Gateway: 0},
			{OffsetUs: 3_500_000, Gateway: 1},
		},
	}
	t0 := MonoUs(1_000_000)
	res := &Result{T0Us: t0, Complete: true, MaxInflightObserved: 2, LagUs: []int64{5, 10, 15, 2000},
		Records: []Record{
			{Gateway: "gw-a", TSendUs: t0 + 500_005, Status: 200},
			{Gateway: "gw-b", TSendUs: t0 + 1_500_010, Status: 503},
			{Gateway: "gw-a", TSendUs: t0 + 2_500_015, Err: ErrClientOverload},
			{Gateway: "gw-b", TSendUs: t0 + 3_502_000, Err: ErrTimeout},
		}}
	sum := Summarize(SummaryInput{Version: "v", Spec: s, SpecBytes: []byte("{}"), ClassesHash: "c",
		ClassesSchemaVersion: 1, Schedule: sched}, res)
	if sum.T0Us != t0 || sum.Sent != 3 || sum.DroppedClientOverload != 1 || sum.Scheduled != 4 || sum.Dispatched != 4 {
		t.Fatalf("summary %+v", sum)
	}
	if !reflect.DeepEqual(sum.CountsByStatus, map[string]int{"200": 1, "503": 1, "0": 1}) ||
		!reflect.DeepEqual(sum.CountsByErr, map[string]int{ErrClientOverload: 1, ErrTimeout: 1}) {
		t.Fatalf("counts %v %v", sum.CountsByStatus, sum.CountsByErr)
	}
	if p := sum.Phases; len(p) != 2 || p[0].Scheduled != 2 || p[0].Sent != 2 || p[0].AchievedRatePerS != 1 ||
		p[1].Scheduled != 2 || p[1].Sent != 1 || p[1].AchievedRatePerS != 0.5 {
		t.Fatalf("phases %+v", sum.Phases)
	}
	if m := sum.MeasuredWindow; m.Sent != 2 || m.Scheduled != 3 || m.TargetRatePerS != (10+40)/3.0 {
		t.Fatalf("measured %+v", m)
	}
	if g := sum.Gateways; g[0].Sent != 1 || g[1].Sent != 2 || g[0].Scheduled != 2 {
		t.Fatalf("gateways %+v", g)
	}
	if sum.SendLagP50Us != 10 || sum.SendLagP99Us != 2000 || sum.SendLagMaxUs != 2000 {
		t.Fatalf("lag %d/%d/%d", sum.SendLagP50Us, sum.SendLagP99Us, sum.SendLagMaxUs)
	}
	b, err := json.Marshal(sum)
	if err != nil || !strings.Contains(string(b), `"t0_us":1000000`) || !strings.Contains(string(b), `"send_lag_p99_us":2000`) {
		t.Fatalf("json %s %v", b, err)
	}
}

func TestOutputFiles(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "run", "loadgen")
	o, err := CreateOutputFiles(dir)
	if err != nil {
		t.Fatal(err)
	}
	if err := o.Commit(sampleRecords(), &Summary{Format: SummaryFormat}); err != nil {
		t.Fatal(err)
	}
	entries, err := os.ReadDir(dir)
	if err != nil {
		t.Fatal(err)
	}
	var names []string
	for _, e := range entries {
		names = append(names, e.Name())
	}
	if strings.Join(names, ",") != SummaryFile+","+RequestsFile {
		t.Fatalf("files %v", names)
	}
	if _, err := CreateOutputFiles(dir); err == nil || !strings.Contains(err.Error(), "refusing to overwrite") {
		t.Fatalf("second run in the same out_dir: %v", err)
	}
	o2, err := CreateOutputFiles(filepath.Join(t.TempDir(), "x"))
	if err != nil {
		t.Fatal(err)
	}
	o2.Abort()
}

// TestRecordFieldsMatchITSchema pins RecordFields to tools/it/loadgen_record_keys.json, the one key list the ITs
// (loadgen_rate records check, receipts_log report) read (brief §E9 with Amendment 2026-12-04-W5; P-M1.7b), so the
// writer and the IT checks cannot drift apart again.
func TestRecordFieldsMatchITSchema(t *testing.T) {
	raw, err := os.ReadFile(filepath.Join("..", "..", "tools", "it", "loadgen_record_keys.json"))
	if err != nil {
		t.Fatal(err)
	}
	var keys []string
	if err := json.Unmarshal(raw, &keys); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(keys, RecordFields) {
		t.Fatalf("tools/it/loadgen_record_keys.json %v != RecordFields %v", keys, RecordFields)
	}
}
