package picker

import (
	"reflect"
	"sync"
	"testing"
	"time"

	corev1 "k8s.io/api/core/v1"
	discoveryv1 "k8s.io/api/discovery/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

func ptr[T any](v T) *T { return &v }

func testService() *corev1.Service {
	return &corev1.Service{
		ObjectMeta: metav1.ObjectMeta{Namespace: "graybench", Name: "svc"},
		Spec: corev1.ServiceSpec{Ports: []corev1.ServicePort{
			{Name: "metrics", Port: 9100, Protocol: corev1.ProtocolTCP},
			{Name: "http", Port: 8080, Protocol: corev1.ProtocolTCP},
		}},
	}
}

func slice(name, svc string, at discoveryv1.AddressType, ports []discoveryv1.EndpointPort, eps ...discoveryv1.Endpoint) *discoveryv1.EndpointSlice {
	return &discoveryv1.EndpointSlice{
		ObjectMeta: metav1.ObjectMeta{Namespace: "graybench", Name: name,
			Labels: map[string]string{discoveryv1.LabelServiceName: svc}},
		AddressType: at, Ports: ports, Endpoints: eps,
	}
}

func ep(addr string, ready *bool) discoveryv1.Endpoint {
	return discoveryv1.Endpoint{Addresses: []string{addr}, Conditions: discoveryv1.EndpointConditions{Ready: ready}}
}

func httpPorts(port int32) []discoveryv1.EndpointPort {
	return []discoveryv1.EndpointPort{
		{Name: ptr("metrics"), Port: ptr[int32](9100), Protocol: ptr(corev1.ProtocolTCP)},
		{Name: ptr("http"), Port: ptr(port), Protocol: ptr(corev1.ProtocolTCP)},
	}
}

func TestEndpointsFromSlices(t *testing.T) {
	slices := []*discoveryv1.EndpointSlice{
		slice("svc-a", "svc", discoveryv1.AddressTypeIPv4, httpPorts(18080),
			ep("10.0.0.3", ptr(true)), ep("10.0.0.1", nil), ep("10.0.0.2", ptr(false))),
		// Same endpoint in a second slice (during slice migration): listed once.
		slice("svc-b", "svc", discoveryv1.AddressTypeIPv4, httpPorts(18080), ep("10.0.0.1", ptr(true))),
		slice("svc-v6", "svc", discoveryv1.AddressTypeIPv6, httpPorts(18080), ep("fd00::5", ptr(true))),
		slice("svc-fqdn", "svc", discoveryv1.AddressTypeFQDN, httpPorts(18080), ep("example.test", ptr(true))),
		slice("other", "other", discoveryv1.AddressTypeIPv4, httpPorts(18080), ep("10.9.9.9", ptr(true))),
		// A slice without the Service port's name: not used.
		slice("svc-noport", "svc", discoveryv1.AddressTypeIPv4,
			[]discoveryv1.EndpointPort{{Name: ptr("grpc"), Port: ptr[int32](9000)}}, ep("10.0.0.8", ptr(true))),
		nil,
	}
	got, err := EndpointsFromSlices(testService(), 8080, slices)
	if err != nil {
		t.Fatal(err)
	}
	want := []string{"10.0.0.1:18080", "10.0.0.3:18080", "[fd00::5]:18080"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("got %v, want %v", got, want)
	}
	if _, err := EndpointsFromSlices(testService(), 1234, slices); err == nil {
		t.Fatal("unknown service port accepted")
	}
	if _, err := EndpointsFromSlices(nil, 8080, slices); err == nil {
		t.Fatal("nil service accepted")
	}
}

func TestEndpointsFromSlicesUnnamedPort(t *testing.T) {
	svc := testService()
	svc.Spec.Ports = []corev1.ServicePort{{Port: 80}} // single unnamed port: slice port name "" and protocol TCP
	s := slice("s", "svc", discoveryv1.AddressTypeIPv4,
		[]discoveryv1.EndpointPort{{Port: ptr[int32](8080)}}, ep("10.1.0.1", nil))
	got, err := EndpointsFromSlices(svc, 80, []*discoveryv1.EndpointSlice{s})
	if err != nil || !reflect.DeepEqual(got, []string{"10.1.0.1:8080"}) {
		t.Fatalf("got %v, %v", got, err)
	}
}

type fakeClock struct {
	mu sync.Mutex
	t  time.Time
}

func (c *fakeClock) now() time.Time { c.mu.Lock(); defer c.mu.Unlock(); return c.t }
func (c *fakeClock) add(d time.Duration) {
	c.mu.Lock()
	c.t = c.t.Add(d)
	c.mu.Unlock()
}

func TestAllowListStaleness(t *testing.T) {
	clk := &fakeClock{t: time.Unix(1000, 0)}
	a := NewAllowList(clk.now, StaleAfterS*time.Second)
	if s := a.Snapshot(); !s.Stale || a.Ready() || a.AgeS() != -1 {
		t.Fatal("never-synced allow-list must be stale and not ready")
	}
	a.Touch() // a probe before the first sync does not make it fresh
	if a.Ready() {
		t.Fatal("touch before sync made it ready")
	}
	a.Replace([]string{"b:1", "a:1", "a:1"})
	s := a.Snapshot()
	if s.Stale || !reflect.DeepEqual(s.Endpoints, []string{"a:1", "b:1"}) || !a.Contains("b:1") || a.Contains("c:1") {
		t.Fatalf("after replace: %+v", s)
	}
	clk.add(30 * time.Second)
	if a.Snapshot().Stale {
		t.Fatal("exactly 30 s is not stale (> 30 s is)")
	}
	clk.add(time.Millisecond)
	if !a.Snapshot().Stale || a.Ready() {
		t.Fatal("> 30 s must be stale")
	}
	a.Touch()
	if a.Snapshot().Stale {
		t.Fatal("a successful probe refreshes the allow-list")
	}
	a.Replace(nil)
	if s := a.Snapshot(); s.Stale || len(s.Endpoints) != 0 {
		t.Fatalf("empty replace: %+v", s)
	}
}
