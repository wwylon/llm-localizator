# llm-localizator

[English](README.md) · **Deutsch** · [Français](README.fr.md) · [Polski](README.pl.md) · [العربية](README.ar.md)

> Kurzfassung. Die vollständige Dokumentation steht im [englischen README](README.md) und unter [docs/](docs/).

**Deine App in jeder Sprache. Geprüft, bevor sie ausgeliefert wird.**

llm-localizator findet UI-Texte, die dein Code nicht übersetzt, übersetzt sie auf deiner eigenen GPU
(oder mit Claude, GPT oder DeepSeek über deinen eigenen Schlüssel) und blockiert kaputte Platzhalter und
Plurale in der CI. Dein Coding-Agent erledigt den Großteil über MCP; du gibst in einer lokalen Prüfoberfläche frei.

```bash
pip install llm_localizator
llm-localizator init && llm-localizator translate --locales de && llm-localizator web
```

Drei Wege, dieselben Operationen dahinter:

```text
CLI  llm-localizator agent-hardcoded   # UI-Text auflisten, der nie durch t() ging
MCP  llm-localizator mcp               # dieselben Operationen als Tools für Cursor oder Claude Code
Web  llm-localizator web               # Prüfoberfläche auf http://127.0.0.1:8770, kein Konto, kein Upload
```

Deine Kataloge, dein Glossar und deine Kontextnotizen bleiben in deinem Repository. Mit lokalen Modellen
verlassen deine Texte nie deinen Rechner. Keine Gebühren pro Platz oder pro Wort. Lizenz: MIT.

Website: [llm-localizator.dev/de/](https://llm-localizator.dev/de/) · Paket auf PyPI: `llm_localizator`
