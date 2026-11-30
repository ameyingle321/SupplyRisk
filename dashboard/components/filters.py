"""
dashboard/components/filters.py
----------------------------------
Interactive filter widgets for the Supplier Risk Dashboard.

Each filter function takes a DataFrame, renders a clean Streamlit widget,
and returns the selected filter values. We also provide a helper to apply
DataFrame filtering cleanly without duplicating filter code across pages.

VIVA TIP:
  "By putting filter widgets in one file, all pages get consistent
   filtering behaviour and we avoid repeating widget setup code."
"""

from typing import List, Optional, Tuple
import pandas as pd
import streamlit as st


def supplier_filter(
    df: pd.DataFrame = None,
    column: str = "supplier_name",
    label: str = "Filter by Supplier",
    key: str = "supplier_filter",
) -> Optional[List[str]]:
    """
    Render a multi-select filter for supplier names.

    Args:
      df     (pd.DataFrame): DataFrame containing the supplier column.
      column (str)         : Column name to extract unique supplier options from.
      label  (str)         : Widget label.
      key    (str)         : Unique Streamlit widget key.

    Returns:
      list[str] or None: Selected supplier names (None if df is None).
    """
    if df is None:
        return None
    if df.empty or column not in df.columns:
        return []
    options = sorted(df[column].dropna().astype(str).unique().tolist())
    if key in st.session_state:
        st.session_state[key] = [v for v in st.session_state[key] if v in options]
        return st.multiselect(label, options=options, key=key)
    return st.multiselect(label, options=options, default=options, key=key)


def risk_level_filter(
    df: pd.DataFrame = None,
    column: str = "risk_level",
    label: str = "Filter by Risk Level",
    key: str = "risk_level_filter",
) -> Optional[List[str]]:
    """
    Render a multi-select filter for risk levels (e.g., Critical, Warning, Healthy).

    Returns:
      list[str] or None: Selected risk levels (None if df is None).
    """
    if df is None:
        return None
    if df.empty or column not in df.columns:
        return []
    options = df[column].dropna().astype(str).unique().tolist()
    if key in st.session_state:
        st.session_state[key] = [v for v in st.session_state[key] if v in options]
        return st.multiselect(label, options=options, key=key)
    return st.multiselect(label, options=options, default=options, key=key)


def date_filter(
    df: pd.DataFrame = None,
    date_column: str = "order_date",
    label: str = "Order Date Range",
    key: str = "date_filter",
) -> Optional[Tuple]:
    """
    Render a date range picker based on the min/max dates in a DataFrame.

    Args:
      df          (pd.DataFrame): DataFrame containing date_column.
      date_column (str)         : Name of the date column.
      label       (str)         : Widget label.
      key         (str)         : Unique Streamlit widget key.

    Returns:
      tuple(date, date) or None if df is None/empty or has no valid dates.
    """
    if df is None or df.empty or date_column not in df.columns:
        return None

    parsed = pd.to_datetime(df[date_column], errors="coerce").dropna()
    if parsed.empty:
        return None

    min_date = parsed.min().date()
    max_date = parsed.max().date()
    selected = st.date_input(
        label,
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        key=key,
    )
    if isinstance(selected, tuple) and len(selected) == 2:
        return selected
    return (min_date, max_date)


def search_text_filter(
    label: str = "Search",
    placeholder: str = "Type ID or name...",
    key: str = "search_filter",
) -> str:
    """
    Render a text search input box.

    Returns:
      str: Trimmed lowercase search query (empty string if blank).
    """
    query = st.text_input(label, value="", placeholder=placeholder, key=key)
    return query.strip().lower()


def filter_by_search(df: pd.DataFrame, query: str, columns: List[str]) -> pd.DataFrame:
    """
    Filter a DataFrame so rows match `query` (case-insensitive) in any of `columns`.

    Args:
      df      (pd.DataFrame): Source DataFrame.
      query   (str)         : Search string.
      columns (list[str])   : Columns to search across.

    Returns:
      pd.DataFrame: Filtered DataFrame.
    """
    if df.empty or not query:
        return df

    valid_cols = [c for c in columns if c in df.columns]
    if not valid_cols:
        return df

    mask = pd.Series(False, index=df.index)
    for col in valid_cols:
        mask = mask | df[col].astype(str).str.lower().str.contains(query, na=False)
    return df[mask]
