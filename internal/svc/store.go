package svc

import (
	"context"
	"errors"
	"fmt"
	"strings"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"

	"graybench/internal/faultd"
)

// ErrNotFound is returned by Store.GetItem when no row has the id.
var ErrNotFound = errors.New("item not found")

// ListResult summarises the rows one list query returned.
type ListResult struct {
	Rows int64
	Sum  uint64 // Checksum over the first listSumBytes bytes of each row's md5(payload) text, in id order
}

// Store is the Postgres access of the service role; tests use a fake.
type Store interface {
	// GetItem returns the payload of the item with this id (read class, on a cache miss).
	GetItem(ctx context.Context, id int64) ([]byte, error)
	// ListItems reads the first n items in id order (list class): Postgres computes md5(payload) per row, so the work
	// of a list request is done inside the database, on a pooled connection.
	ListItems(ctx context.Context, n int64) (ListResult, error)
	// Ping checks that a pooled connection answers (readiness).
	Ping(ctx context.Context) error
}

// Schema of the items table (created and seeded by the migration Job of the Helm chart,
// deploy/helm/graybench/files/migrate.sql):
//
//	items(id bigint primary key, payload bytea not null)
const (
	sqlGetItem   = "SELECT payload FROM items WHERE id = $1"
	sqlListItems = "SELECT md5(payload) FROM items ORDER BY id LIMIT $1"
)

// listSumBytes bounds the svc-side work per list row (the list class's cost belongs to the DB path, not to svc CPU).
const listSumBytes = 16

// PGStore is the pgx/v5 pool implementation of Store.
type PGStore struct {
	pool *pgxpool.Pool
}

// PGTx adapts a pgx transaction to faultd's held-transaction interface.
type PGTx struct {
	tx pgx.Tx
}

// Commit commits the held pgx transaction.
func (t PGTx) Commit(ctx context.Context) error { return t.tx.Commit(ctx) }

// Rollback releases the held pgx transaction.
func (t PGTx) Rollback(ctx context.Context) error { return t.tx.Rollback(ctx) }

// Begin holds one connection for F-POOL.
func (s *PGStore) Begin(ctx context.Context) (faultd.Tx, error) {
	tx, err := s.pool.Begin(ctx)
	if err != nil {
		return nil, err
	}
	return PGTx{tx: tx}, nil
}

// NewPGStore creates a pool with MaxConns = MinConns = poolSize (brief §S2: a Postgres pool of 8 per pod). The pool
// connects in the background; Ping reports when it can serve.
func NewPGStore(ctx context.Context, dsn string, poolSize int32) (*PGStore, error) {
	cfg, err := pgxpool.ParseConfig(strings.TrimSpace(dsn))
	if err != nil {
		// pgx error texts can contain the DSN; never log it (brief §S7).
		return nil, errors.New("db dsn: cannot parse")
	}
	if poolSize < 1 {
		return nil, fmt.Errorf("db pool size %d < 1", poolSize)
	}
	cfg.MaxConns = poolSize
	cfg.MinConns = poolSize
	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return nil, fmt.Errorf("db pool: %w", err)
	}
	return &PGStore{pool: pool}, nil
}

// Close closes the pool.
func (s *PGStore) Close() { s.pool.Close() }

// GetItem implements Store.
func (s *PGStore) GetItem(ctx context.Context, id int64) ([]byte, error) {
	var payload []byte
	err := s.pool.QueryRow(ctx, sqlGetItem, id).Scan(&payload)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, ErrNotFound
	}
	if err != nil {
		return nil, err
	}
	return payload, nil
}

// ListItems implements Store.
func (s *PGStore) ListItems(ctx context.Context, n int64) (ListResult, error) {
	rows, err := s.pool.Query(ctx, sqlListItems, n)
	if err != nil {
		return ListResult{}, err
	}
	defer rows.Close()
	res := ListResult{Sum: ChecksumInit}
	for rows.Next() {
		// RawValues: the md5 text as received, without a copy per row.
		raw := rows.RawValues()
		if len(raw) != 1 {
			return ListResult{}, fmt.Errorf("list: %d columns", len(raw))
		}
		b := raw[0]
		if len(b) > listSumBytes {
			b = b[:listSumBytes]
		}
		res.Sum = Checksum(res.Sum, b)
		res.Rows++
	}
	if err := rows.Err(); err != nil {
		return ListResult{}, err
	}
	return res, nil
}

// Ping implements Store.
func (s *PGStore) Ping(ctx context.Context) error { return s.pool.Ping(ctx) }
