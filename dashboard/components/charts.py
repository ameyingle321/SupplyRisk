"""
dashboard/components/charts.py
---------------------------------
Interactive Plotly charts styled for the Obsidian-Violet Bento dashboard.

Includes:
  - Signature Overview Bento charts:
      * plot_po_trend_area()       -> Glowing violet spline area chart + peak pill
      * plot_thin_donut_card()     -> Thin ring donut with big centered metric
      * plot_segmented_gauge()     -> Segmented radial arc gauge
  - Domain analytics charts (Phases 8 & 9 backward-compatible):
      * plot_supplier_risk_donut()
      * plot_inventory_risk_bar()
      * plot_supplier_otd_chart()
      * plot_supplier_rejection_chart()
      * plot_inventory_stock_cover_chart()
      * plot_po_status_chart()
      * plot_procurement_by_supplier_chart()
      * plot_data_quality_chart()
"""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.styles import (
    PRIMARY_VIOLET,
    LAVENDER_GLOW,
    CRITICAL_RED,
    WARNING_AMBER,
    HEALTHY_GREEN,
    NEUTRAL_GREY,
    TEXT_NAVY,
    CARD_BG,
)
from src.config import (
    SUPPLIER_OTD_CRITICAL,
    SUPPLIER_OTD_WARNING,
    SUPPLIER_REJECTION_CRITICAL,
    SUPPLIER_REJECTION_WARNING,
    STOCK_COVER_CRITICAL_THRESHOLD,
    STOCK_COVER_WARNING_THRESHOLD,
)


def _apply_clean_layout(fig, title: str = "", height: int = 340):
    """Apply consistent Obsidian-Violet Bento styling to every Plotly figure."""
    fig.update_layout(
        template="plotly_dark",
        title=dict(text=title, font=dict(size=15, color="#F8FAFC")),
        paper_bgcolor=CARD_BG,
        plot_bgcolor=CARD_BG,
        height=height,
        margin=dict(l=20, r=20, t=46, b=22),
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=12, color="#CBD5E1"),
        legend=dict(font=dict(color="#CBD5E1")),
        xaxis=dict(
            tickfont=dict(color="#94A3B8"),
            title_font=dict(color="#94A3B8"),
            gridcolor="#1C1E2B",
            zerolinecolor="#232433",
        ),
        yaxis=dict(
            tickfont=dict(color="#94A3B8"),
            title_font=dict(color="#94A3B8"),
            gridcolor="#1C1E2B",
            zerolinecolor="#232433",
        ),
    )
    return fig


# ---------------------------------------------------------------------------
# Signature Bento Charts (Overview)
# ---------------------------------------------------------------------------

def plot_po_trend_area(po_df: pd.DataFrame):
    """
    Create a smooth glowing violet area/spline chart of PO Ordered vs Accepted qty
    over order dates, with a highlighted peak callout pill like the reference UI.
    """
    if po_df.empty or "order_date" not in po_df.columns:
        return None

    df = po_df.copy()
    df["order_dt"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_dt"])
    if df.empty:
        return None

    df["period"] = df["order_dt"].dt.to_period("W").dt.start_time
    trend = (
        df.groupby("period", as_index=False)["ordered_qty"]
        .sum()
        .sort_values("period")
    )
    if trend.empty:
        return None

    peak_idx = trend["ordered_qty"].idxmax()
    peak_x = trend.loc[peak_idx, "period"]
    peak_y = float(trend.loc[peak_idx, "ordered_qty"])

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=trend["period"],
            y=trend["ordered_qty"],
            mode="lines",
            line=dict(color="#E2E8F0", width=2.8, shape="spline", smoothing=1.1),
            fill="tozeroy",
            fillcolor="rgba(139, 92, 246, 0.22)",
            name="Ordered Qty",
            hovertemplate="%{x|%b %d}<br>Ordered: %{y:,.0f} units<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[peak_x],
            y=[peak_y],
            mode="markers+text",
            marker=dict(color="#FFFFFF", size=10, line=dict(color=PRIMARY_VIOLET, width=3)),
            text=[f"{peak_y:,.0f}"],
            textposition="top center",
            textfont=dict(color="#FFFFFF", size=12),
            showlegend=False,
        )
    )
    fig = _apply_clean_layout(fig, "Weekly Procurement Order Volume", height=332)
    fig.update_layout(
        showlegend=False,
        xaxis_title="",
        yaxis_title="Units",
        yaxis_range=[0, peak_y * 1.24],
    )
    return fig


def plot_thin_donut_card(po_df: pd.DataFrame):
    """
    Create a sleek thin donut ring of PO Status Distribution with centered total count
    inspired by the 'Audience' widget in the reference dashboard.
    """
    if po_df.empty or "status" not in po_df.columns:
        return None

    counts = po_df["status"].value_counts().reset_index()
    counts.columns = ["Status", "Count"]
    total_pos = int(counts["Count"].sum())

    color_map = {
        "Complete": PRIMARY_VIOLET,
        "Discrepancy": "#6366F1",
        "Overdue": CRITICAL_RED,
        "Partial": WARNING_AMBER,
        "Pending": "#475569",
    }
    colors = [color_map.get(s, "#64748B") for s in counts["Status"]]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=counts["Status"],
                values=counts["Count"],
                hole=0.72,
                domain=dict(x=[0.0, 0.62], y=[0.0, 1.0]),
                marker=dict(colors=colors, line=dict(color=CARD_BG, width=3)),
                textinfo="none",
                hovertemplate="%{label}: %{value} POs (%{percent})<extra></extra>",
            )
        ]
    )
    fig.add_annotation(
        text=f"<b>{total_pos}</b><br><span style='font-size:11px;color:#94A3B8'>Total POs</span>",
        x=0.31,
        y=0.5,
        font=dict(size=22, color="#FFFFFF"),
        showarrow=False,
    )
    fig = _apply_clean_layout(fig, "Order Fulfillment Breakdown", height=280)
    fig.update_layout(
        legend=dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=0.66),
        margin=dict(l=12, r=12, t=46, b=16),
    )
    return fig


def plot_segmented_gauge(score_pct: float, title: str = "Material Acceptance Score", sub_label: str = "Acceptance Rate"):
    """
    Create a segmented semi-circular radial arc gauge inspired by 'Quality Score 64%'.
    Starts at 9 o'clock (rotation=270) clockwise so the 18 visible segments form the top arch.
    """
    score_pct = max(0.0, min(100.0, float(score_pct)))
    segments = 18
    lit = round((score_pct / 100.0) * segments)

    values = [1] * segments + [segments]
    colors = [
        PRIMARY_VIOLET if i < lit else "#252636"
        for i in range(segments)
    ] + ["rgba(0,0,0,0)"]

    fig = go.Figure(
        data=[
            go.Pie(
                values=values,
                hole=0.66,
                rotation=270,
                direction="clockwise",
                sort=False,
                marker=dict(colors=colors, line=dict(color=CARD_BG, width=4)),
                textinfo="none",
                hoverinfo="skip",
                showlegend=False,
            )
        ]
    )
    fig.add_annotation(
        text=f"<b>{score_pct:.0f}%</b><br><span style='font-size:12px;color:#94A3B8'>{sub_label}</span>",
        x=0.5,
        y=0.38,
        font=dict(size=28, color="#FFFFFF"),
        showarrow=False,
    )
    fig = _apply_clean_layout(fig, title, height=280)
    fig.update_layout(margin=dict(l=15, r=15, t=46, b=0))
    return fig


# ---------------------------------------------------------------------------
# Existing Domain Charts (restyled for Obsidian-Violet Bento UI)
# ---------------------------------------------------------------------------

def plot_supplier_risk_donut(supplier_risk_df: pd.DataFrame):
    """Donut chart of supplier counts by risk_category."""
    if supplier_risk_df.empty or "risk_category" not in supplier_risk_df.columns:
        return None

    counts = supplier_risk_df["risk_category"].value_counts().reset_index()
    counts.columns = ["Risk Category", "Count"]

    color_map = {
        "High Risk": CRITICAL_RED,
        "Medium Risk": WARNING_AMBER,
        "Low Risk": HEALTHY_GREEN,
        "Insufficient Data": NEUTRAL_GREY,
    }
    fig = px.pie(
        counts,
        names="Risk Category",
        values="Count",
        hole=0.62,
        color="Risk Category",
        color_discrete_map=color_map,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="value+label",
        marker=dict(line=dict(color=CARD_BG, width=2)),
    )
    return _apply_clean_layout(fig, "Supplier Risk Distribution", height=320)


def plot_inventory_risk_bar(inventory_risk_df: pd.DataFrame):
    """Bar chart of material counts by inventory risk_level."""
    if inventory_risk_df.empty or "risk_level" not in inventory_risk_df.columns:
        return None

    counts = inventory_risk_df["risk_level"].value_counts().reset_index()
    counts.columns = ["Risk Level", "Materials"]

    color_map = {
        "Critical": CRITICAL_RED,
        "Warning": WARNING_AMBER,
        "Healthy": HEALTHY_GREEN,
        "Unavailable": NEUTRAL_GREY,
    }
    fig = px.bar(
        counts,
        x="Risk Level",
        y="Materials",
        color="Risk Level",
        color_discrete_map=color_map,
        text="Materials",
    )
    fig.update_traces(textposition="outside", marker_line_width=0)
    fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Material Count")
    return _apply_clean_layout(fig, "Inventory Risk Breakdown", height=320)


def _add_threshold_line(
    fig,
    x_val: float,
    color: str,
    dash: str,
    label: str,
    y_paper: float = 1.01,
    xanchor: str = "left",
) -> None:
    """Add a vertical threshold line with its label placed cleanly ABOVE the bars."""
    fig.add_vline(x=x_val, line_dash=dash, line_color=color)
    fig.add_annotation(
        x=x_val,
        y=y_paper,
        xref="x",
        yref="paper",
        text=label,
        showarrow=False,
        xanchor=xanchor,
        yanchor="bottom",
        font=dict(size=11, color=color),
    )


def plot_supplier_otd_chart(perf_df: pd.DataFrame):
    """Horizontal bar chart of On-Time Delivery % per supplier with threshold lines."""
    if perf_df.empty or "on_time_delivery_pct" not in perf_df.columns:
        return None

    plot_df = perf_df.dropna(subset=["on_time_delivery_pct"]).sort_values(
        "on_time_delivery_pct", ascending=True
    )
    if plot_df.empty:
        return None

    fig = px.bar(
        plot_df,
        x="on_time_delivery_pct",
        y="supplier_name",
        orientation="h",
        text="on_time_delivery_pct",
        color="on_time_delivery_pct",
        color_continuous_scale=[CRITICAL_RED, WARNING_AMBER, HEALTHY_GREEN],
        range_color=[0, 100],
    )
    _add_threshold_line(fig, SUPPLIER_OTD_CRITICAL, CRITICAL_RED, "dash", f"Crit <{SUPPLIER_OTD_CRITICAL}%", y_paper=1.01, xanchor="right")
    _add_threshold_line(fig, SUPPLIER_OTD_WARNING, WARNING_AMBER, "dot", f"Warn <{SUPPLIER_OTD_WARNING}%", y_paper=1.01, xanchor="left")
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig = _apply_clean_layout(fig, "On-Time Delivery (OTD %) by Supplier", height=400)
    fig.update_layout(
        title=dict(y=0.96),
        margin=dict(l=20, r=20, t=68, b=22),
        xaxis_title="On-Time Delivery (%)",
        yaxis_title="",
        xaxis_range=[0, 122],
        coloraxis_showscale=False,
    )
    return fig


def plot_supplier_rejection_chart(perf_df: pd.DataFrame):
    """Horizontal bar chart of Rejection Rate % per supplier with threshold lines."""
    if perf_df.empty or "rejection_rate_pct" not in perf_df.columns:
        return None

    plot_df = perf_df.dropna(subset=["rejection_rate_pct"]).sort_values(
        "rejection_rate_pct", ascending=True
    )
    if plot_df.empty:
        return None

    fig = px.bar(
        plot_df,
        x="rejection_rate_pct",
        y="supplier_name",
        orientation="h",
        text="rejection_rate_pct",
        color="rejection_rate_pct",
        color_continuous_scale=[HEALTHY_GREEN, WARNING_AMBER, CRITICAL_RED],
    )
    max_rej = float(plot_df["rejection_rate_pct"].max() or 0)
    x_upper = max(SUPPLIER_REJECTION_CRITICAL * 1.25, max_rej * 1.22, 10.0)

    _add_threshold_line(fig, SUPPLIER_REJECTION_WARNING, WARNING_AMBER, "dot", f"Warn >{SUPPLIER_REJECTION_WARNING}%", y_paper=1.07, xanchor="left")
    _add_threshold_line(fig, SUPPLIER_REJECTION_CRITICAL, CRITICAL_RED, "dash", f"Crit >{SUPPLIER_REJECTION_CRITICAL}%", y_paper=1.00, xanchor="left")
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig = _apply_clean_layout(fig, "Rejection Rate (%) by Supplier", height=400)
    fig.update_layout(
        title=dict(y=0.96),
        margin=dict(l=20, r=20, t=74, b=22),
        xaxis_title="Rejection Rate (%)",
        yaxis_title="",
        xaxis_range=[0, x_upper],
        coloraxis_showscale=False,
    )
    return fig


def plot_inventory_stock_cover_chart(inv_df: pd.DataFrame):
    """Horizontal bar chart of Stock Cover Days by material, colored by risk_level."""
    if inv_df.empty or "stock_cover_days" not in inv_df.columns:
        return None

    plot_df = inv_df.dropna(subset=["stock_cover_days"]).sort_values(
        "stock_cover_days", ascending=True
    )
    if plot_df.empty:
        return None

    color_map = {
        "Critical": CRITICAL_RED,
        "Warning": WARNING_AMBER,
        "Healthy": HEALTHY_GREEN,
        "Unavailable": NEUTRAL_GREY,
    }
    fig = px.bar(
        plot_df,
        x="stock_cover_days",
        y="material_name",
        orientation="h",
        color="risk_level",
        color_discrete_map=color_map,
        text="stock_cover_days",
    )
    max_cover = float(plot_df["stock_cover_days"].max() or 0)
    x_upper = max(STOCK_COVER_WARNING_THRESHOLD * 1.5, max_cover * 1.18, 10.0)

    _add_threshold_line(fig, STOCK_COVER_CRITICAL_THRESHOLD, CRITICAL_RED, "dash", f"Crit ({STOCK_COVER_CRITICAL_THRESHOLD}d)", y_paper=1.06, xanchor="left")
    _add_threshold_line(fig, STOCK_COVER_WARNING_THRESHOLD, WARNING_AMBER, "dot", f"Warn ({STOCK_COVER_WARNING_THRESHOLD}d)", y_paper=1.00, xanchor="left")
    fig.update_traces(texttemplate="%{text:.1f}d", textposition="outside")
    fig = _apply_clean_layout(fig, "Stock Cover Days by Material", height=480)
    fig.update_layout(
        title=dict(y=0.97),
        margin=dict(l=20, r=20, t=76, b=22),
        xaxis_title="Stock Cover (Days)",
        yaxis_title="",
        xaxis_range=[0, x_upper],
        legend_title="Risk Level",
    )
    return fig


def plot_po_status_chart(po_df: pd.DataFrame):
    """Donut chart showing Purchase Order counts by status."""
    if po_df.empty or "status" not in po_df.columns:
        return None

    counts = po_df["status"].value_counts().reset_index()
    counts.columns = ["Status", "Count"]

    color_map = {
        "Complete": PRIMARY_VIOLET,
        "Overdue": CRITICAL_RED,
        "Partial": WARNING_AMBER,
        "Discrepancy": "#6366F1",
        "Pending": "#475569",
    }
    fig = px.pie(
        counts,
        names="Status",
        values="Count",
        hole=0.6,
        color="Status",
        color_discrete_map=color_map,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="value+label",
        marker=dict(line=dict(color=CARD_BG, width=2)),
    )
    return _apply_clean_layout(fig, "Purchase Order Status Distribution", height=340)


def plot_procurement_by_supplier_chart(proc_df: pd.DataFrame):
    """Grouped bar chart comparing Ordered vs Accepted vs Pending qty per supplier."""
    if proc_df.empty or "supplier_name" not in proc_df.columns:
        return None

    value_cols = [
        c for c in ["total_ordered_qty", "total_accepted_qty", "total_pending_qty"]
        if c in proc_df.columns
    ]
    if not value_cols:
        return None

    melted = proc_df.melt(
        id_vars="supplier_name",
        value_vars=value_cols,
        var_name="Metric",
        value_name="Quantity",
    )
    label_map = {
        "total_ordered_qty": "Ordered",
        "total_accepted_qty": "Accepted",
        "total_pending_qty": "Pending",
    }
    melted["Metric"] = melted["Metric"].map(lambda x: label_map.get(x, x))

    fig = px.bar(
        melted,
        x="supplier_name",
        y="Quantity",
        color="Metric",
        barmode="group",
        color_discrete_map={
            "Ordered": PRIMARY_VIOLET,
            "Accepted": HEALTHY_GREEN,
            "Pending": WARNING_AMBER,
        },
    )
    fig.update_layout(xaxis_title="", yaxis_title="Units", xaxis_tickangle=-25)
    return _apply_clean_layout(fig, "Procurement Quantities by Supplier", height=360)


def plot_data_quality_chart(dq_df: pd.DataFrame):
    """Grouped bar chart of Original vs Cleaned rows per dataset."""
    if dq_df.empty or "dataset" not in dq_df.columns:
        return None

    cols = [c for c in ["original_row_count", "cleaned_row_count"] if c in dq_df.columns]
    if not cols:
        return None

    melted = dq_df.melt(
        id_vars="dataset",
        value_vars=cols,
        var_name="Stage",
        value_name="Row Count",
    )
    melted["Stage"] = melted["Stage"].map({
        "original_row_count": "Raw Rows",
        "cleaned_row_count": "Cleaned Rows",
    })

    fig = px.bar(
        melted,
        x="dataset",
        y="Row Count",
        color="Stage",
        barmode="group",
        color_discrete_map={
            "Raw Rows": "#475569",
            "Cleaned Rows": PRIMARY_VIOLET,
        },
    )
    fig.update_layout(xaxis_title="", yaxis_title="Rows")
    return _apply_clean_layout(fig, "Raw vs Cleaned Records by Dataset", height=340)


def empty_chart_placeholder(message: str = "No chart data available") -> None:
    """Render a styled empty-state banner when a chart has no data to display."""
    st.markdown(f'<div class="empty-state">📉 {message}</div>', unsafe_allow_html=True)
