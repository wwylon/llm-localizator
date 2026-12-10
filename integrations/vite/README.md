# @llm-localizator/vite

A Vite dev plugin for a **running, local** llm-localizator review server (`llm-localizator web`). It works for
Vue, Svelte, Astro and React apps built with Vite. It sends nothing to a cloud service.

In `vite dev` it:

- serves `/__llm-localizator/bundle/<locale>/<namespace>` by asking the local server's `GET /api/bundle`. The
  server allows no cross-origin calls, so the browser asks the Vite dev server and the dev server asks the
  local server.
- checks every 3 seconds whether a translation changed, and then sends the HMR event `llm-localizator:update`
  with `{ locale, namespace }`, so the page can reload its strings.
- optionally pushes your source message file to `POST /api/push-strings` when you save it (`pushSource`). This
  needs the server's session token in the `LLM_LOCALIZATOR_TOKEN` environment variable. The token stays on your
  machine and is never sent to the browser.

In `vite build` it does nothing. Production uses the static message files.

```js
// vite.config.js
import llmLocalizator from '@llm-localizator/vite';

export default {
  plugins: [
    llmLocalizator({
      project: 'my-app',          // name in `llm-localizator web`
      locales: ['de', 'fr'],
      namespaces: ['common'],     // [''] for one file per locale
      // pushSource: { file: 'public/locales/en/common.json', namespace: 'common' },
    }),
  ],
};
```

Options: `project`, `locales`, `namespaces` (default `['']`), `baseUrl` (default `http://127.0.0.1:8770`; only
loopback addresses are accepted), `route`, `pollMs` (0 turns polling off), `pushSource`.

Use it with [`@llm-localizator/i18next-backend`](../i18next-backend/README.md), or load the route yourself.

Build and test: `npm install && npm test`.

Status: draft 0.1.0. It builds, its unit tests pass, and it ran once in a real Vite 7 app (React + i18next):
translations loaded through the plugin, a changed translation showed without a page reload, and `pushSource` sent
the source file on save (the token is in the server's `web.token` file). Not published to npm; the owner publishes it.
