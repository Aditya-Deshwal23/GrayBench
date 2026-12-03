package classes

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"math"
	"regexp"
	"strconv"

	"go.yaml.in/yaml/v3"
)

// The class table is read as a restricted YAML: one document of mappings, sequences and scalars, resolved with the
// YAML 1.2 core schema for plain scalars (decimal integers only). Anchors, aliases, explicit tags, duplicate keys,
// non-string keys and non-finite numbers are errors. runner/graybench_runner/strict_yaml.py implements the same rules,
// so both languages build the same tree from the same bytes (cross-language test).

// maxExactInt is 2^53: every integer up to this magnitude is exact as an IEEE double (RFC 8785 numbers).
const maxExactInt = 1 << 53

var (
	reNull  = regexp.MustCompile(`^(~|null|Null|NULL|)$`)
	reTrue  = regexp.MustCompile(`^(true|True|TRUE)$`)
	reFalse = regexp.MustCompile(`^(false|False|FALSE)$`)
	reInt   = regexp.MustCompile(`^[-+]?[0-9]+$`)
	reFloat = regexp.MustCompile(`^[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?$`)
	reInf   = regexp.MustCompile(`^([-+]?\.(inf|Inf|INF)|\.(nan|NaN|NAN))$`)
)

// parseTree parses data into a tree of nil, bool, int64, float64, string, []any and map[string]any.
func parseTree(data []byte) (any, error) {
	dec := yaml.NewDecoder(bytes.NewReader(data))
	var doc yaml.Node
	if err := dec.Decode(&doc); err != nil {
		if errors.Is(err, io.EOF) {
			return nil, errors.New("yaml: empty document")
		}
		return nil, fmt.Errorf("yaml: %w", err)
	}
	var extra yaml.Node
	if err := dec.Decode(&extra); !errors.Is(err, io.EOF) {
		if err != nil {
			return nil, fmt.Errorf("yaml: %w", err)
		}
		return nil, errors.New("yaml: more than one document")
	}
	if doc.Kind != yaml.DocumentNode || len(doc.Content) != 1 {
		return nil, errors.New("yaml: empty document")
	}
	return convertNode(doc.Content[0], "")
}

func convertNode(n *yaml.Node, path string) (any, error) {
	where := path
	if where == "" {
		where = "(root)"
	}
	if n.Kind == yaml.AliasNode {
		return nil, fmt.Errorf("%s: yaml aliases are not allowed (line %d)", where, n.Line)
	}
	if n.Anchor != "" {
		return nil, fmt.Errorf("%s: yaml anchors are not allowed (line %d)", where, n.Line)
	}
	if n.Style&yaml.TaggedStyle != 0 {
		return nil, fmt.Errorf("%s: explicit yaml tags are not allowed (line %d)", where, n.Line)
	}
	switch n.Kind {
	case yaml.MappingNode:
		out := make(map[string]any, len(n.Content)/2)
		for i := 0; i+1 < len(n.Content); i += 2 {
			k, v := n.Content[i], n.Content[i+1]
			key, err := convertNode(k, path)
			if err != nil {
				return nil, err
			}
			ks, ok := key.(string)
			if !ok || k.Kind != yaml.ScalarNode {
				return nil, fmt.Errorf("%s: mapping keys must be strings (line %d)", where, k.Line)
			}
			child := joinKey(path, ks)
			if _, dup := out[ks]; dup {
				return nil, fmt.Errorf("%s: duplicate key (line %d)", child, k.Line)
			}
			val, err := convertNode(v, child)
			if err != nil {
				return nil, err
			}
			out[ks] = val
		}
		return out, nil
	case yaml.SequenceNode:
		out := make([]any, 0, len(n.Content))
		for i, c := range n.Content {
			val, err := convertNode(c, fmt.Sprintf("%s[%d]", path, i))
			if err != nil {
				return nil, err
			}
			out = append(out, val)
		}
		return out, nil
	case yaml.ScalarNode:
		const quoted = yaml.DoubleQuotedStyle | yaml.SingleQuotedStyle | yaml.LiteralStyle | yaml.FoldedStyle
		if n.Style&quoted != 0 {
			return n.Value, nil
		}
		v, err := resolvePlain(n.Value)
		if err != nil {
			return nil, fmt.Errorf("%s: %w (line %d)", where, err, n.Line)
		}
		return v, nil
	default:
		return nil, fmt.Errorf("%s: unsupported yaml node (line %d)", where, n.Line)
	}
}

// resolvePlain applies the YAML 1.2 core schema (decimal integers only) to a plain scalar.
func resolvePlain(s string) (any, error) {
	switch {
	case reNull.MatchString(s):
		return nil, nil
	case reTrue.MatchString(s):
		return true, nil
	case reFalse.MatchString(s):
		return false, nil
	case reInt.MatchString(s):
		i, err := strconv.ParseInt(s, 10, 64)
		if err != nil || i > maxExactInt || i < -maxExactInt {
			return nil, fmt.Errorf("integer %q out of range (|n| ≤ 2^53)", s)
		}
		return i, nil
	case reFloat.MatchString(s):
		f, err := strconv.ParseFloat(s, 64)
		if err != nil || math.IsInf(f, 0) || math.IsNaN(f) {
			return nil, fmt.Errorf("number %q is not a finite double", s)
		}
		return f, nil
	case reInf.MatchString(s):
		return nil, fmt.Errorf("non-finite number %q is not allowed", s)
	}
	return s, nil
}

func joinKey(path, key string) string {
	if path == "" {
		return key
	}
	return path + "." + key
}
