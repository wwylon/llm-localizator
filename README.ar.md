<div dir="rtl">

# llm-localizator

[English](README.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Polski](README.pl.md) · **العربية**

> نسخة مختصرة. التوثيق الكامل موجود في [ملف README الإنجليزي](README.md) وفي مجلد [docs/](docs/).

**تطبيقك بكل اللغات، ومراجَع قبل الإصدار.**

يعثر llm-localizator على نصوص الواجهة التي نسي الكود ترجمتها، ويترجمها على معالج الرسوميات (GPU) الخاص بك
(أو عبر Claude أو GPT أو DeepSeek بمفتاحك الخاص)، ويمنع في CI العناصر النائبة وصيغ الجمع المعطوبة.
يتولى وكيل البرمجة معظم العمل عبر MCP، وأنت توافق في واجهة مراجعة محلية.

</div>

```bash
pip install llm_localizator
llm-localizator init && llm-localizator translate --locales ar && llm-localizator web
```

<div dir="rtl">

ثلاث طرق، والعمليات نفسها خلفها:

</div>

```text
CLI  llm-localizator agent-hardcoded   # list UI text that never went through t()
MCP  llm-localizator mcp               # the same operations as tools for Cursor or Claude Code
Web  llm-localizator web               # review UI on http://127.0.0.1:8770, no account, no upload
```

<div dir="rtl">

تبقى ملفات الترجمة والمسرد وملاحظات السياق في مستودعك. مع النماذج المحلية لا تغادر نصوصك جهازك أبدًا.
لا رسوم لكل مستخدم أو لكل كلمة. الترخيص: MIT.

الموقع: [llm-localizator.dev/ar/](https://llm-localizator.dev/ar/) · الحزمة على PyPI: `llm_localizator`

</div>
