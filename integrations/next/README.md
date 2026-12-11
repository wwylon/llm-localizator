# @llm-localizator/next

A message loader for [next-intl](https://next-intl.dev). While you develop, it reads translations from your
local `llm-localizator web` server, so a string you edit in the review UI shows on the next page load. In
production, or when the server isn't running, it returns your static message files.

next-intl loads messages on the server, so the browser never talks to llm-localizator.

```ts
// i18n/request.ts
import { getRequestConfig } from 'next-intl/server';
import { loadMessages } from '@llm-localizator/next';

export default getRequestConfig(async ({ requestLocale }) => {
  const locale = (await requestLocale) ?? 'en';
  return {
    locale,
    messages: await loadMessages(locale, {
      project: 'my-app',   // name in `llm-localizator web`
      fallback: async () => (await import(`../messages/${locale}.json`)).default,
    }),
  };
});
```

Options: `project`, `fallback` (your static messages), `baseUrl` (default `http://127.0.0.1:8770`; only
loopback addresses are accepted), `dev` (default: `NODE_ENV === 'development'`), `timeoutMs` (default 1500).
Keys the server doesn't have yet come from `fallback`. One file per namespace (`messages/{locale}/{ns}.json`)
becomes next-intl namespaces.

Build and test: `npm install && npm test`.

Status: 0.1.0, on npm (`npm install @llm-localizator/next`). It builds and its unit tests pass. It ran in a real Next.js 15 + next-intl 4 app
(2026-12-10): server texts won, missing keys came from the static file, an edit showed on the next page load,
and with the server stopped the page used the static files. 