# llm-localizator

[English](README.md) · [Deutsch](README.de.md) · **Français** · [Polski](README.pl.md) · [العربية](README.ar.md)

> Version courte. La documentation complète se trouve dans le [README anglais](README.md) et dans [docs/](docs/).

**Votre application dans toutes les langues. Relue avant sa mise en ligne.**

llm-localizator trouve les textes d'interface que votre code a oublié de traduire, les traduit sur votre
propre GPU (ou avec Claude, GPT ou DeepSeek via votre propre clé) et bloque en CI les espaces réservés et
les pluriels cassés. Votre agent de code fait l'essentiel via MCP ; vous validez dans une interface de relecture locale.

```bash
pip install llm_localizator
llm-localizator init && llm-localizator translate --locales fr && llm-localizator web
```

Trois accès, les mêmes opérations derrière :

```text
CLI  llm-localizator agent-hardcoded   # lister le texte d'interface qui n'est jamais passé par t()
MCP  llm-localizator mcp               # les mêmes opérations comme outils pour Cursor ou Claude Code
Web  llm-localizator web               # interface de relecture sur http://127.0.0.1:8770, sans compte ni envoi
```

Vos catalogues, votre glossaire et vos notes de contexte restent dans votre dépôt. Avec des modèles locaux,
vos textes ne quittent jamais votre machine. Aucun frais par poste ou par mot. Licence : MIT.

Site : [llm-localizator.dev/fr/](https://llm-localizator.dev/fr/) · Paquet PyPI : `llm_localizator`
