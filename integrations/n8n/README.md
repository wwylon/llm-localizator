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
**n8n in Docker:** the server accepts only requests addressed to `127.0.0.1` / `localhost` (DNS-rebinding guard), so
`http://host.docker.internal:8770` answers 403 "host not allowed". Use host networking where Docker supports it, or a
small port forward inside the container from `127.0.0.1:8770` to `host.docker.internal:8770`, and keep the Base URL
`http://127.0.0.1:8770`. The token changes when the server restarts: update the credential then.

For a catalogue with one file per language (`messages/{locale}.json`), leave **Namespace** empty.

Status: 0.1.0, tested in n8n 3.5.6 (all three operations, 2026-12-11); not yet on npm, the owner publishes it.
