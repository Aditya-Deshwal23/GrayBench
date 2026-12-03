// Package classes will hold the class table: its types, the loader for deploy/classes.yaml, the schema check,
// classify() and the table hash, shared by svc, the picker and loadgen (brief §R1).
//
// Purity: pure, except for the file read in the loader. The class comes from trusted route configuration only;
// client headers never influence it (invariants I1, I2).
//
// Placeholder: no code yet (task P-M1.2).
package classes
