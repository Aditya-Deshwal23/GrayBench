package svc

import (
	"sync"
	"testing"
)

func TestCacheLRU(t *testing.T) {
	c := NewCache(2)
	c.Put(1, []byte("one"))
	c.Put(2, []byte("two"))
	if _, ok := c.Get(1); !ok { // 1 becomes most recent
		t.Fatal("miss on 1")
	}
	c.Put(3, []byte("three")) // evicts 2
	if _, ok := c.Get(2); ok {
		t.Fatal("2 not evicted")
	}
	for _, k := range []int64{1, 3} {
		if _, ok := c.Get(k); !ok {
			t.Fatalf("miss on %d", k)
		}
	}
	if c.Len() != 2 {
		t.Fatalf("Len %d", c.Len())
	}
	c.Put(1, []byte("uno"))
	if v, _ := c.Get(1); string(v) != "uno" {
		t.Fatalf("update: %q", v)
	}
}

func TestCachePutCopies(t *testing.T) {
	c := NewCache(4)
	b := []byte("abc")
	c.Put(1, b)
	b[0] = 'X'
	if v, _ := c.Get(1); string(v) != "abc" {
		t.Fatalf("cache aliases the caller's slice: %q", v)
	}
}

func TestCacheOnOffAndFlush(t *testing.T) {
	c := NewCache(4)
	c.Put(1, []byte("a"))
	c.SetEnabled(false)
	if c.Enabled() {
		t.Fatal("still enabled")
	}
	if _, ok := c.Get(1); ok {
		t.Fatal("hit while disabled")
	}
	c.Put(2, []byte("b"))
	c.SetEnabled(true)
	if _, ok := c.Get(1); !ok {
		t.Fatal("disabling dropped entries (only Flush may)")
	}
	if _, ok := c.Get(2); ok {
		t.Fatal("Put stored while disabled")
	}
	c.Flush()
	if _, ok := c.Get(1); ok || c.Len() != 0 {
		t.Fatal("Flush kept entries")
	}
}

func TestCacheConcurrent(t *testing.T) {
	c := NewCache(64)
	var wg sync.WaitGroup
	for g := 0; g < 8; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			for i := 0; i < 2000; i++ {
				k := int64((g*31 + i) % 200)
				if _, ok := c.Get(k); !ok {
					c.Put(k, []byte{byte(k)})
				}
				if i%500 == 0 {
					c.SetEnabled(i%1000 != 0)
				}
			}
		}(g)
	}
	wg.Wait()
	if c.Len() > 64 {
		t.Fatalf("Len %d > capacity", c.Len())
	}
}
