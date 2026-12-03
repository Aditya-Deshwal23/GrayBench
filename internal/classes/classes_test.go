package classes

import (
	"bufio"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"sort"
	"strings"
	"testing"
)

const (
	deployTable = "../../deploy/classes.yaml"
	schemaFile  = "../../deploy/classes.schema.json"
)

func mustRead(t *testing.T, path string) []byte {
	t.Helper()
	b, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func golden(t *testing.T) string {
	t.Helper()
	return strings.TrimSpace(string(mustRead(t, "testdata/hash_golden.txt")))
}

func TestValidFixtureAndDeployTableShareTheGoldenHash(t *testing.T) {
	v, err := Load("testdata/valid.yaml")
	if err != nil {
		t.Fatal(err)
	}
	d, err := Load(deployTable)
	if err != nil {
		t.Fatal(err)
	}
	if v.Hash() != golden(t) || d.Hash() != golden(t) {
		t.Fatalf("hash: valid.yaml %s, deploy/classes.yaml %s, golden %s", v.Hash(), d.Hash(), golden(t))
	}
	if !reflect.DeepEqual(v.Classes(), d.Classes()) {
		t.Fatal("valid.yaml and deploy/classes.yaml parse to different tables")
	}
	again, err := Parse(mustRead(t, deployTable))
	if err != nil || again.Hash() != d.Hash() || string(again.Canonical()) != string(d.Canonical()) {
		t.Fatalf("hash not stable across parses: %v", err)
	}
	if strings.ContainsAny(string(d.Canonical()), " \n\t") {
		t.Fatal("canonical JSON contains whitespace")
	}
}

// TestDeployValues pins the recorded values: architecture §4 (routes, SLOs, resources, pool of 8) and D-027 (mix,
// sizes, size exponents, keys, Zipf, LRU); probe templates per D-034.
func TestDeployValues(t *testing.T) {
	tab, err := Load(deployTable)
	if err != nil {
		t.Fatal(err)
	}
	size := Size{Dist: "lognormal", Mu: 0, Sigma: 0.5, Min: 0.05, Max: 20}
	want := []Class{
		{"read", "GET", "/api/read", 100, 300, true, ResourceCache, 0.38, size, 0.0,
			Params{Keys: 10000, ZipfS: 1.0, LRUCapacity: 2000}, Probe{"GET", "/api/read", "size=1&key=0"}},
		{"list", "GET", "/api/list", 250, 750, true, ResourceDBPool, 0.38, size, 0.5,
			Params{PoolSize: 8}, Probe{"GET", "/api/list", "size=1"}},
		{"search", "GET", "/api/search", 400, 1200, true, ResourceCPU, 0.22, size, 0.3,
			Params{}, Probe{"GET", "/api/search", "size=1"}},
		{"export", "GET", "/api/export", 1500, 4500, true, ResourceDependency, 0.02, size, 0.7,
			Params{}, Probe{"GET", "/api/export", "size=1"}},
	}
	if got := tab.Classes(); !reflect.DeepEqual(got, want) {
		t.Fatalf("deploy table\n got %+v\nwant %+v", got, want)
	}
}

func TestInvalidFixtures(t *testing.T) {
	cases := map[string]string{
		"invalid_duplicate_path.yaml":   "classes[1].path: duplicate route GET /api/read",
		"invalid_missing_slo.yaml":      `classes[2]: missing required field "slo_ms"`,
		"invalid_unknown_key.yaml":      `classes[3]: unknown field "colour"`,
		"invalid_bad_version.yaml":      "schema_version: got 2",
		"invalid_timeout_mismatch.yaml": "classes[1].route_timeout_ms: must equal 3 × slo_ms = 750, got 700",
		"invalid_mix_sum.yaml":          "classes[*].mix: must sum to 1",
		"invalid_probe_mismatch.yaml":   "classes[1].probe: method and path must equal",
		"invalid_duplicate_key.yaml":    "classes[0].slo_ms: duplicate key",
		"invalid_params_resource.yaml":  `classes[2].params: unknown field "pool_size"`,
		"invalid_method_case.yaml":      "classes[0].method: must be one of",
		"invalid_anchor.yaml":           "classes[1].size: yaml anchors are not allowed",
	}
	files, _ := filepath.Glob("testdata/invalid_*.yaml")
	if len(files) != len(cases) {
		t.Fatalf("%d invalid fixtures, %d expectations", len(files), len(cases))
	}
	for _, f := range files {
		want, ok := cases[filepath.Base(f)]
		if !ok {
			t.Fatalf("no expectation for %s", f)
		}
		_, err := Load(f)
		if err == nil || !strings.Contains(err.Error(), want) {
			t.Errorf("%s: got error %v, want it to contain %q", f, err, want)
		}
	}
}

// TestRules mutates valid.yaml once per rule; every mutation must be rejected with a message naming the field.
func TestRules(t *testing.T) {
	base := string(mustRead(t, "testdata/valid.yaml"))
	for _, tc := range ruleCases {
		t.Run(tc.name, func(t *testing.T) {
			if strings.Count(base, tc.old) != 1 {
				t.Fatalf("mutation anchor %q found %d times", tc.old, strings.Count(base, tc.old))
			}
			_, err := Parse([]byte(strings.Replace(base, tc.old, tc.new, 1)))
			if err == nil || !strings.Contains(err.Error(), tc.field) {
				t.Fatalf("got %v, want an error naming %q", err, tc.field)
			}
		})
	}
}

type ruleCase struct{ name, old, new, field string }

// ruleCases is mirrored in runner/tests/test_classes.py (same mutations, same field names).
var ruleCases = []ruleCase{
	{"name_pattern", "- name: read\n", "- name: Read\n", "classes[0].name"},
	{"duplicate_name", "- name: list\n", "- name: read\n", "classes[1].name"},
	{"method_enum", "    method: GET\n    route_timeout_ms: 1200", "    method: FETCH\n    route_timeout_ms: 1200", "classes[2].method"},
	{"path_pattern", "    path: /api/export\n    method", "    path: api/export\n    method", "classes[3].path"},
	{"path_query_in_route", "    path: /api/export\n    method", "    path: /api/export?x=1\n    method", "classes[3].path"},
	{"slo_positive", "    slo_ms: 250\n", "    slo_ms: 0\n", "classes[1].slo_ms"},
	{"slo_integer", "    slo_ms: 250\n", "    slo_ms: 250.5\n", "classes[1].slo_ms"},
	{"slo_type", "    slo_ms: 250\n", "    slo_ms: \"250\"\n", "classes[1].slo_ms"},
	{"timeout_rule", "    route_timeout_ms: 4500\n", "    route_timeout_ms: 4501\n", "classes[3].route_timeout_ms"},
	{"idempotent_bool", "    idempotent: true\n    mix: 0.22", "    idempotent: yes\n    mix: 0.22", "classes[2].idempotent"},
	{"resource_enum", "    resource: cpu\n", "    resource: gpu\n", "classes[2].resource"},
	{"mix_positive", "    mix: 0.02\n", "    mix: 0\n", "classes[3].mix"},
	{"mix_max", "    mix: 0.22\n", "    mix: 1.5\n", "classes[2].mix"},
	{"mix_sum", "    mix: 0.22\n", "    mix: 0.2200001\n", "mix"},
	{"size_dist", "dist: lognormal}\n    params:\n      pool_size", "dist: normal}\n    params:\n      pool_size", "classes[1].size.dist"},
	{"size_sigma", "      sigma: 0.50\n", "      sigma: 0\n", "classes[0].size.sigma"},
	{"size_min_max", "      max: 20\n", "      max: 0.01\n", "classes[0].size"},
	{"size_unknown", "      dist: lognormal\n", "      dist: lognormal\n      shape: 2\n", "classes[0].size"},
	{"size_exponent_min", "    size_exponent: 0.7\n", "    size_exponent: -0.1\n", "classes[3].size_exponent"},
	{"params_cache_missing", "      keys: 10000\n", "", "classes[0].params"},
	{"params_cache_zipf", "      zipf_s: 1\n", "      zipf_s: 0\n", "classes[0].params.zipf_s"},
	{"params_pool_size", "      pool_size: 8\n", "      pool_size: 0\n", "classes[1].params.pool_size"},
	{"params_dependency_extra", "    size_exponent: 0.7\n    size: {max: 20.0, min: 0.05, sigma: 0.5, mu: 0.0, dist: lognormal}\n    params: {}\n",
		"    size_exponent: 0.7\n    size: {max: 20.0, min: 0.05, sigma: 0.5, mu: 0.0, dist: lognormal}\n    params: {delay_ms: 5}\n", "classes[3].params"},
	{"probe_missing_query", `{query: "size=1", path: /api/export, method: GET}`, `{path: /api/export, method: GET}`, "classes[3].probe"},
	{"probe_method", `{query: "size=1", path: /api/export, method: GET}`, `{query: "size=1", path: /api/export, method: HEAD}`, "classes[3].probe"},
	{"probe_query_pattern", `{query: "size=1", path: /api/export, method: GET}`, `{query: "size=1#x", path: /api/export, method: GET}`, "classes[3].probe.query"},
	{"root_unknown", "schema_version: 1\n", "schema_version: 1\nversion: 1\n", "version"},
	{"version_missing", "schema_version: 1\n", "", "schema_version"},
	{"name_newline", "- name: read\n", "- name: \"read\\n\"\n", "classes[0].name"},
}

func readPairs(t *testing.T) [][3]string {
	t.Helper()
	f, err := os.Open("testdata/classify_pairs.tsv")
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = f.Close() }()
	var out [][3]string
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		line := sc.Text()
		if strings.HasPrefix(line, "#") {
			continue
		}
		parts := strings.Split(line, "\t")
		if len(parts) != 3 {
			t.Fatalf("bad pair line %q", line)
		}
		out = append(out, [3]string{parts[0], parts[1], parts[2]})
	}
	if err := sc.Err(); err != nil {
		t.Fatal(err)
	}
	return out
}

func TestClassifyPairs(t *testing.T) {
	tab, err := Load(deployTable)
	if err != nil {
		t.Fatal(err)
	}
	pairs := readPairs(t)
	if len(pairs) != 50 {
		t.Fatalf("%d pairs, want 50", len(pairs))
	}
	for _, p := range pairs {
		name, ok := tab.Classify(p[0], p[1])
		want := p[2]
		if (want == "-") == ok || (ok && name != want) {
			t.Errorf("Classify(%q, %q) = %q, %v; want %q", p[0], p[1], name, ok, want)
		}
	}
}

func TestClassifyRules(t *testing.T) {
	tab, err := Load(deployTable)
	if err != nil {
		t.Fatal(err)
	}
	for _, c := range tab.Classes() {
		for _, q := range []string{"", "?", "?size=3", "?a=b&c=d", "??", "?x=" + c.Path} {
			if got, ok := tab.Classify(c.Method, c.Path+q); !ok || got != c.Name {
				t.Errorf("query %q: got %q, %v", q, got, ok)
			}
		}
		if _, ok := tab.Classify(strings.ToLower(c.Method), c.Path); ok {
			t.Errorf("lowercase method matched %s", c.Name)
		}
		if _, ok := tab.Classify(c.Method, strings.ToUpper(c.Path)); ok {
			t.Errorf("uppercase path matched %s", c.Name)
		}
	}
}

// TestSchemaMirror checks that the Go rules use the same enums, keys and patterns as deploy/classes.schema.json.
func TestSchemaMirror(t *testing.T) {
	var s struct {
		Required []string `json:"required"`
		Defs     struct {
			Method struct {
				Enum []string `json:"enum"`
			} `json:"method"`
			Path struct {
				Pattern string `json:"pattern"`
			} `json:"path"`
			Class struct {
				Required   []string `json:"required"`
				Properties struct {
					Name struct {
						Pattern string `json:"pattern"`
					} `json:"name"`
					Resource struct {
						Enum []string `json:"enum"`
					} `json:"resource"`
				} `json:"properties"`
			} `json:"class"`
			Size struct {
				Required []string `json:"required"`
			} `json:"size"`
			ParamsCache struct {
				Required []string `json:"required"`
			} `json:"params_cache"`
			ParamsDBPool struct {
				Required []string `json:"required"`
			} `json:"params_db_pool"`
			Probe struct {
				Required   []string `json:"required"`
				Properties struct {
					Query struct {
						Pattern string `json:"pattern"`
					} `json:"query"`
				} `json:"properties"`
			} `json:"probe"`
		} `json:"$defs"`
	}
	if err := json.Unmarshal(mustRead(t, schemaFile), &s); err != nil {
		t.Fatal(err)
	}
	eq := func(what string, a, b []string) {
		a, b = append([]string(nil), a...), append([]string(nil), b...)
		sort.Strings(a)
		sort.Strings(b)
		if !reflect.DeepEqual(a, b) {
			t.Errorf("%s: schema %v, Go %v", what, a, b)
		}
	}
	eq("root required", s.Required, []string{"schema_version", "classes"})
	eq("methods", s.Defs.Method.Enum, sortedKeys(methods))
	eq("resources", s.Defs.Class.Properties.Resource.Enum, sortedKeys(resources))
	eq("class keys", s.Defs.Class.Required, classKeys)
	eq("size keys", s.Defs.Size.Required, []string{"dist", "mu", "sigma", "min", "max"})
	eq("cache params", s.Defs.ParamsCache.Required, paramKeys[ResourceCache])
	eq("db_pool params", s.Defs.ParamsDBPool.Required, paramKeys[ResourceDBPool])
	eq("probe keys", s.Defs.Probe.Required, []string{"method", "path", "query"})
	for _, p := range []struct{ schema, goRe string }{
		{s.Defs.Path.Pattern, rePath.String()},
		{s.Defs.Class.Properties.Name.Pattern, reName.String()},
		{s.Defs.Probe.Properties.Query.Pattern, reQuery.String()},
	} {
		if p.schema != p.goRe {
			t.Errorf("pattern: schema %s, Go %s", p.schema, p.goRe)
		}
	}
}

func TestSmallDocuments(t *testing.T) {
	for doc, want := range map[string]string{
		"schema_version: 1\nclasses: []\n": "classes: must contain at least one class",
		"schema_version: 1\nclasses: {}\n": "classes: must be an array",
		"[1, 2]\n":                         "(root): must be a mapping",
		"":                                 "empty document",
	} {
		if _, err := Parse([]byte(doc)); err == nil || !strings.Contains(err.Error(), want) {
			t.Errorf("%q: got %v, want %q", doc, err, want)
		}
	}
}

func TestLoadMissingFile(t *testing.T) {
	if _, err := Load("testdata/does_not_exist.yaml"); err == nil {
		t.Fatal("no error for a missing file")
	}
}
