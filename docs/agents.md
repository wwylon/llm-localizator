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
