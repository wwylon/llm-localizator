# llm-localizator/laravel (draft)

Artisan commands that run [llm-localizator](https://github.com/wwylon/llm-localizator) in your Laravel app. They
call the `llm-localizator` command on the same machine; nothing goes to a cloud service unless you configured a
cloud engine yourself.

```
composer require --dev llm-localizator/laravel
pipx install llm_localizator
php artisan llm init --framework laravel --targets pl,de
```

| Command | What it does |
|---|---|
| `php artisan llm:status [--json]` | Coverage of `lang/` per language |
| `php artisan llm:validate [--locale=pl] [--unused]` | Broken placeholders, plural forms, markup; `--unused` lists keys no code uses |
| `php artisan llm:translate [--locale=pl] [--dry-run]` | Translates missing and changed strings with the configured model |
| `php artisan llm <args>` | Any other llm-localizator command, e.g. `php artisan llm web` |

Config (`php artisan vendor:publish --tag=llm-localizator-config`): `binary` (`LLM_LOCALIZATOR_BIN`) and
`timeout` (`LLM_LOCALIZATOR_TIMEOUT`, seconds).

The preset reads `lang/{locale}/{file}.php`. `lang/{locale}.json` files (sentence keys) need a second project
for now.

## Which setups work

The commands run where `php artisan` runs. That works with Herd, Valet, Laragon or `php artisan serve`. With
Sail or another Docker setup, llm-localizator must be installed inside the container, and a local model
(Ollama) must be reachable from it. That setup is not covered here.

## Status

Draft 0.1.0: **tested once in a real Laravel 13 app** (2026-12-10, in Docker): Composer installs it, the commands
register on their own, and `llm:status` and `llm:validate` ran the real CLI on `lang/`. Supports Laravel 10 to 13. On Packagist: `composer require llm-localizator/laravel` (source: github.com/wwylon/llm-localizator-laravel).

Made by [wwylon.com](https://wwylon.com).
