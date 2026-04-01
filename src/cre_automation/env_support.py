"""Load local environment from the project root ``.env`` file.

Scripts and one-off tools call :func:`load_dotenv_from_project_root` so
``OPENROUTER_API_KEY`` and ``CRE_DB_PATH`` work without manual ``export``.
"""

from __future__ import annotations

import os
from pathlib import Path


def project_root() -> Path:
    """Repository root (directory that contains ``src/cre_automation``)."""
    return Path(__file__).resolve().parent.parent.parent


def load_dotenv_from_project_root() -> None:
    """Load ``.env`` from the repo root if ``python-dotenv`` is installed."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    path = project_root() / ".env"
    if path.is_file():
        load_dotenv(path)


def ensure_database_parent_dir(db_path: str) -> None:
    """Create the parent directory for a SQLite path (e.g. ``data/``)."""
    parent = os.path.dirname(os.path.abspath(db_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
