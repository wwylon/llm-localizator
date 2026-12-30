"""V43: prompt notes, message keys, invented braces and loops in a translation (ADR-204, bridge 2026-12-23)."""

from __future__ import annotations

import pytest

from llm_localizator.core.copied_notes import check_copied_notes, check_loop, strip_copied_notes
from llm_localizator.core.normalize import normalize_candidate
from llm_localizator.core.validate import classify_failure, validate_translation

JUNK = [
    ("Which card would you play?", "Quelle carte vas-tu jouer ? [clé: learn.mistakePickCard]", "fr"),
    ("Frequently asked questions", "Questions fréquemment posées [clé\u00a0: help.faqTitle]", "fr"),
    ("Start team match", "[rôle: titre]", "fr"),
    ("Create and get invite link", "สร้างและรับลิงก์เชิญ  [ตัวอย่าง: สร้างและรับลิงก์เชิญ", "th"),
    ("Terms of Service", "Warunki korzystania [tytuł]", "pl"),
    ("Go to lobby", "Ga naar de lobby [max 15 chars]", "nl"),
    ("Create Correspondence Game", "Korrespondenzspiel erstellen (correspondence.newTitle)", "de"),
    ("You levelled up!", "Vous avez gagné un niveau ! « core.xpLevelUp »", "fr"),
    ("Alert favorites", "settings.alertFavorites", "ar"),
    ("Oldest pending job (s)", "Najstarsze {admin.oldestPendingJobAge} oczekujące zadania", "pl"),
    ("Showing puzzles for skill: {motif}.", "Pokaż zagadki dla umiejętności: {motif}.  (klucz: puzzles.motifFilter)", "pl"),
    ("Reduced motion", "settings.reducedMotion = 'الحركة المقللة'", "ar"),
    ("Slot", "{رقم المكان}", "ar"),
    ("Your auction vs a full robot-only auction on the same deal.",
     "당신의 경매 " + "오판을 사용하는 것과 같은 " * 6, "ko"),
]

GOOD = [
    ("Save [draft]", "Zapisz [szkic]", "pl"),
    ("Press [Enter]", "Naciśnij [Enter]", "pl"),
    ("Save", "[Šåṽé one]", "en-XX"),
    ("Save", "[xx] Save", "pl"),
    ("See example.org for help", "Pomoc: (example.org)", "pl"),
    ("Set (app.name) first", "Najpierw ustaw (app.name)", "pl"),
    ("For example, cards", "Karten (z.B. Asse)", "de"),
    ("Hello {name}", "Cześć {name}", "pl"),
    ("no no no no no no no no", "nie nie nie nie nie nie nie nie", "pl"),
    ("Pass", "Pas", "pl"),
    ("Chess.com", "Чесс.ком", "ru"),
]


@pytest.mark.parametrize(("source", "text", "locale"), JUNK)
def test_junk_is_rejected_as_v43(source: str, text: str, locale: str) -> None:
    assert check_copied_notes(source, text) or check_loop(source, text)
    ok, reason = validate_translation(source, text, locale, {})
    assert not ok
    assert classify_failure(reason) in {"V43", "V46"}  # a short label that balloons may be caught as a leak first


@pytest.mark.parametrize(("source", "text", "locale"), GOOD)
def test_good_text_passes(source: str, text: str, locale: str) -> None:
    assert check_copied_notes(source, text) is None
    assert check_loop(source, text) is None


def test_a_labelled_note_at_the_end_is_cut_from_a_fresh_answer() -> None:
    text, steps = normalize_candidate("Expect", "Attendu [clé: verify.expect] [rôle: titre]", "fr")
    assert text == "Attendu"
    assert "copied_notes" in steps


@pytest.mark.parametrize("text", ["[rôle: titre]", "Attendu [titre]", "Attendu [clé: x] encore", "Attendu [clé: verify"])
def test_anything_less_clear_is_not_cut(text: str) -> None:
    assert strip_copied_notes("Expect", text) == text


def test_brackets_in_the_source_are_left_alone() -> None:
    assert strip_copied_notes("Save [note: draft]", "Zapisz [uwaga: szkic]") == "Zapisz [uwaga: szkic]"


@pytest.mark.parametrize("text", ["불可达", "당신의 손牌", "친구들们"])
def test_chinese_in_korean_is_rejected(text: str) -> None:
    ok, reason = validate_translation("Unreachable", text, "ko", {})
    assert not ok
    assert classify_failure(reason) == "V53"


def test_korean_and_japanese_text_still_pass() -> None:
    assert validate_translation("Unreachable", "연결할 수 없음", "ko", {})[0]
    assert validate_translation("Unreachable", "接続できません", "ja", {})[0]
    assert validate_translation("The word 漢字", "한자 漢字", "ko", {})[0]
