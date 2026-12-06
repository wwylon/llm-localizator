"""Writes to a flat catalogue (single namespace "") pass the scope check; others still need a namespace."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from llm_localizator.web.server_logic import ScopeError, _validate_scope


def _state(namespaces: list[str]) -> SimpleNamespace:
    return SimpleNamespace(cfg=SimpleNamespace(targets=["pl"]), namespaces=lambda: namespaces)


def test_flat_catalogue_accepts_empty_namespace_for_writes() -> None:
    _validate_scope(_state([""]), "pl", "", write=True)


def test_namespaced_catalogue_still_requires_a_namespace() -> None:
    with pytest.raises(ScopeError, match="namespace is required"):
        _validate_scope(_state(["app", "help"]), "pl", "", write=True)
    _validate_scope(_state(["app"]), "pl", "", write=True, allow_empty_namespace=True)
    _validate_scope(_state(["app"]), "pl", "app", write=True)
