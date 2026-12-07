package picker

import (
	"context"
	"io"
	"log/slog"
	"reflect"
	"testing"
	"time"

	discoveryv1 "k8s.io/api/discovery/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/client-go/kubernetes/fake"
)

func waitFor(t *testing.T, what string, cond func() bool) {
	t.Helper()
	deadline := time.Now().Add(10 * time.Second)
	for time.Now().Before(deadline) {
		if cond() {
			return
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatalf("timed out waiting for %s", what)
}

func TestWatcherFollowsEndpointSlices(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	client := fake.NewClientset()
	ns := "graybench"
	if _, err := client.CoreV1().Services(ns).Create(ctx, testService(), metav1.CreateOptions{}); err != nil {
		t.Fatal(err)
	}
	s := slice("svc-a", "svc", discoveryv1.AddressTypeIPv4, httpPorts(8080), ep("10.0.0.1", ptr(true)),
		ep("10.0.0.2", ptr(false)))
	if _, err := client.DiscoveryV1().EndpointSlices(ns).Create(ctx, s, metav1.CreateOptions{}); err != nil {
		t.Fatal(err)
	}
	allow := NewAllowList(time.Now, StaleAfterS*time.Second)
	w := &Watcher{Client: client, Namespace: ns, Service: "svc", ServicePort: 8080, Allow: allow,
		Log: slog.New(slog.NewTextHandler(io.Discard, nil)), ProbeEvery: 20 * time.Millisecond}
	done := make(chan error, 1)
	go func() { done <- w.Run(ctx) }()
	eq := func(want ...string) func() bool {
		return func() bool { return reflect.DeepEqual(allow.Snapshot().Endpoints, want) && allow.Ready() }
	}
	waitFor(t, "initial sync", eq("10.0.0.1:8080"))

	s.Endpoints[1].Conditions.Ready = ptr(true) // pod 2 becomes Ready
	if _, err := client.DiscoveryV1().EndpointSlices(ns).Update(ctx, s, metav1.UpdateOptions{}); err != nil {
		t.Fatal(err)
	}
	waitFor(t, "ready update", eq("10.0.0.1:8080", "10.0.0.2:8080"))

	if err := client.DiscoveryV1().EndpointSlices(ns).Delete(ctx, "svc-a", metav1.DeleteOptions{}); err != nil {
		t.Fatal(err)
	}
	waitFor(t, "slice deleted", func() bool { return len(allow.Snapshot().Endpoints) == 0 && allow.Ready() })

	if err := client.CoreV1().Services(ns).Delete(ctx, "svc", metav1.DeleteOptions{}); err != nil {
		t.Fatal(err)
	}
	waitFor(t, "service deleted", func() bool { return len(allow.Snapshot().Endpoints) == 0 })
	cancel()
	if err := <-done; err != nil {
		t.Fatal(err)
	}
}
