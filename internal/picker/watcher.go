package picker

import (
	"context"
	"fmt"
	"log/slog"
	"time"

	corev1 "k8s.io/api/core/v1"
	discoveryv1 "k8s.io/api/discovery/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/fields"
	"k8s.io/apimachinery/pkg/labels"
	"k8s.io/client-go/informers"
	"k8s.io/client-go/kubernetes"
	"k8s.io/client-go/tools/cache"
)

// Watcher keeps an AllowList equal to the Ready endpoints of one Service port. Content comes from two namespaced
// informers (the Service by name, its EndpointSlices by the kubernetes.io/service-name label; RBAC: get/list/watch on
// both, in that namespace only). Every informer event recomputes the list (a "watch event"); a direct List against
// the API server every ProbeEvery proves it still answers (a "successful sync") and only touches the timestamp — the
// informers' reflectors re-list on their own after a broken watch. If neither happens for StaleAfterS, the allow-list
// is stale and the picker fails open.
type Watcher struct {
	Client       kubernetes.Interface
	Namespace    string
	Service      string
	ServicePort  int32
	Allow        *AllowList
	Log          *slog.Logger
	ProbeEvery   time.Duration // default 10 s
	ProbeTimeout time.Duration // default 5 s
}

// Run starts the informers and the probe loop and blocks until ctx is done. It returns an error only if the
// informer caches never sync before ctx ends.
func (w *Watcher) Run(ctx context.Context) error {
	if w.ProbeEvery <= 0 {
		w.ProbeEvery = 10 * time.Second
	}
	if w.ProbeTimeout <= 0 {
		w.ProbeTimeout = 5 * time.Second
	}
	svcFactory := informers.NewSharedInformerFactoryWithOptions(w.Client, 0, informers.WithNamespace(w.Namespace),
		informers.WithTweakListOptions(func(o *metav1.ListOptions) {
			o.FieldSelector = fields.OneTermEqualSelector("metadata.name", w.Service).String()
		}))
	sel := labels.SelectorFromSet(labels.Set{discoveryv1.LabelServiceName: w.Service})
	sliceFactory := informers.NewSharedInformerFactoryWithOptions(w.Client, 0, informers.WithNamespace(w.Namespace),
		informers.WithTweakListOptions(func(o *metav1.ListOptions) { o.LabelSelector = sel.String() }))
	svcInf := svcFactory.Core().V1().Services()
	sliceInf := sliceFactory.Discovery().V1().EndpointSlices()

	synced := make(chan struct{})
	recompute := func() {
		select {
		case <-synced:
		default:
			return // before the initial sync the caches may be partial
		}
		w.recompute(svcInf.Lister().Services(w.Namespace).Get, func() ([]*discoveryv1.EndpointSlice, error) {
			return sliceInf.Lister().EndpointSlices(w.Namespace).List(sel)
		})
	}
	h := cache.ResourceEventHandlerFuncs{
		AddFunc:    func(any) { recompute() },
		UpdateFunc: func(any, any) { recompute() },
		DeleteFunc: func(any) { recompute() },
	}
	if _, err := svcInf.Informer().AddEventHandler(h); err != nil {
		return err
	}
	if _, err := sliceInf.Informer().AddEventHandler(h); err != nil {
		return err
	}
	svcFactory.Start(ctx.Done())
	sliceFactory.Start(ctx.Done())
	defer svcFactory.Shutdown()
	defer sliceFactory.Shutdown()
	if !cache.WaitForCacheSync(ctx.Done(), svcInf.Informer().HasSynced, sliceInf.Informer().HasSynced) {
		return fmt.Errorf("picker: allow-list caches did not sync: %w", ctx.Err())
	}
	close(synced)
	recompute()

	t := time.NewTicker(w.ProbeEvery)
	defer t.Stop()
	for {
		select {
		case <-ctx.Done():
			return nil
		case <-t.C:
			w.probe(ctx, sel)
		}
	}
}

func (w *Watcher) recompute(getSvc func(string) (*corev1.Service, error), listSlices func() ([]*discoveryv1.EndpointSlice, error)) {
	svc, err := getSvc(w.Service)
	if err != nil {
		w.Log.Warn("allow-list: service not available; allow-list emptied", "service", w.Namespace+"/"+w.Service,
			"err", err.Error())
		w.Allow.Replace(nil)
		return
	}
	sl, err := listSlices()
	if err != nil {
		w.Log.Warn("allow-list: endpoint slices not listed; allow-list kept", "err", err.Error())
		return
	}
	eps, err := EndpointsFromSlices(svc, w.ServicePort, sl)
	if err != nil {
		w.Log.Warn("allow-list: allow-list emptied", "err", err.Error())
		w.Allow.Replace(nil)
		return
	}
	w.Allow.Replace(eps)
	w.Log.Info("allow-list: updated", "endpoints", len(eps))
}

func (w *Watcher) probe(ctx context.Context, sel labels.Selector) {
	pctx, cancel := context.WithTimeout(ctx, w.ProbeTimeout)
	defer cancel()
	_, err := w.Client.DiscoveryV1().EndpointSlices(w.Namespace).List(pctx, metav1.ListOptions{
		LabelSelector: sel.String(), Limit: 1,
	})
	if err != nil {
		w.Log.Warn("allow-list: API probe failed", "err", err.Error(), "age_s", w.Allow.AgeS())
		return
	}
	w.Allow.Touch()
}
