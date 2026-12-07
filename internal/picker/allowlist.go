package picker

import (
	"fmt"
	"net"
	"slices"
	"strconv"
	"sync"
	"time"

	corev1 "k8s.io/api/core/v1"
	discoveryv1 "k8s.io/api/discovery/v1"
)

// StaleAfterS is the allow-list staleness limit (brief §S5, architecture amendment A8): older ⇒ fail open.
const StaleAfterS = 30

// AllowList holds the current Ready endpoints of the target Service and the time of the last successful sync or
// watch event. Readers get an immutable snapshot; writers replace it whole.
type AllowList struct {
	now        func() time.Time
	staleAfter time.Duration

	mu     sync.RWMutex
	eps    []string
	set    map[string]struct{}
	synced bool
	last   time.Time // monotonic reading of now() at the last Replace or Touch
}

// NewAllowList returns an empty, unsynced allow-list. now is the clock (time.Now in production; durations only).
func NewAllowList(now func() time.Time, staleAfter time.Duration) *AllowList {
	return &AllowList{now: now, staleAfter: staleAfter, set: map[string]struct{}{}}
}

// Replace installs a new endpoint set (any order, duplicates allowed) and counts as a sync.
func (a *AllowList) Replace(eps []string) {
	sorted := slices.Clone(eps)
	slices.Sort(sorted)
	sorted = slices.Compact(sorted)
	set := make(map[string]struct{}, len(sorted))
	for _, e := range sorted {
		set[e] = struct{}{}
	}
	t := a.now()
	a.mu.Lock()
	a.eps, a.set, a.synced, a.last = sorted, set, true, t
	a.mu.Unlock()
}

// Touch records a successful sync that did not change the content (the API server answered).
func (a *AllowList) Touch() {
	t := a.now()
	a.mu.Lock()
	if a.synced {
		a.last = t
	}
	a.mu.Unlock()
}

// Snapshot returns the endpoints and whether they are stale (never synced, or last sync older than the limit).
func (a *AllowList) Snapshot() Snapshot {
	t := a.now()
	a.mu.RLock()
	defer a.mu.RUnlock()
	return Snapshot{Endpoints: a.eps, Stale: !a.synced || t.Sub(a.last) > a.staleAfter}
}

// Contains reports whether ep is in the current allow-list.
func (a *AllowList) Contains(ep string) bool {
	a.mu.RLock()
	defer a.mu.RUnlock()
	_, ok := a.set[ep]
	return ok
}

// Ready reports whether the allow-list has synced and is not stale (the readiness condition).
func (a *AllowList) Ready() bool { return !a.Snapshot().Stale }

// AgeS returns the seconds since the last sync, or -1 if never synced (for logs).
func (a *AllowList) AgeS() float64 {
	t := a.now()
	a.mu.RLock()
	defer a.mu.RUnlock()
	if !a.synced {
		return -1
	}
	return t.Sub(a.last).Seconds()
}

// EndpointsFromSlices returns the "ip:port" of every Ready endpoint of svc for its port servicePort: the slice port
// backing that Service port is the one with the same name and protocol (Kubernetes EndpointSlice semantics); a nil
// Ready condition counts as ready (k8s.io/api discovery/v1 EndpointConditions); only the first address of an endpoint
// is used (as kube-proxy does); FQDN slices and slices of other Services are ignored.
func EndpointsFromSlices(svc *corev1.Service, servicePort int32, slicesIn []*discoveryv1.EndpointSlice) ([]string, error) {
	if svc == nil {
		return nil, fmt.Errorf("picker: service is nil")
	}
	var sp *corev1.ServicePort
	for i := range svc.Spec.Ports {
		if svc.Spec.Ports[i].Port == servicePort {
			sp = &svc.Spec.Ports[i]
			break
		}
	}
	if sp == nil {
		return nil, fmt.Errorf("picker: service %s/%s has no port %d", svc.Namespace, svc.Name, servicePort)
	}
	proto := sp.Protocol
	if proto == "" {
		proto = corev1.ProtocolTCP
	}
	var out []string
	for _, s := range slicesIn {
		if s == nil || s.Namespace != svc.Namespace || s.Labels[discoveryv1.LabelServiceName] != svc.Name {
			continue
		}
		if s.AddressType != discoveryv1.AddressTypeIPv4 && s.AddressType != discoveryv1.AddressTypeIPv6 {
			continue
		}
		port, ok := slicePort(s, sp.Name, proto)
		if !ok {
			continue
		}
		for _, ep := range s.Endpoints {
			if ep.Conditions.Ready != nil && !*ep.Conditions.Ready {
				continue
			}
			if len(ep.Addresses) == 0 || net.ParseIP(ep.Addresses[0]) == nil {
				continue
			}
			out = append(out, net.JoinHostPort(ep.Addresses[0], strconv.Itoa(int(port))))
		}
	}
	slices.Sort(out)
	return slices.Compact(out), nil
}

func slicePort(s *discoveryv1.EndpointSlice, name string, proto corev1.Protocol) (int32, bool) {
	for _, p := range s.Ports {
		pn := ""
		if p.Name != nil {
			pn = *p.Name
		}
		pp := corev1.ProtocolTCP
		if p.Protocol != nil {
			pp = *p.Protocol
		}
		if pn == name && pp == proto && p.Port != nil && *p.Port > 0 {
			return *p.Port, true
		}
	}
	return 0, false
}
