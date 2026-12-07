# For agents

Rules and recipes for AI coding agents. **Do not invent a parallel workflow** —
print the packaged guide and follow it.

**Packaged guide (always current):**

```bash
llm-localizator help agent
llm-localizator help agent --print-steps   # short ordered checklist only
```

Source: [`llm_localizator/help/agent.md`](../llm_localizator/help/agent.md).

MCP clients read the resource `llm-localizator://help/agent`. Tools such as
`check_keys`, `hardcoded_status`, `list_approaches`, `localization_status`,
`validate_catalogue` and `agent_backlog` wrap the same commands.

`validate_catalogue` returns findings in pages so a large catalogue never fills your context:
the default page is 100 findings (maximum 500); pass the reply's `nextCursor` back as `cursor`.
Narrow it with `severity` (`error` or `warning`) and `checks` (for example `V02,V47`).
Every finding has a `repair` object (`action`: `retranslate`, `edit`, `source` or `prune`, plus a
short `hint`) when generic advice exists; the finding's `message` names the specifics, so an agent
can fix a broken translation in one turn (`set`, or `translate --force --keys ...`).

`await_human_approval` (ADR-175) waits, at most 120 seconds per call, until a person has approved your strings in the
review UI. It returns `approved`, `pending` (call again to keep waiting) or `not_gated` (the project has no
`[review] require_approval_for`). It only reads.

Saving over the web API (`POST /api/save`) accepts `expectedValue`, the value you last read. If the stored value is
different now, nothing is written and the reply is HTTP 409 with `conflict` and the `current` value.

## What humans should paste to you

If the project owner has not given a brief yet, ask them to confirm this (or wait
for it):

> Install llm-localizator for this project and follow `llm-localizator help agent`.
> Run `llm-localizator guide` and tell me the next step. Ask me before changing
> files, installing runtimes, starting servers, or using a cloud engine.

## Task skills (optional)

With the owner's yes, `llm-localizator skill install <project>` writes short
Claude skills under `.claude/skills/` (ADR-162). `skill check` reports drift.

| Skill | Use when |
|---|---|
| `llm-localizator` | Always: hard rules (ask-first, stamps, cost) and which task skill to use |
| `l10n-wire-strings` | UI text was added or changed: find hardcoded strings, wire keys, `check-keys` |
| `l10n-add-language` | A new language, or filling gaps: approach, dry run and cost first, then translate |
| `l10n-review` | Translations need a human check: `review-risk`, `set --by human`, `glossary-learn` |
| `l10n-release` | Before shipping: read-only checks and a go / no-go summary |

Each skill is under 60 lines and points at `help agent` instead of copying it.
Sources: [`llm_localizator/help/skills/`](../llm_localizator/help/skills/).

## What the agent guide covers

- hard rules, including when to ask before touching a consumer repository;
- approaches (`llm-localizator approach`);
- wiring UI text and what stays literal;
- the hardcoded-text loop with exit codes;
- translation checks;
- fixing one string with the right provenance stamps.

## Scoped scans and the demo

On a dirty git tree or pull request, prefer scoped reads (no LLM):

```bash
llm-localizator agent-hardcoded --changed-only
llm-localizator validate --changed-only
```

Without a consumer project yet: `llm-localizator demo` (smoke) or `demo --web`.
CI Action and pre-commit: [ci.md](ci.md).

## Machine reference

- JSON envelope, `schema_version`, safe vs ask-first commands: [agent-contract.md](agent-contract.md)
- Failures by message: [troubleshooting.md](troubleshooting.md)
- Exit codes: [exit-codes.md](exit-codes.md)

People use [For people](operator-guide.md) · `llm-localizator help human`.
