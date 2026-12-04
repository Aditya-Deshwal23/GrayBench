package feedback

import (
	"errors"
	"fmt"
	"net/url"
	"strconv"
	"strings"
)

// HeaderName is the response header carrying receipt v2.
const HeaderName = "x-graybench-feedback"

// Outcome is the disposition recorded by a receipt.
type Outcome string

// Receipt outcomes encoded in the out field.
const (
	OutcomeOK     Outcome = "ok"
	OutcomeError  Outcome = "err"
	OutcomeCancel Outcome = "cancel"
)

// Receipt is the v2 receipt contract. Epoch is a process-start identifier only; it is never
// used as a clock reading.
type Receipt struct {
	Version uint8    `json:"v"`
	RID     string   `json:"rid"`
	Pod     string   `json:"pod"`
	Epoch   int64    `json:"ep"`
	Class   string   `json:"cls"`
	SvcUs   PodDurUs `json:"svc_us"`
	WaitUs  PodDurUs `json:"wait_us"`
	Qlen    int64    `json:"qlen"`
	Inf     int64    `json:"inf"`
	Acnt    uint64   `json:"acnt"`
	Outcome Outcome  `json:"out"`
}

func invalidReceiptHeader() error { return errors.New("feedback: invalid receipt v2 header") }

// EncodeHeader emits receipt v2 in the contract's fixed field order. Opaque identifiers are
// URL-escaped so separators in an identifier cannot alter the field boundaries.
func EncodeHeader(r Receipt) (string, error) {
	if r.Version != 2 || r.Epoch < 0 || r.SvcUs < 0 || r.WaitUs < 0 || r.Qlen < 0 || r.Inf < 0 {
		return "", fmt.Errorf("feedback: invalid receipt values")
	}
	if r.Outcome != OutcomeOK && r.Outcome != OutcomeError && r.Outcome != OutcomeCancel {
		return "", fmt.Errorf("feedback: invalid outcome %q", r.Outcome)
	}
	wire := strings.Join([]string{
		"v=2",
		"rid=" + url.QueryEscape(r.RID),
		"pod=" + url.QueryEscape(r.Pod),
		"ep=" + strconv.FormatInt(r.Epoch, 10),
		"cls=" + url.QueryEscape(r.Class),
		"svc_us=" + strconv.FormatInt(int64(r.SvcUs), 10),
		"wait_us=" + strconv.FormatInt(int64(r.WaitUs), 10),
		"qlen=" + strconv.FormatInt(r.Qlen, 10),
		"inf=" + strconv.FormatInt(r.Inf, 10),
		"acnt=" + strconv.FormatUint(r.Acnt, 10),
		"out=" + string(r.Outcome),
	}, ";")
	if len(wire) > 512 {
		return "", fmt.Errorf("feedback: encoded receipt is %d bytes (maximum 512)", len(wire))
	}
	return wire, nil
}

// ParseHeader parses the fixed receipt v2 layout for codec round-trip tests. Full receipt
// validation is implemented with the picker parser in P-M6.1.
func ParseHeader(wire string) (Receipt, error) {
	var r Receipt
	if len(wire) > 512 {
		return r, fmt.Errorf("%w: %d bytes", invalidReceiptHeader(), len(wire))
	}
	const n = 11
	fields := strings.Split(wire, ";")
	names := [...]string{"v", "rid", "pod", "ep", "cls", "svc_us", "wait_us", "qlen", "inf", "acnt", "out"}
	if len(fields) != n {
		return r, invalidReceiptHeader()
	}
	values := make([]string, n)
	for i, field := range fields {
		key, value, ok := strings.Cut(field, "=")
		if !ok || key != names[i] {
			return r, invalidReceiptHeader()
		}
		values[i] = value
	}
	v, err := strconv.ParseUint(values[0], 10, 8)
	if err != nil {
		return r, invalidReceiptHeader()
	}
	r.Version = uint8(v)
	if r.RID, err = url.QueryUnescape(values[1]); err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	if r.Pod, err = url.QueryUnescape(values[2]); err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	if r.Epoch, err = strconv.ParseInt(values[3], 10, 64); err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	if r.Class, err = url.QueryUnescape(values[4]); err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	svcUs, err := strconv.ParseInt(values[5], 10, 64)
	if err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	r.SvcUs = PodDurUs(svcUs)
	waitUs, err := strconv.ParseInt(values[6], 10, 64)
	if err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	r.WaitUs = PodDurUs(waitUs)
	if r.Qlen, err = strconv.ParseInt(values[7], 10, 64); err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	if r.Inf, err = strconv.ParseInt(values[8], 10, 64); err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	if r.Acnt, err = strconv.ParseUint(values[9], 10, 64); err != nil {
		return Receipt{}, invalidReceiptHeader()
	}
	r.Outcome = Outcome(values[10])
	return r, nil
}
