"""Store listing text present in the source locale but missing in other locales (M6, B22)."""

from __future__ import annotations

from pathlib import Path

from llm_localizator.catalog.store_metadata import store_metadata_gaps


def _write(path: Path, text: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_changelogs_only_in_english_are_reported(tmp_path: Path) -> None:
    meta = tmp_path / "fastlane" / "metadata" / "android"
    for loc in ("en-US", "cs-CZ", "ro", "ru-RU"):
        _write(meta / loc / "full_description.txt")
        _write(meta / loc / "short_description.txt")
    _write(meta / "en-US" / "changelogs" / "14.txt", "Added language filter")
    _write(meta / "en-US" / "images" / "icon.png")
    gaps = store_metadata_gaps(tmp_path, "en")
    assert len(gaps) == 1
    gap = gaps[0]
    assert gap.folder == "fastlane/metadata/android" and gap.source == "en-US"
    assert gap.missing == {"changelogs/14.txt": ["cs-CZ", "ro", "ru-RU"]}


def test_fully_translated_listing_is_quiet(tmp_path: Path) -> None:
    meta = tmp_path / "fastlane" / "metadata"
    for loc in ("en-US", "de-DE"):
        _write(meta / loc / "description.txt")
    assert store_metadata_gaps(tmp_path, "en") == []


def test_overlong_listing_text_is_reported(tmp_path: Path) -> None:
    from llm_localizator.catalog.store_metadata import store_metadata_overruns

    android = tmp_path / "fastlane" / "metadata" / "android"
    _write(android / "en-US" / "title.txt", "Short title\n")
    _write(android / "de-DE" / "title.txt", "T" * 31 + "\n")
    _write(android / "de-DE" / "changelogs" / "7.txt", "c" * 501)
    ios = tmp_path / "fastlane" / "metadata" / "fr-FR"
    _write(ios / "subtitle.txt", "s" * 30)
    _write(ios / "keywords.txt", "k" * 101)
    found = {(o.file, o.limit, o.length) for o in store_metadata_overruns(tmp_path)}
    assert found == {
        ("fastlane/metadata/android/de-DE/title.txt", 30, 31),
        ("fastlane/metadata/android/de-DE/changelogs/7.txt", 500, 501),
        ("fastlane/metadata/fr-FR/keywords.txt", 100, 101),
    }


def test_no_fastlane_folder(tmp_path: Path) -> None:
    _write(tmp_path / "src" / "app.py")
    assert store_metadata_gaps(tmp_path, "en") == []


def test_expect_locales_reports_absent_folders(tmp_path: Path) -> None:
    meta = tmp_path / "fastlane" / "metadata" / "android"
    for loc in ("en-US", "de-DE"):
        _write(meta / loc / "full_description.txt")
    gaps = store_metadata_gaps(tmp_path, "en", expect_locales=["de", "pl", "fr"])
    assert len(gaps) == 1
    assert gaps[0].absent_locales == ["pl", "fr"]
    assert gaps[0].missing == {}
