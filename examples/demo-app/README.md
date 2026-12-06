# demo-app

Minimal consumer used for install smoke, scanner demos, and the README GIF.

```text
examples/demo-app/
  .llm-localize.toml
  messages/en.json
  messages/pl.json
  src/App.tsx
```

## Quick loop

```text
llm-localizator demo          # status + agent-hardcoded + validate
llm-localizator demo --web --root .   # open the local review UI on this project
```

From the repo root (editable install), the same smoke path:

```text
.\.venv\Scripts\python.exe scripts/demo_app_smoke.py
```

Do not commit translation sweeps that need a live model into this tree without the user asking.
