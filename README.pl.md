# llm-localizator

[English](README.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · **Polski** · [العربية](README.ar.md)

> Wersja skrócona. Pełna dokumentacja jest w [angielskim README](README.md) i w [docs/](docs/).

**Twoja aplikacja w każdym języku. Sprawdzona przed wydaniem.**

llm-localizator znajduje teksty interfejsu, których twój kod zapomniał przetłumaczyć, tłumaczy je na twoim
własnym GPU (albo przez Claude, GPT lub DeepSeek na twoim kluczu) i blokuje w CI zepsute placeholdery
i formy liczby mnogiej. Twój agent kodujący robi większość pracy przez MCP; ty zatwierdzasz w lokalnym panelu przeglądu.

```bash
pip install llm_localizator
llm-localizator init && llm-localizator translate --locales pl && llm-localizator web
```

Trzy drogi, te same operacje pod spodem:

```text
CLI  llm-localizator agent-hardcoded   # lista tekstów UI, które nigdy nie przeszły przez t()
MCP  llm-localizator mcp               # te same operacje jako narzędzia dla Cursor lub Claude Code
Web  llm-localizator web               # panel przeglądu na http://127.0.0.1:8770, bez konta i bez wysyłania
```

Twoje katalogi, glosariusz i notatki kontekstowe zostają w twoim repozytorium. Z modelami lokalnymi teksty
nigdy nie opuszczają twojego komputera. Bez opłat za stanowisko ani za słowo. Licencja: MIT.

Strona: [llm-localizator.dev/pl/](https://llm-localizator.dev/pl/) · Pakiet na PyPI: `llm_localizator`
