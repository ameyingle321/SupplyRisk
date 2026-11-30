"""
dashboard/components/kpi_cards.py
-----------------------------------
Reusable Obsidian-Violet Bento UI components for SupplyRisk Pro.

Provides:
  - render_page_header()
  - render_metric_card()       -> Interactive Bento KPI card with working ↗ arrow button
  - render_heatmap_card()      -> Interactive Supplier Risk Heatmap with working ↗ arrow button
  - render_comparison_card()
  - render_purple_insight_card()
  - render_status_badge(), render_empty_state(), render_error_state(), render_info_box()
"""

import re
import pandas as pd
import streamlit as st

from dashboard.components.sidebar import PAGES


def _make_slug(text: str) -> str:
    """Turn a card title into a safe widget-key slug."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def navigate_to_page(page_name: str, preset_state: dict = None) -> None:
    """
    Callback helper to switch pages (and optionally preset filter session_state)
    when any KPI card ↗ arrow button is clicked.
    """
    for name, icon in PAGES:
        if name == page_name:
            st.session_state["nav_selection"] = f"{icon}  {name}"
            break
    if preset_state:
        for k, v in preset_state.items():
            st.session_state[k] = v


def apply_filter_preset(preset_state: dict) -> None:
    """Callback helper to apply a filter preset on the current page."""
    if preset_state:
        for k, v in preset_state.items():
            st.session_state[k] = v


def render_page_header(title: str, icon: str = "📊", description: str = "") -> None:
    """Render a consistent Bento page title header."""
    desc_html = f"<p>{description}</p>" if description else ""
    header_html = f"""
    <div class="page-header">
        <div>
            <h1>{icon} {title}</h1>
            {desc_html}
        </div>
    </div>
    """
    st.markdown(header_html, unsafe_allow_html=True)


def render_metric_card(
    title: str,
    value: str,
    delta: str = None,
    status: str = None,
    help_text: str = None,
    icon: str = "📈",
    target_page: str = None,
    preset_state: dict = None,
    arrow_help: str = None,
    card_key: str = None,
) -> None:
    """
    Render a dark Bento KPI card with a real clickable ↗ arrow button:
      - If target_page is provided, clicking ↗ switches to that page (and applies preset_state).
      - If only preset_state is provided, clicking ↗ filters the current page directly.
      - If neither is provided, clicking ↗ navigates to Overview as a safe default.
    """
    pill_html = ""
    if delta:
        if status in ("Critical", "High Risk"):
            pill_cls = "metric-pill-negative"
        elif status in ("Warning", "Medium Risk"):
            pill_cls = "metric-pill-warning"
        elif status in ("Healthy", "Low Risk"):
            pill_cls = "metric-pill-positive"
        else:
            pill_cls = "metric-pill-neutral"
        pill_html = f'<span class="{pill_cls}">{delta}</span>'
    elif status:
        badge_cls = _status_to_badge_class(status)
        pill_html = f'<span class="badge {badge_cls}">{status}</span>'

    help_html = f'<div class="metric-help">{help_text}</div>' if help_text else ""

    slug = card_key or _make_slug(title)
    container_key = f"bento_card_{slug}"
    button_key = f"arrow_btn_{slug}"

    if target_page:
        callback = navigate_to_page
        cb_args = (target_page, preset_state)
        tooltip = arrow_help or f"Open {target_page}"
    elif preset_state:
        callback = apply_filter_preset
        cb_args = (preset_state,)
        tooltip = arrow_help or f"Filter view by {title}"
    else:
        callback = navigate_to_page
        cb_args = ("Overview", None)
        tooltip = arrow_help or "Go to Overview"

    with st.container(border=True, key=container_key):
        with st.container(
            horizontal=True,
            horizontal_alignment="distribute",
            vertical_alignment="center",
            wrap=False,
        ):
            st.markdown(
                f'<span class="metric-label" style="color:#94A3B8;font-size:0.84rem;font-weight:500;min-width:0;">'
                f'{icon} {title}</span>',
                unsafe_allow_html=True,
            )
            st.button(
                "↗",
                key=button_key,
                help=tooltip,
                on_click=callback,
                args=cb_args,
            )

        st.markdown(
            f"""
            <div class="metric-value-row">
                <span class="metric-value" style="font-size:clamp(1.4rem,2.1vw,2.0rem);font-weight:700;color:#FFFFFF;line-height:1.15;">{value}</span>
                {pill_html}
            </div>
            {help_html}
            """,
            unsafe_allow_html=True,
        )


def render_comparison_card(
    title: str,
    left_value: str,
    left_label: str,
    left_pct: float,
    right_value: str,
    right_label: str,
    right_pct: float,
    note_text: str,
) -> None:
    """
    Render the segmented dual-column comparison card (like 'AI-derived Comparison'):
    side-by-side numbers with stacked glowing green & coral-red horizontal bars.
    """
    total_bars = 8
    left_lit = max(1, min(total_bars, round((left_pct / 100.0) * total_bars)))
    right_lit = max(1, min(total_bars, round((right_pct / 100.0) * total_bars)))

    left_bars = "".join(
        f'<div class="seg-bar {"seg-green-on" if i >= (total_bars - left_lit) else "seg-off"}"></div>'
        for i in range(total_bars)
    )
    right_bars = "".join(
        f'<div class="seg-bar {"seg-red-on" if i >= (total_bars - right_lit) else "seg-off"}"></div>'
        for i in range(total_bars)
    )

    html = f"""
    <div class="bento-card" style="min-height: 332px;">
        <div class="bento-title">
            <span>{title}</span>
            <span style="color:#64748B; font-size:0.85rem;">✦</span>
        </div>
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:0.2rem;">
            <div>
                <div style="font-size:1.75rem; font-weight:700; color:#FFFFFF; line-height:1.1;">{left_value}</div>
                <div style="font-size:0.78rem; color:#94A3B8; margin:0.2rem 0 0.45rem 0;">{left_label}</div>
                <div class="seg-stack">{left_bars}</div>
            </div>
            <div>
                <div style="font-size:1.75rem; font-weight:700; color:#FFFFFF; line-height:1.1;">{right_value}</div>
                <div style="font-size:0.78rem; color:#94A3B8; margin:0.2rem 0 0.45rem 0;">{right_label}</div>
                <div class="seg-stack">{right_bars}</div>
            </div>
        </div>
        <div class="callout-dark">
            ⚠️ <strong>Insight:</strong> {note_text}
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def render_heatmap_card(
    title: str,
    supplier_risk_df: pd.DataFrame,
    completed_pct: float,
    pending_pct: float,
    overdue_pct: float,
    forecast_note: str,
    target_page: str = "Supplier Scorecard",
) -> None:
    """
    Render the right-side tall Bento heatmap card with a clickable ↗ arrow button
    that drills down into Supplier Scorecard.
    """
    cells = []
    if not supplier_risk_df.empty:
        for _, row in supplier_risk_df.head(7).iterrows():
            cat = str(row.get("risk_category", ""))
            otd = row.get("on_time_delivery_pct")
            rej = row.get("rejection_rate_pct")
            delayed = int(row.get("delayed_po_count", 0) or 0)

            c_otd = "hm-high" if (pd.notna(otd) and float(otd) < 60) else ("hm-med" if (pd.notna(otd) and float(otd) < 80) else "hm-low")
            c_rej = "hm-high" if (pd.notna(rej) and float(rej) > 15) else ("hm-med" if (pd.notna(rej) and float(rej) > 5) else "hm-low")
            c_del = "hm-high" if delayed >= 2 else ("hm-med" if delayed == 1 else "hm-muted")
            c_vol = "hm-med" if int(row.get("completed_po_count", 0) or 0) >= 8 else "hm-low"
            c_ovr = "hm-high" if cat == "High Risk" else ("hm-med" if cat == "Medium Risk" else "hm-low")
            cells.extend([c_otd, c_rej, c_del, c_vol, c_ovr])
    while len(cells) < 30:
        cells.append("hm-muted")

    cells_html = "".join(f'<div class="hm-cell {cls}"></div>' for cls in cells[:35])

    with st.container(border=True, key="bento_card_heatmap"):
        with st.container(
            horizontal=True,
            horizontal_alignment="distribute",
            vertical_alignment="center",
            wrap=False,
        ):
            st.markdown(
                f'<span style="font-size:0.98rem;font-weight:600;color:#F8FAFC;">{title}</span>',
                unsafe_allow_html=True,
            )
            st.button(
                "↗",
                key="arrow_btn_heatmap",
                help=f"Open {target_page}",
                on_click=navigate_to_page,
                args=(target_page, None),
            )

        body_html = f"""
        <div style="display:flex; gap:10px; font-size:0.72rem; color:#94A3B8; margin:0.35rem 0 0.5rem 0;">
            <span><span style="color:#4C1D95;">■</span> Healthy</span>
            <span><span style="color:#8B5CF6;">■</span> Medium</span>
            <span><span style="color:#EF4444;">■</span> Critical</span>
        </div>
        <div class="hm-grid">{cells_html}</div>
        <div style="display:flex; justify-content:space-between; font-size:0.7rem; color:#64748B; margin-bottom:0.9rem;">
            <span>OTD</span><span>Quality</span><span>Delays</span><span>Volume</span><span>Risk</span>
        </div>
        <div style="height:6px; border-radius:999px; background:#1E202E; overflow:hidden; display:flex; margin-bottom:0.8rem;">
            <div style="width:{completed_pct:.0f}%; background:#8B5CF6;"></div>
            <div style="width:{pending_pct:.0f}%; background:#84CC16;"></div>
            <div style="width:{overdue_pct:.0f}%; background:#EF4444;"></div>
        </div>
        <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:8px;">
            <div>
                <div style="font-size:1.2rem; font-weight:700; color:#FFFFFF;">{completed_pct:.0f}%</div>
                <div style="font-size:0.72rem; color:#94A3B8;">Completed</div>
            </div>
            <div>
                <div style="font-size:1.2rem; font-weight:700; color:#FFFFFF;">{pending_pct:.0f}%</div>
                <div style="font-size:0.72rem; color:#94A3B8;">In Transit</div>
            </div>
            <div>
                <div style="font-size:1.2rem; font-weight:700; color:#FFFFFF;">{overdue_pct:.0f}%</div>
                <div style="font-size:0.72rem; color:#94A3B8;">Overdue</div>
            </div>
        </div>
        <div class="callout-dark">
            💡 <strong>Risk Summary:</strong> {forecast_note}
        </div>
        """
        st.markdown(body_html, unsafe_allow_html=True)


def render_purple_insight_card(
    chip_label: str,
    headline_html: str,
    filled_blocks: int = 6,
    total_blocks: int = 10,
) -> None:
    """Render the signature vibrant violet gradient card with bottom segmented pills."""
    filled_blocks = max(0, min(total_blocks, filled_blocks))
    blocks_html = "".join(
        f'<div class="{"insight-block-on" if i < filled_blocks else "insight-block-off"}"></div>'
        for i in range(total_blocks)
    )
    html = f"""
    <div class="insight-gradient-card">
        <div class="insight-chip">{chip_label}</div>
        <div class="insight-headline">{headline_html}</div>
        <div class="insight-blocks">{blocks_html}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def render_status_badge(label: str, level: str) -> str:
    """Return an HTML pill badge styled for dark Bento surfaces."""
    badge_class = _status_to_badge_class(level)
    return f'<span class="badge {badge_class}">{label}</span>'


def _status_to_badge_class(level: str) -> str:
    """Map a risk/status string to its CSS badge class."""
    level_lower = level.lower().strip()
    mapping = {
        "critical": "badge-critical",
        "high risk": "badge-high",
        "high": "badge-high",
        "warning": "badge-warning",
        "medium risk": "badge-medium",
        "medium": "badge-medium",
        "healthy": "badge-healthy",
        "low risk": "badge-low",
        "low": "badge-low",
        "unavailable": "badge-unavailable",
    }
    return mapping.get(level_lower, "badge-neutral")


def render_empty_state(message: str = "No data available.") -> None:
    """Render a dark Bento empty-state box."""
    st.markdown(f'<div class="empty-state">📭 {message}</div>', unsafe_allow_html=True)


def render_error_state(message: str = "Could not load data.") -> None:
    """Render a dark Bento error box."""
    st.markdown(f'<div class="error-state">⚠️ {message}</div>', unsafe_allow_html=True)


def render_info_box(content: str) -> None:
    """Render a dark Bento information card."""
    st.markdown(f'<div class="info-box">{content}</div>', unsafe_allow_html=True)
