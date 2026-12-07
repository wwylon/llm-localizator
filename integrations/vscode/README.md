# LLM Localizator for VS Code

Thin client for a **running, local** `llm-localizator web` server. Commands: Status, Validate Catalogues, Check Keys,
Open Review UI, Set Session Token. Results go to the "LLM Localizator" output channel. The token is kept in VS Code's
secret storage; the server is loopback-only, and nothing is sent anywhere else.

Build: `npm install && npm run compile`, then `npx @vscode/vsce package`. Status: draft 0.1.0, compiled but not run in
an Extension Development Host and not published to the Marketplace; the owner publishes it (needs a publisher account).
