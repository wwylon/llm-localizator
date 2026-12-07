"""``init`` names the i18n framework from manifests (GAM-10 P21)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from llm_localizator.projects.init_layout import detect_framework


def _package(root: Path, **deps: str) -> None:
    (root / "package.json").write_text(json.dumps({"dependencies": deps}), encoding="utf-8")


@pytest.mark.parametrize("deps, expected", [
    ({"next": "15", "next-intl": "4"}, "next-intl"),
    ({"react-i18next": "15", "i18next": "24"}, "react-i18next"),
    ({"vue-i18n": "10"}, "vue-i18n"),
    ({"react-intl": "7"}, "FormatJS (react-intl)"),
    ({"i18next": "24"}, "i18next"),
    ({"left-pad": "1"}, None),
])
def test_package_json(tmp_path: Path, deps: dict, expected: str | None) -> None:
    _package(tmp_path, **deps)
    assert detect_framework(tmp_path) == expected


def test_flutter_android_and_apple(tmp_path: Path) -> None:
    flutter = tmp_path / "flutter"
    flutter.mkdir()
    (flutter / "pubspec.yaml").write_text("dependencies:\n  flutter:\n    sdk: flutter\n  intl: ^0.19.0\n", encoding="utf-8")
    assert detect_framework(flutter) == "Flutter intl"

    android = tmp_path / "android"
    (android / "app/src/main/res/values").mkdir(parents=True)
    (android / "app/src/main/res/values/strings.xml").write_text("<resources/>", encoding="utf-8")
    assert detect_framework(android) == "Android resources"

    apple = tmp_path / "apple"
    (apple / "App").mkdir(parents=True)
    (apple / "App" / "Localizable.xcstrings").write_text("{}", encoding="utf-8")
    assert detect_framework(apple) == "Xcode String Catalog"


def test_unreadable_manifest_is_not_a_crash(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{not json", encoding="utf-8")
    assert detect_framework(tmp_path) is None
