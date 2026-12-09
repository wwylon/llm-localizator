"""GEN-11 refactors (P22-P24): behaviour pins for the new seams."""

from __future__ import annotations

from pathlib import Path

from llm_localizator import doctor


def test_a_crashing_doctor_check_does_not_end_the_report(monkeypatch) -> None:  # P23
    def boom(cfg, ctx):
        raise RuntimeError("broken")

    checks = tuple((n, False, boom) if n == "tqdaemon" else (n, c, f) for n, c, f in doctor.DOCTOR_CHECKS)
    monkeypatch.setattr(doctor, "DOCTOR_CHECKS", checks)
    rows = doctor.run_doctor(None, skip_ollama=True, web_port=1)
    names = [r.name for r in rows]
    crashed = [r for r in rows if r.name == "tqdaemon"]
    assert crashed and crashed[0].status == "fail" and "broken" in crashed[0].detail
    assert "package" in names  # checks before and after still ran


def test_ngram_index_matches_the_pairwise_scan() -> None:  # P25
    import random

    from llm_localizator.catalog.coherence_index import CoherenceIndex

    rng = random.Random(3)
    words = "save file open close delete account share project report draft".split()
    rows = [("app" if i % 3 else "admin", f"k{i}",
             " ".join(rng.choice(words) for _ in range(rng.randint(1, 5))),
             " ".join(rng.choice(words) for _ in range(rng.randint(1, 4)))) for i in range(150)]

    def run(force_linear: bool):
        index = CoherenceIndex()
        index.build(rows)
        if force_linear:
            index._postings, index._dense = {}, True
        fuzzy = [(a.key, b.key, round(s, 9)) for a, b, s in index.fuzzy_conflicts(min_overlap=0.6)]
        near = [[(h.key, round(h.score, 9)) for h in index.similar_sources(r[2], min_overlap=0.5, limit=8)]
                for r in rows[:40]]
        return fuzzy, near

    fast, slow = run(False), run(True)
    assert fast == slow and fast[0]


def test_json_items_stores_share_one_file_shape(tmp_path: Path) -> None:  # P24
    from llm_localizator.catalog.drafts import DraftStore
    from llm_localizator.catalog.scan_decisions import ScanDecisions

    drafts = DraftStore(tmp_path / "drafts.json")
    drafts.put("pl", "app", "k", text="x")
    assert drafts.get("pl:app.k")["text"] == "x"
    assert drafts.discard("pl:app.k") and not drafts.discard("pl:app.k")
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    assert ScanDecisions(tmp_path / "bad.json").items() == {}
