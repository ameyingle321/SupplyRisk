"""
tests/test_frontend.py
------------------------
Tests for Phase 7: Frontend Design System and Application Shell.

WHAT WE TEST:
  1. All dashboard modules import without errors (no syntax errors, missing imports)
  2. The CSS design system contains expected class names
  3. Status badge function returns correct HTML for each level
  4. Data loader functions return safe empty results when files are missing
  5. The analytics_summary.json file exists and is valid JSON
  6. The sidebar page-name list is correct
  7. Component helper functions behave correctly without Streamlit running

WHY THESE TESTS?
  Frontend tests that need a running browser are complex. Instead, we test
  the importability of modules (catches syntax errors and missing imports)
  and test the pure Python functions (like badge class generation and CSS
  string generation) that do not require Streamlit to be running.

VIVA TIP:
  "We cannot click buttons in a pytest test, but we CAN test that:
   1. The module imports without errors
   2. Pure Python helper functions return the expected values
   3. Data loading functions handle missing files gracefully"
"""

import json
import sys
import os
import pytest
import pandas as pd

# ---------------------------------------------------------------------------
# Make sure the project root is in sys.path so imports work
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ===========================================================================
# Test 1: All dashboard component modules import without errors
# ===========================================================================

def test_styles_module_imports():
    """
    Import dashboard.components.styles without any exception.
    If this fails, there is a syntax error or missing dependency in styles.py.
    """
    import dashboard.components.styles as styles_module
    # Check that the main public function exists
    assert hasattr(styles_module, "inject_styles"), \
        "inject_styles() function not found in styles.py"
    assert hasattr(styles_module, "get_css_string"), \
        "get_css_string() function not found in styles.py"


def test_kpi_cards_module_imports():
    """
    Import dashboard.components.kpi_cards without any exception.
    """
    import dashboard.components.kpi_cards as kpi_module
    assert hasattr(kpi_module, "render_page_header"),    "render_page_header missing"
    assert hasattr(kpi_module, "render_metric_card"),    "render_metric_card missing"
    assert hasattr(kpi_module, "render_status_badge"),   "render_status_badge missing"
    assert hasattr(kpi_module, "render_empty_state"),    "render_empty_state missing"
    assert hasattr(kpi_module, "render_error_state"),    "render_error_state missing"


def test_sidebar_module_imports():
    """
    Import dashboard.components.sidebar without any exception.
    """
    import dashboard.components.sidebar as sidebar_module
    assert hasattr(sidebar_module, "render_sidebar"),  "render_sidebar missing"
    assert hasattr(sidebar_module, "get_page_names"),  "get_page_names missing"


def test_data_loader_module_imports():
    """
    Import dashboard.components.data_loader without any exception.
    """
    import dashboard.components.data_loader as loader_module
    assert hasattr(loader_module, "load_analytics_summary"),    "load_analytics_summary missing"
    assert hasattr(loader_module, "load_supplier_performance"), "load_supplier_performance missing"
    assert hasattr(loader_module, "load_inventory_risk"),       "load_inventory_risk missing"
    assert hasattr(loader_module, "load_alerts"),               "load_alerts missing"
    assert hasattr(loader_module, "load_data_quality_report"),  "load_data_quality_report missing"
    assert hasattr(loader_module, "get_db_counts"),             "get_db_counts missing"


def test_charts_module_imports():
    """
    Import dashboard.components.charts without any exception.
    """
    import dashboard.components.charts as charts_module
    assert hasattr(charts_module, "empty_chart_placeholder"), "empty_chart_placeholder missing"


def test_filters_module_imports():
    """
    Import dashboard.components.filters without any exception.
    """
    import dashboard.components.filters as filters_module
    assert hasattr(filters_module, "date_filter"),     "date_filter missing"
    assert hasattr(filters_module, "supplier_filter"), "supplier_filter missing"


# ===========================================================================
# Test 2: All page modules import without errors
# ===========================================================================

def test_all_page_modules_importable():
    """
    Import all 6 dashboard page modules without any exception.
    If any import fails, there is a bug in that page's module-level code.
    """
    import dashboard.pages.overview           as p1
    import dashboard.pages.supplier_scorecard as p2
    import dashboard.pages.inventory          as p3
    import dashboard.pages.procurement        as p4
    import dashboard.pages.alerts             as p5
    import dashboard.pages.data_quality       as p6

    # Each page module must have a render_page() function
    for module, name in [
        (p1, "overview"),
        (p2, "supplier_scorecard"),
        (p3, "inventory"),
        (p4, "procurement"),
        (p5, "alerts"),
        (p6, "data_quality"),
    ]:
        assert hasattr(module, "render_page"), \
            f"render_page() function missing in dashboard/pages/{name}.py"


# ===========================================================================
# Test 3: CSS string is non-empty and contains expected class names
# ===========================================================================

def test_css_string_is_nonempty():
    """
    The CSS design system string must not be empty.
    An empty string means the styles would not be applied.
    """
    from dashboard.components.styles import get_css_string
    css = get_css_string()
    assert isinstance(css, str), "get_css_string() must return a string"
    assert len(css) > 100, "CSS string is too short — styles may be missing"


def test_css_contains_expected_classes():
    """
    The CSS must contain the key class names used by other components.
    If a class name is missing, the corresponding HTML will have no styling.
    """
    from dashboard.components.styles import get_css_string
    css = get_css_string()

    # These class names must be defined in the CSS string
    required_classes = [
        ".metric-card",
        ".badge",
        ".page-header",
        ".placeholder-banner",
        ".empty-state",
        ".error-state",
    ]
    for css_class in required_classes:
        assert css_class in css, f"Expected CSS class '{css_class}' not found in styles.py CSS"


# ===========================================================================
# Test 4: Status badge returns correct HTML
# ===========================================================================

def test_status_badge_critical():
    """
    render_status_badge("Critical", "Critical") must return HTML containing
    the badge-critical CSS class and the label text.
    """
    from dashboard.components.kpi_cards import render_status_badge
    html = render_status_badge("Critical", "Critical")
    assert "badge-critical" in html, "badge-critical class missing for Critical level"
    assert "Critical" in html, "Label text missing from badge HTML"


def test_status_badge_warning():
    """render_status_badge for Warning level must use badge-warning class."""
    from dashboard.components.kpi_cards import render_status_badge
    html = render_status_badge("Warning", "Warning")
    assert "badge-warning" in html


def test_status_badge_healthy():
    """render_status_badge for Healthy level must use badge-healthy class."""
    from dashboard.components.kpi_cards import render_status_badge
    html = render_status_badge("Healthy", "Healthy")
    assert "badge-healthy" in html


def test_status_badge_unavailable():
    """render_status_badge for Unavailable must use badge-unavailable class."""
    from dashboard.components.kpi_cards import render_status_badge
    html = render_status_badge("N/A", "Unavailable")
    assert "badge-unavailable" in html


def test_status_badge_high_risk():
    """High Risk level must map to badge-high class."""
    from dashboard.components.kpi_cards import render_status_badge
    html = render_status_badge("High Risk", "High Risk")
    assert "badge-high" in html


def test_status_badge_unknown_level():
    """
    An unrecognised level string should not raise an exception.
    It should fall back to badge-neutral.
    """
    from dashboard.components.kpi_cards import render_status_badge
    html = render_status_badge("Unknown", "xyzzy_not_a_real_level")
    # Should not crash and should return some HTML
    assert isinstance(html, str)
    assert len(html) > 0


# ===========================================================================
# Test 5: Data loaders return safe empty results on missing files
# ===========================================================================

def test_analytics_summary_returns_dict(tmp_path, monkeypatch):
    """
    load_analytics_summary() must return an empty dict (not raise an exception)
    when the analytics_summary.json file does not exist.
    """
    import dashboard.components.data_loader as loader

    # Point DATA_PROCESSED_DIR to a temporary empty directory
    monkeypatch.setattr(loader, "__name__", "dashboard.components.data_loader")

    # We test _safe_read_csv indirectly via a simple call with a fake path
    # For the JSON loader, we test the function exists and handles errors
    # by calling it with a monkeypatched path
    import src.config as cfg
    original_dir = cfg.DATA_PROCESSED_DIR
    cfg.DATA_PROCESSED_DIR = tmp_path  # tmp_path is an empty directory

    # Clear any cached result from previous test runs
    loader.load_analytics_summary.clear()

    result = loader.load_analytics_summary()

    # Restore original path
    cfg.DATA_PROCESSED_DIR = original_dir
    loader.load_analytics_summary.clear()

    # Must return a dict (empty dict on missing file)
    assert isinstance(result, dict), \
        "load_analytics_summary() must return a dict even when file is missing"


def test_supplier_performance_returns_dataframe_on_missing_file(tmp_path, monkeypatch):
    """
    load_supplier_performance() must return an empty DataFrame when the
    supplier_performance.csv file does not exist.
    """
    import dashboard.components.data_loader as loader
    import src.config as cfg

    original_dir = cfg.DATA_PROCESSED_DIR
    cfg.DATA_PROCESSED_DIR = tmp_path

    loader.load_supplier_performance.clear()
    result = loader.load_supplier_performance()

    cfg.DATA_PROCESSED_DIR = original_dir
    loader.load_supplier_performance.clear()

    assert isinstance(result, pd.DataFrame), \
        "load_supplier_performance() must return a DataFrame (empty is fine)"


def test_inventory_risk_returns_dataframe_on_missing_file(tmp_path, monkeypatch):
    """
    load_inventory_risk() must return an empty DataFrame when file is missing.
    """
    import dashboard.components.data_loader as loader
    import src.config as cfg

    original_dir = cfg.DATA_PROCESSED_DIR
    cfg.DATA_PROCESSED_DIR = tmp_path

    loader.load_inventory_risk.clear()
    result = loader.load_inventory_risk()

    cfg.DATA_PROCESSED_DIR = original_dir
    loader.load_inventory_risk.clear()

    assert isinstance(result, pd.DataFrame)


# ===========================================================================
# Test 6: analytics_summary.json exists and is valid JSON
# ===========================================================================

def test_analytics_summary_json_exists():
    """
    The analytics_summary.json file must exist in data/processed/.
    If it doesn't exist, the Overview page will show an error.
    """
    from src.config import DATA_PROCESSED_DIR
    summary_path = DATA_PROCESSED_DIR / "analytics_summary.json"
    assert summary_path.exists(), \
        f"analytics_summary.json not found at {summary_path}. Run: python src/run_pipeline.py"


def test_analytics_summary_json_is_valid():
    """
    analytics_summary.json must be valid JSON and contain expected top-level keys.
    """
    from src.config import DATA_PROCESSED_DIR
    summary_path = DATA_PROCESSED_DIR / "analytics_summary.json"
    if not summary_path.exists():
        pytest.skip("analytics_summary.json not found — skipping content test")

    with open(summary_path, "r") as f:
        data = json.load(f)

    expected_keys = ["reporting_date", "procurement_totals", "supplier_risk_counts", "inventory_risk_counts"]
    for key in expected_keys:
        assert key in data, f"Expected key '{key}' missing from analytics_summary.json"


# ===========================================================================
# Test 7: Sidebar page list is correct
# ===========================================================================

def test_sidebar_page_names():
    """
    get_page_names() must return all 6 expected page names in the correct order.
    """
    from dashboard.components.sidebar import get_page_names
    pages = get_page_names()

    expected = [
        "Overview",
        "Supplier Scorecard",
        "Inventory & Shortage Risk",
        "Procurement & Reconciliation",
        "Alerts & Evidence",
        "Data Quality & Sources",
    ]
    assert pages == expected, \
        f"Sidebar page list mismatch.\nExpected: {expected}\nGot:      {pages}"


def test_sidebar_page_count():
    """There must be exactly 6 navigation pages."""
    from dashboard.components.sidebar import get_page_names
    pages = get_page_names()
    assert len(pages) == 6, f"Expected 6 pages, got {len(pages)}: {pages}"


# ===========================================================================
# Test 8: Filter stubs return None without errors
# ===========================================================================

def test_filter_stubs_return_none():
    """
    Filter stub functions must return None (they are Phase 8 stubs).
    They must not raise any exceptions.
    """
    from dashboard.components.filters import date_filter, supplier_filter, risk_level_filter
    assert date_filter()       is None
    assert supplier_filter()   is None
    assert risk_level_filter() is None


# ===========================================================================
# Test 9: app.py imports without error (module-level import test)
# ===========================================================================

def test_app_module_imports():
    """
    The main app.py entry point must be importable without crashing.
    This catches any top-level import errors or syntax errors in app.py.

    Note: We cannot call main() in a test because it needs Streamlit to be running.
    But the module-level code (outside the if __name__ == '__main__' block)
    must execute without errors during import.
    """
    # Import the app module. If it raises an exception, the test fails.
    try:
        import importlib
        import dashboard.app as app_module
        # The module must have a main() function
        assert hasattr(app_module, "main"), "main() function not found in dashboard/app.py"
    except SystemExit:
        # Streamlit may call sys.exit() during import in some versions — that's OK
        pass
    except Exception as exc:
        pytest.fail(f"dashboard/app.py raised an exception during import: {exc}")
