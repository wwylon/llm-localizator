# Editor, library and workflow integrations

## Framework presets

`llm-localizator init --framework <name>` sets a project up the way its i18n library expects, in one step:

| Preset | Message files | Code scanned | Translate helpers it knows |
|---|---|---|---|
| `next-intl` | `messages/{locale}/{namespace}.json` | `app`, `src`, `components` | `useTranslations`, `t()` |
| `react-i18next` | `public/locales/{locale}/{namespace}.json` | `src` | `t()`, `i18n.t()` |
| `vue-i18n` | `src/locales/{locale}.json` (nested keys) | `src` | `t()`, `$t()`, `tc()`, `$tc()` |
| `laravel` | `lang/{locale}/{namespace}.php` | `app`, `resources/views` | `__()`, `trans()`, `trans_choice()`, `@lang` |
| `wordpress` | `languages/{text-domain}-{locale}.po` | the theme or plugin folder | `__()`, `_e()`, `_x()`, `_n()`, `esc_html__()` and the other escaping helpers |
| `hugo` | `i18n/{locale}.toml` | `layouts`, `themes` | `{{ T "key" }}`, `{{ i18n "key" }}` |

```
llm-localizator init --framework laravel --targets pl,de
```

Text that already goes through one of those helpers is not reported as hardcoded. WordPress reads compiled files:
after translating, run `llm-localizator compile` (writes `.mo`, `.l10n.php` and the script JSON files). Small sample apps for every preset are in
`examples/frameworks/`. More libraries (Nuxt, Svelte, Angular, Lingui, Symfony, Jekyll, Ghost, Astro) are on
the [roadmap](https://llm-localizator.dev/roadmap/).

## Add-ons for your local server

Two small add-ons talk to your own `llm-localizator web` server. Both are drafts: they are built and tested
against the server, but not yet published to a store. Nothing leaves your computer: the server listens on the
loopback address (`127.0.0.1`).

Start the server and copy the session token it prints:

```
llm-localizator web --port 8770 --no-browser
```

### VS Code extension

Find texts that are written directly in your code, open each one in the editor, and check the rest of the
translation, without leaving VS Code. Source: `integrations/vscode/`. Install from the `.vsix` file:

```
code --install-extension llm-localizator-0.1.0.vsix
```

| Command | What it does |
|---|---|
| **Set Session Token** | Stores the token in VS Code's secret storage. |
| **Hardcoded Strings** | Lists hardcoded texts by file. Click a row to open the line. `Alt+F8` and `Shift+Alt+F8` go to the next and previous text. |
| **Status** / **Validate Catalogues** | Print coverage and validation problems in the output panel. |
| **Select Project** | Chooses the project. The extension first picks the project whose folder matches the open folder (`GET /api/projects` returns each project's `root`). |
| **Open Review UI** | Opens the review screen in your browser. |

When the open folder is not a project yet, the extension offers **Create a project from this folder**. It shows what
it found first (`POST /api/projects/add` without `confirm`) and writes only after you agree. A folder with no
message files is set up scan-only. Step-by-step instructions are in `integrations/vscode/README.md`.

### n8n community node

Runs operations from n8n workflows against the same server. Source: `integrations/n8n/`. n8n must run on the same
machine as the server, or reach it through a tunnel you set up.

| Operation | Endpoint | Notes |
|---|---|---|
| Run Operation | `POST /api/ops/<command>` | For example `status` or `validate`. A check that finds problems returns `ok: false` and does not fail the step. |
| Push Strings | `POST /api/push-strings` | Updates source text and marks translations stale. It never translates (ADR-40). |
| Get Bundle | `GET /api/bundle` | Reads the compiled bundle. |

Credentials are the server's base URL (default `http://127.0.0.1:8770`) and the startup token.

## Code Scanning (SARIF)

`validate`, `scan` and `agent-hardcoded` accept `--format sarif`. See [ci.md](ci.md#code-scanning-sarif).
