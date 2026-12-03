-- GrayBench testbed schema v1 (P-M1.3). Idempotent and convergent: safe to run on every helm install/upgrade; any
-- earlier content of items is brought to exactly the seed below.
-- items: read (SELECT payload by primary key; keys 0..9 999 = classes.yaml params.keys) and list
-- (SELECT md5(payload) ... ORDER BY id LIMIT n; the largest n, at size 20, must stay below the row count:
-- deploy/TESTBED.md §8).
-- Deterministic seed: 200 000 rows, payload = md5(id::text) repeated 8 times (256 bytes); no random values.
CREATE TABLE IF NOT EXISTS items (
  id      bigint PRIMARY KEY,
  payload bytea  NOT NULL
);
INSERT INTO items (id, payload)
SELECT g, convert_to(repeat(md5(g::text), 8), 'UTF8')
FROM generate_series(0, 199999) AS g
ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload WHERE items.payload IS DISTINCT FROM EXCLUDED.payload;
DELETE FROM items WHERE id < 0 OR id > 199999;
VACUUM ANALYZE items;
SELECT 'items' AS "table", count(*) AS rows, min(id) AS min_id, max(id) AS max_id,
       min(length(payload)) AS min_bytes, max(length(payload)) AS max_bytes,
       md5(string_agg(encode(payload, 'hex'), '' ORDER BY id)) AS content_md5
FROM items;
