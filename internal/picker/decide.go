package picker

import (
	"math/rand/v2"
	"sync"
)

// Reason is why a request got no destination header. The values are the label values of
// graybench_failopen_total{reason} in the refinement report §8 catalog; ReasonOverride marks a request that got one.
type Reason string

// Fail-open reasons (report §8 catalog) and the override outcome.
const (
	ReasonOverride       Reason = "override"
	ReasonBudget         Reason = "budget"
	ReasonError          Reason = "error"
	ReasonNoCandidates   Reason = "no_candidates"
	ReasonUnknownRoute   Reason = "unknown_route"
	ReasonAllowlistStale Reason = "allowlist_stale"
	ReasonMode           Reason = "mode"
)

// FailOpenReasons lists every fail-open reason in catalog order.
func FailOpenReasons() []Reason {
	return []Reason{ReasonBudget, ReasonError, ReasonNoCandidates, ReasonUnknownRoute, ReasonAllowlistStale, ReasonMode}
}

// Mode is the picker mode. The stub knows two: enforce (return the header) and baseline (never return it; the picker
// may stay in the path). Shadow and canary arrive with M7.2.
type Mode string

// Modes of the stub.
const (
	ModeEnforce  Mode = "enforce"
	ModeBaseline Mode = "baseline"
)

// ParseMode validates a mode name.
func ParseMode(s string) (Mode, bool) {
	switch Mode(s) {
	case ModeEnforce, ModeBaseline:
		return Mode(s), true
	}
	return "", false
}

// Decision is the outcome of one request_headers message.
type Decision struct {
	Class  string // "" if the route is unknown or the headers could not be read
	Chosen string // "ip:port"; empty unless Reason == ReasonOverride
	Reason Reason
}

// Request is what the picker reads from a request_headers message: the pseudo-headers :method and :path only (I2).
type Request struct {
	Method string
	Path   string
}

// Classifier maps method + path to a class (internal/classes.Table.Classify).
type Classifier interface {
	Classify(method, path string) (name string, ok bool)
}

// Snapshot is the allow-list as one decision sees it.
type Snapshot struct {
	Endpoints []string // sorted, unique "ip:port"; never modified after publication
	Stale     bool     // older than the staleness limit, or never synced
}

// Chooser draws uniformly from a slice with an injected seeded source (I10). Safe for concurrent use; the sequence of
// draws is deterministic for a given seed and order of calls.
type Chooser struct {
	mu  sync.Mutex
	rng *rand.Rand
}

// NewChooser returns a Chooser seeded with seed (PCG, the stream constant fixed).
func NewChooser(seed uint64) *Chooser {
	return &Chooser{rng: rand.New(rand.NewPCG(seed, 0x6772617962656e63))} // "graybenc"
}

// Pick returns one element of eps uniformly at random; eps must not be empty.
func (c *Chooser) Pick(eps []string) string {
	c.mu.Lock()
	i := c.rng.IntN(len(eps))
	c.mu.Unlock()
	return eps[i]
}

// Decide is the stub's decision for one request: no I/O, no clock. Check order: mode, readable request, class,
// allow-list freshness, candidates, pick.
func Decide(mode Mode, req Request, cls Classifier, snap Snapshot, ch *Chooser) Decision {
	if mode != ModeEnforce {
		return Decision{Reason: ReasonMode}
	}
	if req.Method == "" || req.Path == "" {
		return Decision{Reason: ReasonError}
	}
	class, ok := cls.Classify(req.Method, req.Path)
	if !ok {
		return Decision{Reason: ReasonUnknownRoute}
	}
	if snap.Stale {
		return Decision{Class: class, Reason: ReasonAllowlistStale}
	}
	if len(snap.Endpoints) == 0 {
		return Decision{Class: class, Reason: ReasonNoCandidates}
	}
	return Decision{Class: class, Chosen: ch.Pick(snap.Endpoints), Reason: ReasonOverride}
}
