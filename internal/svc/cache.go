package svc

import (
	"container/list"
	"sync"
)

// Cache is the pod-local LRU cache of the read class (architecture §4: "pod-local cache, DB on miss"). It has an
// on/off switch: while disabled every Get misses and Put stores nothing (F-CACHE, P-M1.5, disables it and flushes it).
// Safe for concurrent use.
type Cache struct {
	mu       sync.Mutex
	capacity int
	enabled  bool
	order    *list.List // front = most recently used; values are *cacheEntry
	index    map[int64]*list.Element
}

type cacheEntry struct {
	key   int64
	value []byte
}

// NewCache returns an enabled cache that holds at most capacity entries (capacity ≥ 1).
func NewCache(capacity int) *Cache {
	if capacity < 1 {
		capacity = 1
	}
	return &Cache{capacity: capacity, enabled: true, order: list.New(), index: make(map[int64]*list.Element, capacity)}
}

// Get returns the value for key and true on a hit. The returned slice must not be modified.
func (c *Cache) Get(key int64) ([]byte, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if !c.enabled {
		return nil, false
	}
	e, ok := c.index[key]
	if !ok {
		return nil, false
	}
	c.order.MoveToFront(e)
	return e.Value.(*cacheEntry).value, true
}

// Put stores a copy of value under key, evicting the least recently used entry when full. No-op while disabled.
func (c *Cache) Put(key int64, value []byte) {
	v := append([]byte(nil), value...)
	c.mu.Lock()
	defer c.mu.Unlock()
	if !c.enabled {
		return
	}
	if e, ok := c.index[key]; ok {
		e.Value.(*cacheEntry).value = v
		c.order.MoveToFront(e)
		return
	}
	if c.order.Len() >= c.capacity {
		last := c.order.Back()
		c.order.Remove(last)
		delete(c.index, last.Value.(*cacheEntry).key)
	}
	c.index[key] = c.order.PushFront(&cacheEntry{key: key, value: v})
}

// SetEnabled switches the cache on or off. Turning it off keeps the entries (Flush removes them).
func (c *Cache) SetEnabled(on bool) {
	c.mu.Lock()
	c.enabled = on
	c.mu.Unlock()
}

// Enabled reports whether the cache is on.
func (c *Cache) Enabled() bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.enabled
}

// Flush removes every entry.
func (c *Cache) Flush() {
	c.mu.Lock()
	c.order.Init()
	c.index = make(map[int64]*list.Element, c.capacity)
	c.mu.Unlock()
}

// Len returns the number of entries.
func (c *Cache) Len() int {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.order.Len()
}
