package classes

import (
	"fmt"
	"math"
	"regexp"
	"sort"
	"strings"
)

// The rules below mirror deploy/classes.schema.json (draft 2020-12) one for one; the Python loader validates with
// that schema via jsonschema and both are checked on the same fixtures. Error messages name the field.

// Patterns shared with the schema and the Python loader.
var (
	reName  = regexp.MustCompile(`^[a-z][a-z0-9_]*$`)
	rePath  = regexp.MustCompile(`^/[A-Za-z0-9._~!$&'()*+,;=:@%/-]*$`)
	reQuery = regexp.MustCompile(`^[A-Za-z0-9._~!$&'()*+,;=:@%/?-]*$`)
)

// Methods accepted in the table (RFC 9110 names; uppercase).
var methods = map[string]bool{
	"GET": true, "HEAD": true, "POST": true, "PUT": true, "DELETE": true, "PATCH": true, "OPTIONS": true,
}

var resources = map[string]bool{
	ResourceCache: true, ResourceDBPool: true, ResourceCPU: true, ResourceDependency: true,
}

var classKeys = []string{
	"name", "method", "path", "slo_ms", "route_timeout_ms", "idempotent", "resource", "mix", "size",
	"size_exponent", "params", "probe",
}

// paramKeys lists the required (and only allowed) params per resource.
var paramKeys = map[string][]string{
	ResourceCache:      {"keys", "zipf_s", "lru_capacity"},
	ResourceDBPool:     {"pool_size"},
	ResourceCPU:        {},
	ResourceDependency: {},
}

// mixTolerance is the allowed |Σ mix − 1|.
const mixTolerance = 1e-9

func validate(tree any) ([]Class, error) {
	root, err := object(tree, "(root)", []string{"schema_version", "classes"})
	if err != nil {
		return nil, err
	}
	ver, err := integer(root["schema_version"], "schema_version")
	if err != nil {
		return nil, err
	}
	if ver != SchemaVersion {
		return nil, fmt.Errorf("schema_version: got %d, this loader reads %d", ver, SchemaVersion)
	}
	list, ok := root["classes"].([]any)
	if !ok {
		return nil, fmt.Errorf("classes: must be an array")
	}
	if len(list) == 0 {
		return nil, fmt.Errorf("classes: must contain at least one class")
	}
	out := make([]Class, 0, len(list))
	for i, item := range list {
		c, err := classAt(item, fmt.Sprintf("classes[%d]", i))
		if err != nil {
			return nil, err
		}
		out = append(out, c)
	}
	return out, extraRules(out)
}

func classAt(v any, at string) (Class, error) {
	var c Class
	m, err := object(v, at, classKeys)
	if err != nil {
		return c, err
	}
	f := func(k string) string { return at + "." + k }
	if c.Name, err = patterned(m["name"], f("name"), reName); err != nil {
		return c, err
	}
	if c.Method, err = method(m["method"], f("method")); err != nil {
		return c, err
	}
	if c.Path, err = patterned(m["path"], f("path"), rePath); err != nil {
		return c, err
	}
	if c.SLOMs, err = positiveInt(m["slo_ms"], f("slo_ms")); err != nil {
		return c, err
	}
	if c.RouteTimeoutMs, err = positiveInt(m["route_timeout_ms"], f("route_timeout_ms")); err != nil {
		return c, err
	}
	idem, ok := m["idempotent"].(bool)
	if !ok {
		return c, fmt.Errorf("%s: must be a boolean", f("idempotent"))
	}
	c.Idempotent = idem
	res, ok := m["resource"].(string)
	if !ok || !resources[res] {
		return c, fmt.Errorf("%s: must be one of cache, db_pool, cpu, dependency", f("resource"))
	}
	c.Resource = res
	if c.Mix, err = number(m["mix"], f("mix")); err != nil {
		return c, err
	}
	if c.Mix <= 0 || c.Mix > 1 {
		return c, fmt.Errorf("%s: must be > 0 and ≤ 1", f("mix"))
	}
	if c.Size, err = sizeAt(m["size"], f("size")); err != nil {
		return c, err
	}
	if c.SizeExponent, err = number(m["size_exponent"], f("size_exponent")); err != nil {
		return c, err
	}
	if c.SizeExponent < 0 {
		return c, fmt.Errorf("%s: must be ≥ 0", f("size_exponent"))
	}
	if c.Params, err = paramsAt(m["params"], f("params"), res); err != nil {
		return c, err
	}
	if c.Probe, err = probeAt(m["probe"], f("probe")); err != nil {
		return c, err
	}
	return c, nil
}

func sizeAt(v any, at string) (Size, error) {
	var s Size
	m, err := object(v, at, []string{"dist", "mu", "sigma", "min", "max"})
	if err != nil {
		return s, err
	}
	if d, ok := m["dist"].(string); !ok || d != "lognormal" {
		return s, fmt.Errorf("%s.dist: must be \"lognormal\"", at)
	}
	s.Dist = "lognormal"
	if s.Mu, err = number(m["mu"], at+".mu"); err != nil {
		return s, err
	}
	for _, p := range []struct {
		key string
		dst *float64
	}{{"sigma", &s.Sigma}, {"min", &s.Min}, {"max", &s.Max}} {
		if *p.dst, err = number(m[p.key], at+"."+p.key); err != nil {
			return s, err
		}
		if *p.dst <= 0 {
			return s, fmt.Errorf("%s.%s: must be > 0", at, p.key)
		}
	}
	return s, nil
}

func paramsAt(v any, at, resource string) (Params, error) {
	var p Params
	m, err := object(v, at, paramKeys[resource])
	if err != nil {
		return p, err
	}
	switch resource {
	case ResourceCache:
		if p.Keys, err = positiveInt(m["keys"], at+".keys"); err != nil {
			return p, err
		}
		if p.ZipfS, err = number(m["zipf_s"], at+".zipf_s"); err != nil {
			return p, err
		}
		if p.ZipfS <= 0 {
			return p, fmt.Errorf("%s.zipf_s: must be > 0", at)
		}
		if p.LRUCapacity, err = positiveInt(m["lru_capacity"], at+".lru_capacity"); err != nil {
			return p, err
		}
	case ResourceDBPool:
		if p.PoolSize, err = positiveInt(m["pool_size"], at+".pool_size"); err != nil {
			return p, err
		}
	}
	return p, nil
}

func probeAt(v any, at string) (Probe, error) {
	var p Probe
	m, err := object(v, at, []string{"method", "path", "query"})
	if err != nil {
		return p, err
	}
	if p.Method, err = method(m["method"], at+".method"); err != nil {
		return p, err
	}
	if p.Path, err = patterned(m["path"], at+".path", rePath); err != nil {
		return p, err
	}
	if p.Query, err = patterned(m["query"], at+".query", reQuery); err != nil {
		return p, err
	}
	return p, nil
}

// extraRules are the rules JSON Schema cannot express.
func extraRules(cs []Class) error {
	names := map[string]int{}
	routes := map[route]int{}
	sum := 0.0
	for i, c := range cs {
		at := fmt.Sprintf("classes[%d]", i)
		if j, dup := names[c.Name]; dup {
			return fmt.Errorf("%s.name: duplicate class name %q (also classes[%d])", at, c.Name, j)
		}
		names[c.Name] = i
		r := route{c.Method, c.Path}
		if j, dup := routes[r]; dup {
			return fmt.Errorf("%s.path: duplicate route %s %s (also classes[%d])", at, c.Method, c.Path, j)
		}
		routes[r] = i
		if c.RouteTimeoutMs != 3*c.SLOMs {
			return fmt.Errorf("%s.route_timeout_ms: must equal 3 × slo_ms = %d, got %d", at, 3*c.SLOMs, c.RouteTimeoutMs)
		}
		if c.Size.Min >= c.Size.Max {
			return fmt.Errorf("%s.size: min must be < max", at)
		}
		if c.Probe.Method != c.Method || c.Probe.Path != c.Path {
			return fmt.Errorf("%s.probe: method and path must equal the class's (%s %s)", at, c.Method, c.Path)
		}
		sum += c.Mix
	}
	if math.Abs(sum-1) > mixTolerance {
		return fmt.Errorf("classes[*].mix: must sum to 1 ± 1e-9, got %.17g", sum)
	}
	return nil
}

// object checks that v is a mapping with exactly the keys in want (all required, no others).
func object(v any, at string, want []string) (map[string]any, error) {
	m, ok := v.(map[string]any)
	if !ok {
		return nil, fmt.Errorf("%s: must be a mapping", at)
	}
	allowed := make(map[string]bool, len(want))
	for _, k := range want {
		allowed[k] = true
		if _, ok := m[k]; !ok {
			return nil, fmt.Errorf("%s: missing required field %q", at, k)
		}
	}
	var unknown []string
	for k := range m {
		if !allowed[k] {
			unknown = append(unknown, k)
		}
	}
	if len(unknown) > 0 {
		sort.Strings(unknown)
		return nil, fmt.Errorf("%s: unknown field %q", at, unknown[0])
	}
	return m, nil
}

func number(v any, at string) (float64, error) {
	switch x := v.(type) {
	case int64:
		return float64(x), nil
	case float64:
		return x, nil
	}
	return 0, fmt.Errorf("%s: must be a number", at)
}

// integer accepts an integer or a float with no fractional part (JSON Schema 2020-12 "integer").
func integer(v any, at string) (int64, error) {
	switch x := v.(type) {
	case int64:
		return x, nil
	case float64:
		if x == math.Trunc(x) && math.Abs(x) <= maxExactInt {
			return int64(x), nil
		}
	}
	return 0, fmt.Errorf("%s: must be an integer", at)
}

func positiveInt(v any, at string) (int64, error) {
	i, err := integer(v, at)
	if err != nil {
		return 0, err
	}
	if i < 1 {
		return 0, fmt.Errorf("%s: must be ≥ 1", at)
	}
	return i, nil
}

func patterned(v any, at string, re *regexp.Regexp) (string, error) {
	s, ok := v.(string)
	if !ok {
		return "", fmt.Errorf("%s: must be a string", at)
	}
	if !re.MatchString(s) {
		return "", fmt.Errorf("%s: %q does not match %s", at, s, re.String())
	}
	return s, nil
}

func method(v any, at string) (string, error) {
	s, ok := v.(string)
	if !ok || !methods[s] {
		return "", fmt.Errorf("%s: must be one of %s", at, strings.Join(sortedKeys(methods), ", "))
	}
	return s, nil
}

func sortedKeys(m map[string]bool) []string {
	out := make([]string, 0, len(m))
	for k := range m {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}
