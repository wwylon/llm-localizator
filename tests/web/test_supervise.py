"""Agent supervision: batches on Home, notes back to the agent, and the V52 approval gate."""

from __future__ import annotations

from pathlib import Path

import pytest


from llm_localizator.catalog.review_queue import AGENT_NOTE_REASON, agent_notes, open_review_queue
from llm_localizator.catalog.state import matches_status_filter
from llm_localizator.ops.agent_backlog import op_agent_backlog
from llm_localizator.ops.types import AgentBacklogRequest, ValidateRequest
from llm_localizator.ops.validate import op_validate
from llm_localizator.projects import load_config
from llm_localizator.web import build_state, save
from llm_localizator.web.supervise import agent_batches

from ..conftest import write_json

CONFIG = """
[project]
name = "demo"
data_home = "project"

[catalog]
path = "messages/{{locale}}/{{namespace}}.json"

[locales]
targets = ["pl"]

[state]
dir = "messages/.state"
{extra}
"""


def _app(tmp_path: Path, extra: str = ""):
    (tmp_path / ".llm-localize.toml").write_text(CONFIG.format(extra=extra), encoding="utf-8")
    write_json(tmp_path / "messages" / "en" / "app.json", {
        "greet": "Hello {name}", "bye": "Goodbye", "save": "Save", "open": "Open",
    })
    write_json(tmp_path / "messages" / "pl" / "app.json", {})
    return build_state(load_config(tmp_path / ".llm-localize.toml"))


@pytest.fixture
def app(tmp_path: Path):
    return _app(tmp_path)


def _agent_save(app, key: str, value: str):
    result = save(app, "pl", "app", key, value, provider="agent", model="claude-code")
    assert result["ok"] is True, result
    return result


def test_agent_edits_form_one_pending_batch(app) -> None:
    _agent_save(app, "greet", "Witaj {name}")
    _agent_save(app, "bye", "Do widzenia")
    save(app, "pl", "app", "save", "Zapisz")  # a person's edit is not agent work
    out = agent_batches(app, ["pl"])
    assert out["pendingBatches"] == 1
    batch = out["batches"][0]
    assert batch["locale"] == "pl"
    assert batch["total"] == 2
    assert {k["key"] for k in batch["keys"]} == {"greet", "bye"}
    assert sum(batch["risk"].values()) == 2


def _approve(app, key: str, who: str = "web") -> None:
    from llm_localizator.ops.verify import verify_translation

    assert verify_translation(
        app.cfg, locale="pl", namespace="app", key=key, verify=True, verified_by=who,
    )["ok"]


def test_agent_self_stamp_is_not_approval(app) -> None:
    from llm_localizator.catalog.state import awaiting_approval

    _agent_save(app, "greet", "Witaj {name}")
    entry = app.store.entry("pl", "app", "greet")
    assert entry["verified_by"] == entry["self_verified_by"]  # ADR-19 stamp stays
    assert awaiting_approval(entry)
    # Legacy entry without self_verified_by: the default agent stamp still is not approval.
    legacy = {k: v for k, v in entry.items() if k != "self_verified_by"}
    legacy["verified_by"] = "cursor-agent"
    assert awaiting_approval(legacy)
    assert not awaiting_approval(dict(legacy, verified_by="wojtek"))


def test_approved_keys_leave_the_batch(app) -> None:
    _agent_save(app, "greet", "Witaj {name}")
    _agent_save(app, "bye", "Do widzenia")
    _approve(app, "greet")
    fresh = build_state(app.cfg)
    out = agent_batches(fresh, ["pl"])
    assert out["batches"][0]["total"] == 1
    _approve(app, "bye")
    assert agent_batches(build_state(app.cfg), ["pl"])["batches"] == []


def test_a_person_overwriting_an_agent_edit_clears_it(app) -> None:
    _agent_save(app, "greet", "Witaj {name}")
    save(app, "pl", "app", "greet", "Cześć {name}")
    assert agent_batches(app, ["pl"])["pendingKeys"] == 0


def test_needs_review_filter() -> None:
    def match(status: str, verified: bool) -> bool:
        return matches_status_filter(
            "needs_review", status=status, provider=None, verified=verified,
            quality_score=None, threshold=0.7,
        )

    assert match("agent", False)
    assert match("machine", False)
    assert not match("agent", True)
    assert not match("human", False)
    assert not match("missing", False)


def test_notes_for_the_agent_reach_the_backlog(app) -> None:
    queue = open_review_queue(app.cfg)
    ticket = queue.enqueue(
        locale="pl", namespace="app", key="greet", reason=AGENT_NOTE_REASON,
        opened_by="wojtek", title="Use informal tone",
    )
    queue.add_comment("pl", ticket.id, "wojtek", "Polish UI uses ty, not Pan/Pani.")
    notes = agent_notes(app.cfg, ["pl"])
    assert [n["title"] for n in notes] == ["Use informal tone"]
    result = op_agent_backlog(app.cfg, AgentBacklogRequest(locales=["pl"], fmt="json"))
    assert result.data["notes"][0]["note"] == "Polish UI uses ty, not Pan/Pani."
    assert "Reviewer notes" in result.data["prompt"]
    # An ordinary review ticket is not a note for the agent.
    queue.enqueue(locale="pl", namespace="app", key="bye", reason="needs_context")
    assert len(agent_notes(app.cfg, ["pl"])) == 1


def test_v52_is_off_by_default(app) -> None:
    _agent_save(app, "greet", "Witaj {name}")
    result = op_validate(app.cfg, ValidateRequest(locales=["pl"]))
    assert "V52" not in {f["check"] for f in result.data["findings"]}


def test_v52_blocks_unapproved_agent_strings(tmp_path: Path) -> None:
    app = _app(tmp_path, '\n[review]\nrequire_approval_for = ["agent"]\n')
    _agent_save(app, "greet", "Witaj {name}")
    save(app, "pl", "app", "bye", "Do widzenia")  # human: never gated
    result = op_validate(app.cfg, ValidateRequest(locales=["pl"]))
    v52 = [f for f in result.data["findings"] if f["check"] == "V52"]
    assert [f["key"] for f in v52] == ["greet"]
    assert result.exit_code != 0
    _approve(app, "greet", who="wojtek")
    again = op_validate(app.cfg, ValidateRequest(locales=["pl"]))
    assert "V52" not in {f["check"] for f in again.data["findings"]}


def test_require_approval_for_rejects_unknown_status(tmp_path: Path) -> None:
    from llm_localizator.projects import ConfigError

    with pytest.raises(ConfigError):
        _app(tmp_path, '\n[review]\nrequire_approval_for = ["human"]\n')


def test_reject_restores_the_value_before_the_agent(app) -> None:
    from llm_localizator.web.supervise import reject_agent_edits

    save(app, "pl", "app", "bye", "Do zobaczenia")  # a person's value first
    _agent_save(app, "bye", "Do widzenia")
    _agent_save(app, "greet", "Witaj {name}")  # had no value before
    out = reject_agent_edits(app, "pl", [
        {"namespace": "app", "key": "bye"}, {"namespace": "app", "key": "greet"},
    ])
    assert (out["restored"], out["removed"]) == (1, 1)
    catalogue = app.catalog.load("pl", "app")
    assert catalogue["bye"] == "Do zobaczenia"
    assert catalogue.get("greet") in (None, "Hello {name}")  # untranslated again
    assert app.store.entry("pl", "app", "greet") is None
    assert agent_batches(build_state(app.cfg), ["pl"])["pendingKeys"] == 0


def test_reject_leaves_approved_keys_alone(app) -> None:
    from llm_localizator.web.supervise import reject_agent_edits

    _agent_save(app, "greet", "Witaj {name}")
    _approve(app, "greet", who="wojtek")
    out = reject_agent_edits(build_state(app.cfg), "pl", [{"namespace": "app", "key": "greet"}])
    assert out["skipped"] == 1
    assert app.catalog.load("pl", "app")["greet"] == "Witaj {name}"
