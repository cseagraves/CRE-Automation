"""Exercise demo helper scripts under pytest (no network when API key is suppressed)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_script_module(name: str, relative_path: str):
    path = _REPO_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def seed_demo_mod():
    return _load_script_module("seed_demo_under_test", "scripts/seed_demo.py")


@pytest.fixture
def demo_check_mod():
    return _load_script_module("demo_check_under_test", "scripts/demo_check.py")


def test_seed_demo_seed_creates_multiple_contacts(seed_demo_mod, monkeypatch, tmp_path):
    from cre_automation.models import Contact, init_db

    db_file = tmp_path / "seed_test.db"
    monkeypatch.setenv("CRE_DB_PATH", str(db_file))
    session = init_db(str(db_file))
    try:
        assert session.query(Contact).count() == 0
        seed_demo_mod.seed(session)
        assert session.query(Contact).count() >= 3
    finally:
        session.close()


def test_demo_check_main_succeeds_with_db_and_no_llm_key(
    demo_check_mod, monkeypatch, tmp_path
):
    from cre_automation.models import Contact, ContactType, init_db

    db_file = tmp_path / "demo_check_test.db"
    monkeypatch.setenv("CRE_DB_PATH", str(db_file))
    session = init_db(str(db_file))
    try:
        session.add(
            Contact(
                first_name="Test",
                last_name="User",
                contact_type=ContactType.OWNER.value,
                email="test@example.com",
            )
        )
        session.commit()
    finally:
        session.close()

    monkeypatch.setattr(demo_check_mod, "get_llm_api_key", lambda: None)
    assert demo_check_mod.main() == 0
