"""The editor is split into several scripts; source checks read them together."""

from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "llm_localizator" / "web" / "static"
EDITOR_FILES = (
    "editor-state.js", "editor-toolbar.js", "editor-bulk.js", "editor-pane.js", "editor-memory-history.js", "editor-documents.js", "editor-screens.js",
    "editor.js",
)


def editor_source() -> str:
    return "\n".join((STATIC / name).read_text(encoding="utf-8") for name in EDITOR_FILES)
