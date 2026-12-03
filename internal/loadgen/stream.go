package loadgen

import (
	"crypto/sha256"
	"encoding/binary"
	"math/rand/v2"
)

// Stream names: one independent random stream per schedule dimension (common random numbers, 07 §4). Never rename a
// stream: the name is part of its seed.
const (
	StreamArrivals = "arrivals"
	StreamClass    = "class"
	StreamSize     = "size"
	StreamKey      = "key"
	StreamGateway  = "gateway"
)

// StreamSeed is SHA-256(seed ‖ scenario ‖ 0x00 ‖ name): seed as 8 bytes big-endian, then the scenario and the stream
// name as UTF-8, separated by one zero byte (the spec's scenario pattern excludes it, so the encoding is unambiguous).
func StreamSeed(seed uint64, scenario, name string) [32]byte {
	b := make([]byte, 0, 8+len(scenario)+1+len(name))
	b = binary.BigEndian.AppendUint64(b, seed)
	b = append(b, scenario...)
	b = append(b, 0)
	b = append(b, name...)
	return sha256.Sum256(b)
}

// NewStream returns the ChaCha8 stream for (seed, scenario, name).
func NewStream(seed uint64, scenario, name string) *rand.Rand {
	return rand.New(rand.NewChaCha8(StreamSeed(seed, scenario, name)))
}
