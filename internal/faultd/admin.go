package faultd

import (
	"crypto/subtle"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"
)

// RunSwitcher atomically switches the receipt log.
type RunSwitcher interface {
	SwitchRun(runID string) error
}

// ReceiptStatusProvider reports admin-safe receipt log status.
type ReceiptStatusProvider interface {
	ReceiptStatus() map[string]any
}

// Manager owns authenticated fault and run-switch HTTP handlers.
type Manager struct {
	mu       sync.RWMutex
	faults   map[string]Fault
	token    []byte
	logger   *FaultLogger
	runID    string
	switcher RunSwitcher
	switchMu sync.Mutex
}

// NewManager loads the bearer token and creates the fault logger.
func NewManager(tokenFile, dataDir, runID, podUID string, clock Clock, switcher RunSwitcher) (*Manager, error) {
	token, err := os.ReadFile(tokenFile)
	if err != nil {
		return nil, err
	}
	token = []byte(strings.TrimSpace(string(token)))
	if len(token) == 0 {
		return nil, errors.New("faultd token is empty")
	}
	logger, err := NewFaultLogger(dataDir, runID, podUID, clock)
	if err != nil {
		return nil, err
	}
	return &Manager{faults: map[string]Fault{}, token: token, logger: logger, runID: runID, switcher: switcher}, nil
}

// Register adds one fault implementation under its ID.
func (m *Manager) Register(id string, fault Fault) {
	m.mu.Lock()
	m.faults[id] = fault
	m.mu.Unlock()
}

// Logger returns the shared fault JSONL writer.
func (m *Manager) Logger() *FaultLogger { return m.logger }

// Handler returns the authenticated admin API.
func (m *Manager) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/faults/", m.handleFault)
	mux.HandleFunc("GET /v1/faults", m.handleStatus)
	mux.HandleFunc("POST /v1/run", m.handleRunSwitch)
	mux.HandleFunc("GET /v1/run", m.handleRunGet)
	mux.HandleFunc("GET /v1/receipt-log", m.handleReceiptStatus)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		provided := r.Header.Get("Authorization")
		const prefix = "Bearer "
		if !strings.HasPrefix(provided, prefix) {
			w.Header().Set("WWW-Authenticate", "Bearer")
			writeAdminJSON(w, http.StatusUnauthorized, map[string]string{"error": "unauthorized"})
			return
		}
		got := []byte(strings.TrimPrefix(provided, prefix))
		if subtle.ConstantTimeCompare(got, m.token) != 1 {
			w.Header().Set("WWW-Authenticate", "Bearer")
			writeAdminJSON(w, http.StatusUnauthorized, map[string]string{"error": "unauthorized"})
			return
		}
		mux.ServeHTTP(w, r)
	})
}

func writeAdminJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func decodeStrict(r *http.Request, dst any) error {
	dec := json.NewDecoder(r.Body)
	dec.DisallowUnknownFields()
	if err := dec.Decode(dst); err != nil {
		return err
	}
	var extra any
	if err := dec.Decode(&extra); err != io.EOF {
		return errors.New("request body must contain one JSON object")
	}
	return nil
}

func (m *Manager) handleFault(w http.ResponseWriter, r *http.Request) {
	parts := strings.Split(strings.Trim(r.URL.Path, "/"), "/")
	if len(parts) != 4 || parts[0] != "v1" || parts[1] != "faults" {
		writeAdminJSON(w, http.StatusNotFound, map[string]string{"error": "not found"})
		return
	}
	id := parts[2]
	action := parts[3]
	m.mu.RLock()
	fault, ok := m.faults[id]
	m.mu.RUnlock()
	if !ok {
		writeAdminJSON(w, http.StatusNotFound, map[string]string{"error": "unknown fault id"})
		return
	}
	switch action {
	case "start":
		if r.Method != http.MethodPost {
			writeAdminJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "method not allowed"})
			return
		}
		var req struct {
			Params        map[string]any `json:"params"`
			RampMs        int64          `json:"ramp_ms"`
			MaxDurationMs *int64         `json:"max_duration_ms"`
		}
		if err := decodeStrict(r, &req); err != nil {
			writeAdminJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid JSON"})
			return
		}
		if req.MaxDurationMs == nil {
			writeAdminJSON(w, http.StatusBadRequest, map[string]string{"error": "missing max_duration_ms"})
			return
		}
		if err := fault.Start(req.Params, req.RampMs, *req.MaxDurationMs); err != nil {
			if strings.Contains(err.Error(), "already running") {
				writeAdminJSON(w, http.StatusConflict, map[string]string{"error": "fault already running"})
				return
			}
			writeAdminJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
			return
		}
		writeAdminJSON(w, http.StatusOK, fault.Status())
	case "stop":
		if r.Method != http.MethodPost {
			writeAdminJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "method not allowed"})
			return
		}
		if err := fault.Stop(); err != nil {
			writeAdminJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
			return
		}
		writeAdminJSON(w, http.StatusOK, fault.Status())
	default:
		writeAdminJSON(w, http.StatusNotFound, map[string]string{"error": "not found"})
	}
}

func (m *Manager) handleStatus(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeAdminJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "method not allowed"})
		return
	}
	m.mu.RLock()
	status := make(map[string]Status, len(m.faults))
	for id, fault := range m.faults {
		status[id] = fault.Status()
	}
	m.mu.RUnlock()
	writeAdminJSON(w, http.StatusOK, status)
}

func (m *Manager) handleRunSwitch(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		writeAdminJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "method not allowed"})
		return
	}
	var req struct {
		RunID string `json:"run_id"`
	}
	if err := decodeStrict(r, &req); err != nil || !safePart(req.RunID) || req.RunID == "none" {
		writeAdminJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid run_id"})
		return
	}
	m.switchMu.Lock()
	defer m.switchMu.Unlock()
	if m.switcher != nil {
		if err := m.switcher.SwitchRun(req.RunID); err != nil {
			writeAdminJSON(w, http.StatusInternalServerError, map[string]string{"error": "receipt log switch failed"})
			return
		}
	}
	if err := m.logger.SwitchRun(req.RunID); err != nil {
		writeAdminJSON(w, http.StatusInternalServerError, map[string]string{"error": "fault log switch failed"})
		return
	}
	m.runID = req.RunID
	writeAdminJSON(w, http.StatusOK, map[string]string{"run_id": req.RunID})
}

func (m *Manager) handleRunGet(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeAdminJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "method not allowed"})
		return
	}
	m.switchMu.Lock()
	runID := m.runID
	m.switchMu.Unlock()
	writeAdminJSON(w, http.StatusOK, map[string]string{"run_id": runID})
}

func (m *Manager) handleReceiptStatus(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeAdminJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "method not allowed"})
		return
	}
	if provider, ok := m.switcher.(ReceiptStatusProvider); ok {
		writeAdminJSON(w, http.StatusOK, provider.ReceiptStatus())
		return
	}
	writeAdminJSON(w, http.StatusOK, map[string]any{"dropped": 0, "error": "", "enabled": false})
}

// ListenLoopback opens only a 127.0.0.1 TCP listener.
func ListenLoopback(addr string, handler http.Handler) (*http.Server, net.Listener, error) {
	host, port, err := net.SplitHostPort(addr)
	if err != nil || host != "127.0.0.1" || port == "" {
		return nil, nil, errors.New("faultd admin listener must be 127.0.0.1:port")
	}
	l, err := net.Listen("tcp4", "127.0.0.1:"+port)
	if err != nil {
		return nil, nil, err
	}
	s := &http.Server{Handler: handler, ReadHeaderTimeout: 2 * time.Second}
	return s, l, nil
}
