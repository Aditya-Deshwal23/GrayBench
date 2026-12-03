// Package classes holds the class table: its types, the loader for deploy/classes.yaml, the schema check,
// Classify and the table hash, shared by svc, the picker and loadgen (brief §R1, §S3; task P-M1.2).
//
// Load reads a file; everything else is pure. The YAML is read in a restricted form (yamltree.go), validated rule for
// rule like deploy/classes.schema.json plus the rules JSON Schema cannot express (validate.go), and hashed as SHA-256
// of its RFC 8785 canonical JSON (jcs.go). runner/graybench_runner/classes.py is the Python twin; both are checked on
// the fixtures in testdata/ and against each other (runner/tests/test_classes_xlang.py). Decision D-034.
//
// The class comes from trusted route configuration only (method and path); client headers never influence it
// (invariants I1, I2).
package classes
