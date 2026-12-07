package picker

import (
	"net/http"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

// Metrics holds the picker's Prometheus metrics. R-021: only metrics of the refinement report §8 catalog are
// exported, so the registry is private (no Go runtime or process collectors) and the stub registers only
// graybench_failopen_total{reason}.
type Metrics struct {
	reg      *prometheus.Registry
	failOpen *prometheus.CounterVec
}

// NewMetrics creates the registry with every fail-open reason pre-initialised to 0.
func NewMetrics() *Metrics {
	m := &Metrics{
		reg: prometheus.NewRegistry(),
		failOpen: prometheus.NewCounterVec(prometheus.CounterOpts{
			Name: "graybench_failopen_total",
			Help: "Requests answered without a destination header (fail-open), by reason.",
		}, []string{"reason"}),
	}
	m.reg.MustRegister(m.failOpen)
	for _, r := range FailOpenReasons() {
		m.failOpen.WithLabelValues(string(r))
	}
	return m
}

// FailOpen increments graybench_failopen_total{reason}. ReasonOverride is not a fail-open and is ignored.
func (m *Metrics) FailOpen(r Reason) {
	if m == nil || r == ReasonOverride {
		return
	}
	m.failOpen.WithLabelValues(string(r)).Inc()
}

// Handler serves the registry in the Prometheus text format.
func (m *Metrics) Handler() http.Handler {
	return promhttp.HandlerFor(m.reg, promhttp.HandlerOpts{})
}

// Registry exposes the registry to tests.
func (m *Metrics) Registry() *prometheus.Registry { return m.reg }
