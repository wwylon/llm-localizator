# For people

Own the localization decisions; let the CLI (or your coding agent) do the
repetitive work.

**Packaged guide (always current):**

```bash
llm-localizator help human
```

Source: [`llm_localizator/help/human.md`](../llm_localizator/help/human.md).

## Ask your coding agent

You do not need to memorize the command list. After `pip install llm_localizator`,
ask the agent in your editor:

> Install llm-localizator for this project and follow `llm-localizator help agent`.
> Run `llm-localizator guide` and tell me the next step. Ask me before changing
> files, installing runtimes, starting servers, or using a cloud engine.

That points the agent at the agent guide (not this page). You stay in charge of
languages, glossary, approach, and review.

## What this guide covers

- choosing how to localize (local, cloud, agent, human, hybrid);
- the decisions only a person makes;
- the workflow as commands;
- how to read `check-keys`, `validate` and QA crawl reports;
- screenshots per string and translations that do not fit (Runs → Screenshots, `capture-screens`);
- what to run in CI;
- known traps.

## Related

| Audience | Entry |
|----------|--------|
| You (this page) | `llm-localizator help human` |
| Coding agents | [For agents](agents.md) · `llm-localizator help agent` |
| First install | [Getting started](getting-started.md) · `llm-localizator demo` |
| CI / pre-commit | [CI](ci.md) |
| Machine contract (JSON, exit codes) | [Agent contract](agent-contract.md) |
