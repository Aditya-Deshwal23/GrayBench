package feedback

import (
	"reflect"
	"strings"
	"testing"
)

func sampleReceipt() Receipt {
	return Receipt{
		Version: 2, RID: "request-1", Pod: "pod-uid-1", Epoch: 1_733_323_200, Class: "read",
		SvcUs: 2500, WaitUs: 120, Qlen: 3, Inf: 4, Acnt: 9, Outcome: OutcomeOK,
	}
}

func TestReceiptFieldNamesAndTypes(t *testing.T) {
	want := []string{"v", "rid", "pod", "ep", "cls", "svc_us", "wait_us", "qlen", "inf", "acnt", "out"}
	typ := reflect.TypeOf(Receipt{})
	if typ.NumField() != len(want) {
		t.Fatalf("Receipt has %d fields, want %d", typ.NumField(), len(want))
	}
	for i, name := range want {
		if got := typ.Field(i).Tag.Get("json"); got != name {
			t.Errorf("field %d tag = %q, want %q", i, got, name)
		}
	}
	if reflect.TypeOf(Receipt{}.Acnt).Kind() != reflect.Uint64 {
		t.Fatal("acnt must be uint64")
	}
}

func TestReceiptHeaderOrderAndRoundTrip(t *testing.T) {
	r := sampleReceipt()
	wire, err := EncodeHeader(r)
	if err != nil {
		t.Fatal(err)
	}
	want := "v=2;rid=request-1;pod=pod-uid-1;ep=1733323200;cls=read;svc_us=2500;wait_us=120;qlen=3;inf=4;acnt=9;out=ok"
	if wire != want {
		t.Fatalf("header = %q, want %q", wire, want)
	}
	got, err := ParseHeader(wire)
	if err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(got, r) {
		t.Fatalf("round trip:\n%+v\n%+v", got, r)
	}
}

func TestReceiptHeaderEscapesIdentifiersAndBoundsSize(t *testing.T) {
	r := sampleReceipt()
	r.RID = strings.Repeat("r", 256) + ";out=err"
	wire, err := EncodeHeader(r)
	if err != nil {
		t.Fatal(err)
	}
	if len(wire) > 512 {
		t.Fatalf("encoded header is %d bytes", len(wire))
	}
	got, err := ParseHeader(wire)
	if err != nil || got.RID != r.RID || got.Outcome != r.Outcome {
		t.Fatalf("round trip rid/out = %q/%q, err %v", got.RID, got.Outcome, err)
	}
	r.RID = strings.Repeat("x", 600)
	if _, err := EncodeHeader(r); err == nil {
		t.Fatal("oversized header accepted")
	}
}

func TestReceiptRejectsInvalidHeaderValues(t *testing.T) {
	r := sampleReceipt()
	r.Outcome = "other"
	if _, err := EncodeHeader(r); err == nil {
		t.Fatal("unknown outcome accepted")
	}
	r = sampleReceipt()
	r.SvcUs = -1
	if _, err := EncodeHeader(r); err == nil {
		t.Fatal("negative service duration accepted")
	}
	for _, wire := range []string{"v=2;rid=x", "v=3;rid=x", "v=2;rid=%zz;pod=p;ep=1;cls=read;svc_us=1;wait_us=1;qlen=0;inf=0;acnt=1;out=ok"} {
		if _, err := ParseHeader(wire); err == nil {
			t.Errorf("invalid header accepted: %q", wire)
		}
	}
}

func TestHeaderName(t *testing.T) {
	if HeaderName != "x-graybench-feedback" {
		t.Fatalf("HeaderName = %q", HeaderName)
	}
}
