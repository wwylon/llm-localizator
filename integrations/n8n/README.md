# n8n-nodes-llm-localizator

A community node for a **running, local** llm-localizator review server (`llm-localizator web`). It does not host
anything and sends nothing to a cloud service: the server listens on loopback, so n8n must run on the same machine
(or reach it through a tunnel you set up).

Operations: **Run Operation** (`POST /api/ops/<command>`, e.g. `status`, `validate`; a check that finds problems returns `ok: false` rather than failing the step),
**Push Strings**
(`POST /api/push-strings`: updates source and marks translations stale, never translates, ADR-40), **Get Bundle**
(`GET /api/bundle`). Credentials are the server's base URL (default `http://127.0.0.1:8770`) and the startup token the
server prints.

Install: n8n Settings, Community Nodes, `n8n-nodes-llm-localizator`. Build from source: `npm install && npm run build`.
Status: draft 0.1.0, not yet published to npm and not run inside n8n; the owner publishes it.
