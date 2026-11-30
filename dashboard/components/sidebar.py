"""
dashboard/components/sidebar.py
---------------------------------
Navigation system for SupplyRisk Pro:
  - Top SaaS Pill Navigation Bar (inspired by modern AI analytics UIs)
  - Synchronized collapsible dark sidebar radio (keeps AppTest & accessibility working)
"""

import streamlit as st
from src.config import REPORTING_DATE

PAGES = [
    ("Overview", "📊"),
    ("Supplier Scorecard", "🏭"),
    ("Inventory & Shortage Risk", "📦"),
    ("Procurement & Reconciliation", "🛒"),
    ("Alerts & Evidence", "🔔"),
    ("Data Quality & Sources", "🗂️"),
]

SHORT_LABELS = {
    "Overview": "Overview",
    "Supplier Scorecard": "Scorecard",
    "Inventory & Shortage Risk": "Inventory",
    "Procurement & Reconciliation": "Procurement",
    "Alerts & Evidence": "Alerts",
    "Data Quality & Sources": "Data Quality",
}


def _label_for_page(page_name: str) -> str:
    """Return the exact radio option string for a given page name."""
    for name, icon in PAGES:
        if name == page_name:
            return f"{icon}  {name}"
    return f"{PAGES[0][1]}  {PAGES[0][0]}"


def render_sidebar() -> str:
    """
    Render the collapsible dark sidebar radio navigation (synced via session_state)
    and return the selected page name.
    """
    page_labels = [f"{icon}  {name}" for name, icon in PAGES]

    if "nav_selection" not in st.session_state:
        st.session_state["nav_selection"] = page_labels[0]

    with st.sidebar:
        st.markdown(
            """
            <div style="padding: 0.4rem 0 0.8rem 0;">
                <div style="font-size: 1.25rem; font-weight: 700; color: #F8FAFC;">
                    📊 SupplyRisk <span style="color:#A78BFA;">Pro</span>
                </div>
                <div style="font-size: 0.78rem; color: #94A3B8; margin-top: 0.2rem;">
                    Supplier Risk & Procurement Optimizer
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown('<hr style="border-top:1px solid #232433; margin: 0 0 0.8rem 0;">', unsafe_allow_html=True)
        st.markdown(
            '<p style="font-size:0.72rem; text-transform:uppercase; letter-spacing:0.08em; '
            'color:#94A3B8; font-weight:700; margin-bottom:0.4rem;">Navigation</p>',
            unsafe_allow_html=True,
        )

        selected_label = st.sidebar.radio(
            label="Select page",
            options=page_labels,
            label_visibility="collapsed",
            key="nav_selection",
        )

        st.markdown('<hr style="border-top:1px solid #232433; margin: 0.8rem 0;">', unsafe_allow_html=True)
        st.markdown(
            f"""
            <div style="font-size:0.78rem; color:#94A3B8;">
                <span style="font-weight:600;">Data as of:</span><br>
                <span class="freshness-chip">{REPORTING_DATE}</span>
            </div>
            <div style="font-size:0.72rem; color:#64748B; margin-top:1.4rem;">v2.0 · SupplyRisk Pro</div>
            """,
            unsafe_allow_html=True,
        )

    return selected_label.split("  ", 1)[-1].strip()


def _select_page_callback(page_name: str) -> None:
    """Callback run before rerun when a top pill button is clicked."""
    st.session_state["nav_selection"] = _label_for_page(page_name)


def _refresh_analytics_callback() -> None:
    """Callback run when top Refresh button is clicked."""
    from dashboard.components.data_loader import refresh_analytics_from_backend
    refresh_analytics_from_backend()


def render_top_navbar(selected_page: str) -> None:
    """
    Render the top SaaS pill navigation bar matching the reference UI:
      Left   -> Brand mark (SupplyRisk Pro)
      Center -> Pill navigation tabs (active tab uses type='primary' white pill)
      Right  -> Reporting date chip + Refresh CTA button
    """
    brand_col, nav_col, right_col = st.columns([1.25, 5.15, 2.0], vertical_alignment="center")

    with brand_col:
        st.markdown(
            '<div class="top-brand">SupplyRisk<span> Pro</span></div>',
            unsafe_allow_html=True,
        )

    with nav_col:
        pill_cols = st.columns([0.95, 1.0, 0.95, 1.2, 0.82, 1.18])
        for col, (name, _icon) in zip(pill_cols, PAGES):
            is_active = name == selected_page
            short = SHORT_LABELS.get(name, name)
            with col:
                st.button(
                    short,
                    key=f"top_nav_{name}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                    on_click=_select_page_callback,
                    args=(name,),
                )

    with right_col:
        r_date, r_btn = st.columns([1.15, 0.95], vertical_alignment="center")
        with r_date:
            with st.popover(
                f"📅 {REPORTING_DATE}",
                key="top_date_popover",
                use_container_width=True,
                help="View data freshness, reporting date rule, and snapshot details",
            ):
                from dashboard.components.data_loader import (
                    load_analytics_summary,
                    load_data_quality_report,
                )

                summary = load_analytics_summary()
                dq_df = load_data_quality_report()
                proc = summary.get("procurement_totals", {}) if summary else {}

                st.markdown(f"**Reporting Cutoff Date:** `{REPORTING_DATE}`")
                st.caption(
                    f"Incomplete POs with expected date before {REPORTING_DATE} are flagged Overdue. "
                    "Inventory & demand snapshots also align to this as-of date."
                )
                if proc:
                    st.markdown(
                        f"- **POs Tracked:** {proc.get('total_po_count', 0)} "
                        f"({proc.get('overdue_po_count', 0)} overdue)\n"
                        f"- **Completed POs:** {proc.get('completed_po_count', 0)}"
                    )
                if not dq_df.empty:
                    raw_rows = int(dq_df["original_row_count"].sum())
                    clean_rows = int(dq_df["cleaned_row_count"].sum())
                    st.markdown(
                        f"- **Pipeline Quality:** {clean_rows}/{raw_rows} clean rows "
                        f"({raw_rows - clean_rows} quarantined)"
                    )

                st.button(
                    "🗂️ Inspect Data Quality",
                    key="popover_goto_dq",
                    use_container_width=True,
                    on_click=_select_page_callback,
                    args=("Data Quality & Sources",),
                )
                st.button(
                    "🛒 Filter POs by Date",
                    key="popover_goto_proc",
                    use_container_width=True,
                    on_click=_select_page_callback,
                    args=("Procurement & Reconciliation",),
                )
        with r_btn:
            st.button(
                "🔄 Refresh",
                key="top_refresh_btn",
                type="secondary",
                use_container_width=True,
                on_click=_refresh_analytics_callback,
            )

    st.markdown('<hr class="section-divider" style="margin:0.65rem 0 1rem 0;">', unsafe_allow_html=True)


def get_page_names() -> list:
    """Return list of all 6 page names in display order."""
    return [name for name, _icon in PAGES]
