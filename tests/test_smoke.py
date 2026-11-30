"""
Smoke test: verifies that all required libraries import successfully
and that the project structure is intact.
"""

import sys
import importlib
from pathlib import Path


def test_python_version():
    """Python 3.11+ is required."""
    assert sys.version_info >= (3, 11), (
        f"Python 3.11+ required, got {sys.version}"
    )


def test_required_imports():
    """All required third-party packages must be importable."""
    required = [
        "pandas",
        "numpy",
        "sqlalchemy",
        "streamlit",
        "plotly",
        "pytest",
        "openpyxl",
    ]
    failures = []
    for pkg in required:
        try:
            importlib.import_module(pkg)
        except ImportError as exc:
            failures.append(f"{pkg}: {exc}")

    assert not failures, (
        "Failed to import:\n" + "\n".join(failures)
    )


def test_project_structure():
    """Key directories and files exist."""
    project_root = Path(__file__).resolve().parent.parent

    expected_dirs = [
        "data/raw",
        "data/processed",
        "data/quarantine",
        "database",
        "src",
        "dashboard",
        "dashboard/components",
        "dashboard/pages",
        "tests",
        "docs",
        "exports",
    ]

    expected_files = [
        "requirements.txt",
        "README.md",
        ".gitignore",
        "src/__init__.py",
        "src/config.py",
        "dashboard/__init__.py",
        "dashboard/components/__init__.py",
    ]

    missing_dirs = [d for d in expected_dirs if not (project_root / d).is_dir()]
    missing_files = [f for f in expected_files if not (project_root / f).is_file()]

    issues = []
    if missing_dirs:
        issues.append("Missing directories: " + ", ".join(missing_dirs))
    if missing_files:
        issues.append("Missing files: " + ", ".join(missing_files))

    assert not issues, "\n".join(issues)


def test_config_imports():
    """src.config imports without errors and has key attributes."""
    # Ensure src is importable from the project root
    project_root = Path(__file__).resolve().parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    from src.config import (
        PROJECT_ROOT,
        DATA_RAW_DIR,
        DATA_PROCESSED_DIR,
        DATA_QUARANTINE_DIR,
        DATABASE_PATH,
        RANDOM_SEED,
        STOCK_COVER_CRITICAL_THRESHOLD,
        STOCK_COVER_WARNING_THRESHOLD,
        REPORTING_DATE,
    )

    assert PROJECT_ROOT.is_dir()
    assert RANDOM_SEED == 42
    assert STOCK_COVER_CRITICAL_THRESHOLD < STOCK_COVER_WARNING_THRESHOLD


if __name__ == "__main__":
    import pytest as _pytest
    _pytest.main([__file__, "-v"])
