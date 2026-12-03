{{/* Labels every object carries (P-M1.3 step 5). */}}
{{- define "graybench.labels" -}}
app.kubernetes.io/part-of: graybench
app.kubernetes.io/managed-by: graybench
{{- end -}}

{{/* Profile guard: only "testbed" exists so far; "product" comes with P-M7.5 and never holds svc, faultd, loadgen or
Postgres. */}}
{{- define "graybench.testbed" -}}
{{- if eq .Values.profile "testbed" -}}
true
{{- else if eq .Values.profile "product" -}}
{{- fail "profile=product is not implemented (P-M7.5); it must never contain svc, faultd, loadgen or Postgres" -}}
{{- else -}}
{{- fail (printf "profile=%q: want testbed (use -f values-testbed.yaml)" .Values.profile) -}}
{{- end -}}
{{- end -}}

{{/* Requests = limits (QoS Guaranteed). Argument: a map with cpu and memory. */}}
{{- define "graybench.resources" -}}
requests: {cpu: {{ .cpu | quote }}, memory: {{ .memory | quote }}}
limits: {cpu: {{ .cpu | quote }}, memory: {{ .memory | quote }}}
{{- end -}}

{{- define "graybench.containerSecurity" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities: {drop: [ALL]}
{{- end -}}
