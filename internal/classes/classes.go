package classes

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"os"
	"strings"
)

// SchemaVersion is the classes.yaml schema version this package reads (deploy/classes.schema.json). Any other
// version is rejected, so svc, picker, loadgen and runner refuse to start on a mismatch (code-standards §5).
const SchemaVersion = 1

// Resource kinds a class can stress inside svc (architecture §4).
const (
	ResourceCache      = "cache"
	ResourceDBPool     = "db_pool"
	ResourceCPU        = "cpu"
	ResourceDependency = "dependency"
)

// Size is the request-size distribution of a class: lognormal(Mu, Sigma) clipped to [Min, Max].
type Size struct {
	Dist  string
	Mu    float64
	Sigma float64
	Min   float64
	Max   float64
}

// Params holds the resource-specific parameters; fields that do not apply to the class's resource are zero.
type Params struct {
	Keys        int64   // cache: number of read keys
	ZipfS       float64 // cache: Zipf exponent of the key draw
	LRUCapacity int64   // cache: LRU capacity in entries
	PoolSize    int64   // db_pool: per-pod connection pool size
}

// Probe is the request template for a counterfactual probe of the class.
type Probe struct {
	Method string
	Path   string
	Query  string
}

// Class is one row of the class table.
type Class struct {
	Name           string
	Method         string
	Path           string
	SLOMs          int64
	RouteTimeoutMs int64
	Idempotent     bool
	Resource       string
	Mix            float64
	Size           Size
	SizeExponent   float64
	Params         Params
	Probe          Probe
}

type route struct{ method, path string }

// Table is a validated, immutable class table.
type Table struct {
	classes   []Class
	byRoute   map[route]string
	canonical []byte
	hash      string
}

// Load reads and validates a classes.yaml file. It is the only function of this package that does I/O.
func Load(path string) (*Table, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("classes: %w", err)
	}
	t, err := Parse(data)
	if err != nil {
		return nil, fmt.Errorf("%s: %w", path, err)
	}
	return t, nil
}

// Parse validates classes.yaml content against the schema rules and the extra rules (unique names and routes, mix
// sums to 1 ± 1e-9, route timeout = 3 × SLO, size min < max, probe method and path equal the class's).
func Parse(data []byte) (*Table, error) {
	tree, err := parseTree(data)
	if err != nil {
		return nil, err
	}
	classes, err := validate(tree)
	if err != nil {
		return nil, err
	}
	canonical, err := canonicalJSON(tree)
	if err != nil {
		return nil, err
	}
	sum := sha256.Sum256(canonical)
	t := &Table{
		classes:   classes,
		byRoute:   make(map[route]string, len(classes)),
		canonical: canonical,
		hash:      hex.EncodeToString(sum[:]),
	}
	for _, c := range classes {
		t.byRoute[route{c.Method, c.Path}] = c.Name
	}
	return t, nil
}

// Classify returns the class of a request from its method and path only (exact, case-sensitive match). Anything
// after the first '?' is a query string and is ignored. Headers are never consulted (invariants I1, I2).
func (t *Table) Classify(method, path string) (name string, ok bool) {
	if i := strings.IndexByte(path, '?'); i >= 0 {
		path = path[:i]
	}
	name, ok = t.byRoute[route{method, path}]
	return name, ok
}

// Hash is the table hash: lowercase hex SHA-256 of the RFC 8785 canonical JSON of the parsed table.
func (t *Table) Hash() string { return t.hash }

// Canonical returns a copy of the RFC 8785 canonical JSON the hash is computed from.
func (t *Table) Canonical() []byte { return append([]byte(nil), t.canonical...) }

// Classes returns a copy of the classes in file order.
func (t *Table) Classes() []Class { return append([]Class(nil), t.classes...) }
