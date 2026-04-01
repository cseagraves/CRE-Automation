"""Tests for env_support helpers."""

from pathlib import Path

import pytest

from cre_automation.env_support import (
    ensure_database_parent_dir,
    project_root,
)


def test_project_root_contains_src_package() -> None:
    root = project_root()
    assert (root / "src" / "cre_automation").is_dir()


def test_ensure_database_parent_dir_creates_nested_path(tmp_path: Path) -> None:
    db = tmp_path / "nested" / "db" / "app.db"
    ensure_database_parent_dir(str(db))
    assert db.parent.is_dir()
