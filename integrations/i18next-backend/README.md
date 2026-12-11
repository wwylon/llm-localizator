# @llm-localizator/i18next-backend

An i18next backend. In development it loads translations from the route that
[`@llm-localizator/vite`](../vite/README.md) serves, so edits you make in the local review UI show up live. In
production it loads your static message files.

```js
import i18next from 'i18next';
import LlmBackend from '@llm-localizator/i18next-backend';

i18next.use(LlmBackend).init({
  lng: 'de',
  ns: ['common'],
  backend: { dev: import.meta.env.DEV },
});

// Reload strings when a translation changes (Vite HMR event from the plugin):
import.meta.hot?.on('llm-localizator:update', ({ locale, namespace }) =>
  i18next.reloadResources([locale], namespace ? [namespace] : undefined));
```

Options:

| Option | Default | Meaning |
|---|---|---|
| `dev` | `false` | Load from the dev-server route |
| `devPath` | `/__llm-localizator/bundle/{{lng}}/{{ns}}` | Dev route |
| `loadPath` | `/locales/{{lng}}/{{ns}}.json` | Production files |
| `singleFileNamespace` | `translation` | The namespace that means "one file per locale" |
| `fetch` | global `fetch` | For tests or server-side rendering |

A 404 is reported without retry; a 5xx or a network error asks i18next to retry.

Build and test: `npm install && npm test`.

Status: 0.1.0, on npm (`npm install @llm-localizator/i18next-backend`). It builds, its unit tests pass, and it ran once in a real Vite 7 + React app with the
Vite plugin (live load and reload on change). 
