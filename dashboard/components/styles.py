"""
dashboard/components/styles.py
-------------------------------
Design System: Obsidian Dark & Electric Violet Bento UI for SupplyRisk Pro.

Inspired by modern AI analytics Bento dashboards:
  - Deep obsidian canvas (#0B0B0F)
  - Elevated dark cards (#12131A) with subtle borders (#232433) and 16px corners
  - Electric violet accent (#8B5CF6) & featured purple gradient cards
  - High-contrast lime green (#84CC16) & coral red (#EF4444) pill badges
  - Crisp white headings (#F8FAFC) and cool slate secondary text (#94A3B8)
"""

import streamlit as st

# ---------------------------------------------------------------------------
# Color constants (single source of truth for the design palette)
# ---------------------------------------------------------------------------
PRIMARY_VIOLET = "#8B5CF6"
PRIMARY_BLUE   = "#8B5CF6"   # Backward-compatible alias mapped to brand violet
LAVENDER_GLOW  = "#A78BFA"
LIGHT_BLUE     = "#1E1B4B"   # Deep indigo highlight surface
CRITICAL_RED   = "#EF4444"   # Coral red -> Critical / High Risk
WARNING_AMBER  = "#F59E0B"   # Amber -> Warning / Medium Risk
HEALTHY_GREEN  = "#84CC16"   # Vibrant lime green -> Healthy / Positive
NEUTRAL_GREY   = "#94A3B8"   # Cool slate -> Secondary text / Unavailable
TEXT_NAVY      = "#F8FAFC"   # Crisp white -> Headings & big KPI numbers
TEXT_BODY      = "#E2E8F0"   # Light slate -> Body text
TEXT_SECONDARY = "#94A3B8"   # Muted slate -> Labels & captions
BG_LIGHT       = "#0B0B0F"   # Obsidian canvas background
CARD_BG        = "#12131A"   # Elevated dark card background
BORDER_COLOR   = "#232433"   # Subtle card border

CSS_STRING = f"""
<style>

/* ── Global obsidian dark canvas & typography ────────────────────────────── */
.stApp, [data-testid="stAppViewContainer"] {{
    background-color: {BG_LIGHT};
    color: {TEXT_BODY};
    font-family: 'Inter', 'Segoe UI', Arial, sans-serif;
}}

[data-testid="stHeader"] {{
    background-color: transparent;
}}

.block-container {{
    padding-top: 2.6rem;
    padding-bottom: 2rem;
    max-width: 1440px;
}}

/* ── Headings, paragraphs, captions ──────────────────────────────────────── */
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] h5,
[data-testid="stMarkdownContainer"] h6 {{
    color: {TEXT_NAVY} !important;
    font-weight: 600;
    letter-spacing: -0.01em;
}}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label {{
    color: {TEXT_BODY} !important;
}}

[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p {{
    color: {TEXT_SECONDARY} !important;
    font-size: 0.82rem;
}}

/* ── Sidebar dark styling ────────────────────────────────────────────────── */
[data-testid="stSidebar"] {{
    background-color: #0F1016;
    border-right: 1px solid {BORDER_COLOR};
}}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] span,
[data-testid="stSidebar"] [role="radiogroup"] label,
[data-testid="stSidebar"] [role="radiogroup"] label p {{
    color: {TEXT_BODY} !important;
    font-weight: 500;
}}

[data-testid="stSidebar"] [role="radiogroup"] label[data-checked="true"] p {{
    color: {LAVENDER_GLOW} !important;
    font-weight: 700;
}}

/* ── Top SaaS Navigation Pill Buttons ────────────────────────────────────── */
.top-brand {{
    font-size: 1.35rem;
    font-weight: 700;
    color: #FFFFFF;
    letter-spacing: -0.02em;
}}
.top-brand span {{
    color: {LAVENDER_GLOW};
}}

/* Secondary buttons / inactive nav pills / date popover trigger */
.stButton > button[kind="secondary"],
[data-testid="stDownloadButton"] > button,
[data-testid="stPopover"] > button {{
    background-color: #14151E !important;
    color: #CBD5E1 !important;
    border: 1px solid #26283B !important;
    border-radius: 999px !important;
    font-weight: 600 !important;
    font-size: 0.83rem !important;
    white-space: nowrap !important;
    padding: 0.38rem 0.55rem !important;
}}

.stButton > button[kind="primary"] {{
    background-color: #FFFFFF !important;
    color: #0B0B0F !important;
    border: 1px solid #FFFFFF !important;
    border-radius: 999px !important;
    font-weight: 700 !important;
    font-size: 0.83rem !important;
    white-space: nowrap !important;
    box-shadow: 0 2px 12px rgba(255, 255, 255, 0.16);
    padding: 0.38rem 0.55rem !important;
}}
.stButton > button[kind="primary"]:hover {{
    background-color: #F1F5F9 !important;
    color: #0B0B0F !important;
}}

.stButton > button[kind="secondary"]:hover,
[data-testid="stDownloadButton"] > button:hover,
[data-testid="stPopover"] > button:hover {{
    border-color: {PRIMARY_VIOLET} !important;
    color: #FFFFFF !important;
    background-color: #1C1E2C !important;
}}

[data-baseweb="tab-list"] button[role="tab"] {{
    color: {TEXT_SECONDARY} !important;
    font-weight: 600;
}}
[data-baseweb="tab-list"] button[role="tab"][aria-selected="true"] {{
    color: {LAVENDER_GLOW} !important;
}}

[data-baseweb="select"] > div,
[data-baseweb="input"] > div {{
    background-color: {CARD_BG} !important;
    color: {TEXT_BODY} !important;
    border-color: {BORDER_COLOR} !important;
    border-radius: 10px !important;
}}
[data-baseweb="select"] span,
[data-baseweb="input"] input {{
    color: {TEXT_BODY} !important;
}}

[data-testid="stDataFrame"] {{
    background-color: {CARD_BG};
    border: 1px solid {BORDER_COLOR};
    border-radius: 14px;
}}

/* ── Page header block ───────────────────────────────────────────────────── */
.page-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.4rem 0 0.8rem 0;
    border-bottom: 1px solid {BORDER_COLOR};
    margin-bottom: 1.1rem;
}}
.page-header h1 {{
    color: #FFFFFF;
    font-size: 1.65rem;
    font-weight: 600;
    margin: 0;
}}
.page-header p {{
    color: {TEXT_SECONDARY};
    font-size: 0.88rem;
    margin: 0.2rem 0 0 0;
}}

/* ── Clickable Bento Card Containers & Circular ↗ Arrow Buttons ──────────── */
[class*="st-key-bento_card_"] {{
    background-color: {CARD_BG} !important;
    border: 1px solid {BORDER_COLOR} !important;
    border-radius: 16px !important;
    padding: 1.05rem 1.2rem !important;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25);
    margin-bottom: 0.4rem;
    transition: border-color 0.2s ease;
}}
[class*="st-key-bento_card_"]:hover {{
    border-color: #3B3E58 !important;
}}

[class*="st-key-arrow_btn_"] {{
    flex-shrink: 0 !important;
}}
[class*="st-key-arrow_btn_"] button {{
    width: 30px !important;
    height: 30px !important;
    min-height: 30px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    background-color: #181924 !important;
    color: #CBD5E1 !important;
    border: 1px solid #2A2C3E !important;
    font-size: 0.85rem !important;
    line-height: 1 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
}}
[class*="st-key-arrow_btn_"] button:hover {{
    border-color: {PRIMARY_VIOLET} !important;
    background-color: #241F3D !important;
    color: #FFFFFF !important;
}}

/* Wrap Plotly charts inside matching Bento rounded frames */
[data-testid="stPlotlyChart"] {{
    background-color: {CARD_BG};
    border: 1px solid {BORDER_COLOR};
    border-radius: 16px;
    padding: 0.35rem;
    overflow: hidden;
}}

/* ── Bento Metric / KPI Card ─────────────────────────────────────────────── */
.metric-card {{
    background-color: {CARD_BG};
    border: 1px solid {BORDER_COLOR};
    border-radius: 16px;
    padding: 1.15rem 1.25rem;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25);
    margin-bottom: 0.8rem;
    transition: border-color 0.2s ease;
}}
.metric-card:hover {{
    border-color: #3B3E58;
}}
.metric-card-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.75rem;
}}
.metric-card .metric-label {{
    font-size: 0.84rem;
    color: {TEXT_SECONDARY};
    font-weight: 500;
}}
.arrow-circle {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 26px;
    height: 26px;
    border-radius: 50%;
    border: 1px solid #2A2C3E;
    color: #94A3B8;
    font-size: 0.78rem;
}}
.metric-value-row {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
    flex-wrap: wrap;
}}
.metric-card .metric-value {{
    font-size: 2.05rem;
    font-weight: 700;
    color: #FFFFFF;
    line-height: 1.1;
    letter-spacing: -0.02em;
}}
.metric-pill-positive {{
    background-color: #84CC16;
    color: #090D04;
    border-radius: 999px;
    padding: 0.18rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 700;
}}
.metric-pill-negative {{
    background-color: #EF4444;
    color: #FFFFFF;
    border-radius: 999px;
    padding: 0.18rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 700;
}}
.metric-pill-warning {{
    background-color: #F59E0B;
    color: #0B0B0F;
    border-radius: 999px;
    padding: 0.18rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 700;
}}
.metric-pill-neutral {{
    background-color: #1F2233;
    color: #CBD5E1;
    border-radius: 999px;
    padding: 0.18rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 600;
}}
.metric-card .metric-delta {{
    font-size: 0.8rem;
    color: {TEXT_SECONDARY};
    margin-top: 0.35rem;
}}
.metric-card .metric-help {{
    font-size: 0.74rem;
    color: #64748B;
    margin-top: 0.25rem;
}}

/* ── Bento Generic Dark Card ─────────────────────────────────────────────── */
.bento-card {{
    background-color: {CARD_BG};
    border: 1px solid {BORDER_COLOR};
    border-radius: 16px;
    padding: 1.2rem 1.3rem;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25);
    margin-bottom: 0.85rem;
}}
.bento-title {{
    font-size: 0.98rem;
    font-weight: 600;
    color: #F8FAFC;
    margin-bottom: 0.75rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
}}

/* ── Vibrant Purple Gradient Insights Card ───────────────────────────────── */
.insight-gradient-card {{
    background: linear-gradient(135deg, #5B21B6 0%, #7C3AED 55%, #8B5CF6 100%);
    border-radius: 18px;
    padding: 1.35rem 1.4rem;
    color: #FFFFFF;
    box-shadow: 0 10px 28px rgba(109, 40, 217, 0.35);
    min-height: 280px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}}
.insight-chip {{
    display: inline-block;
    background: rgba(255, 255, 255, 0.18);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 0.25);
    border-radius: 999px;
    padding: 0.22rem 0.7rem;
    font-size: 0.76rem;
    font-weight: 600;
    width: fit-content;
}}
.insight-headline {{
    font-size: 1.28rem;
    line-height: 1.42;
    font-weight: 500;
    color: #FFFFFF;
    margin: 1rem 0;
}}
.insight-highlight-pill {{
    border: 1.5px solid rgba(255, 255, 255, 0.8);
    border-radius: 999px;
    padding: 0.05rem 0.5rem;
    font-weight: 700;
}}
.insight-blocks {{
    display: flex;
    gap: 6px;
    margin-top: 0.6rem;
}}
.insight-block-on {{
    flex: 1;
    height: 16px;
    border-radius: 4px;
    background: #FFFFFF;
}}
.insight-block-off {{
    flex: 1;
    height: 16px;
    border-radius: 4px;
    background: rgba(255, 255, 255, 0.22);
}}

/* ── Segmented Comparison Bars ───────────────────────────────────────────── */
.seg-stack {{
    display: flex;
    flex-direction: column;
    gap: 5px;
    margin-top: 0.5rem;
}}
.seg-bar {{
    height: 11px;
    border-radius: 4px;
}}
.seg-green-on  {{ background: linear-gradient(90deg, #65A30D, #A3E635); }}
.seg-red-on    {{ background: linear-gradient(90deg, #DC2626, #F97316); }}
.seg-off       {{ background: #1E202E; }}

.callout-dark {{
    background-color: #181924;
    border: 1px solid #26283B;
    border-radius: 10px;
    padding: 0.65rem 0.8rem;
    font-size: 0.78rem;
    color: #CBD5E1;
    margin-top: 0.85rem;
    line-height: 1.35;
}}

/* ── Heatmap Grid Cells ──────────────────────────────────────────────────── */
.hm-grid {{
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 5px;
    margin: 0.5rem 0 0.8rem 0;
}}
.hm-cell {{
    height: 22px;
    border-radius: 5px;
}}
.hm-high   {{ background-color: #EF4444; }}
.hm-med    {{ background-color: #8B5CF6; }}
.hm-low    {{ background-color: #4C1D95; }}
.hm-muted  {{ background-color: #1A1B26; border: 1px solid #26283B; }}

/* ── Status badges ───────────────────────────────────────────────────────── */
.badge {{
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.02em;
}}
.badge-critical    {{ background-color: rgba(239, 68, 68, 0.16); color: #FCA5A5; border: 1px solid rgba(239, 68, 68, 0.45); }}
.badge-high        {{ background-color: rgba(239, 68, 68, 0.16); color: #FCA5A5; border: 1px solid rgba(239, 68, 68, 0.45); }}
.badge-warning     {{ background-color: rgba(245, 158, 11, 0.16); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.45); }}
.badge-medium      {{ background-color: rgba(245, 158, 11, 0.16); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.45); }}
.badge-healthy     {{ background-color: rgba(132, 204, 22, 0.16); color: #BEF264; border: 1px solid rgba(132, 204, 22, 0.45); }}
.badge-low         {{ background-color: rgba(132, 204, 22, 0.16); color: #BEF264; border: 1px solid rgba(132, 204, 22, 0.45); }}
.badge-unavailable {{ background-color: #1E202E; color: #94A3B8; border: 1px solid #2F3246; }}
.badge-neutral     {{ background-color: #1E202E; color: #94A3B8; border: 1px solid #2F3246; }}

/* ── Info / Placeholder / Empty / Error banners ──────────────────────────── */
.placeholder-banner {{
    background-color: #181929;
    border: 1px solid #312E81;
    border-radius: 10px;
    padding: 1rem 1.2rem;
    color: {LAVENDER_GLOW};
    font-size: 0.9rem;
    margin: 1rem 0;
}}

.empty-state {{
    text-align: center;
    padding: 2rem;
    color: {TEXT_SECONDARY};
    font-size: 0.95rem;
    background-color: {CARD_BG};
    border: 1px dashed {BORDER_COLOR};
    border-radius: 14px;
    margin: 1rem 0;
}}

.error-state {{
    background-color: rgba(239, 68, 68, 0.12);
    border: 1px solid rgba(239, 68, 68, 0.4);
    border-radius: 10px;
    padding: 1rem 1.2rem;
    color: #FCA5A5;
    font-size: 0.9rem;
    margin: 1rem 0;
}}

.info-box {{
    background-color: {CARD_BG};
    color: {TEXT_BODY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 14px;
    padding: 1rem 1.35rem;
    margin-bottom: 1rem;
}}

.freshness-chip {{
    display: inline-block;
    background-color: #181924;
    color: #CBD5E1;
    border: 1px solid {BORDER_COLOR};
    border-radius: 999px;
    padding: 0.2rem 0.7rem;
    font-size: 0.76rem;
    font-weight: 600;
}}

.section-divider {{
    border: none;
    border-top: 1px solid {BORDER_COLOR};
    margin: 1.1rem 0;
}}

/* ── Responsive layout adjustments for smaller screens ───────────────────── */
@media (max-width: 768px) {{
    .page-header h1 {{
        font-size: 1.3rem;
    }}
    .metric-card {{
        padding: 0.9rem 1rem;
    }}
    .metric-card .metric-value {{
        font-size: 1.55rem;
    }}
    .insight-gradient-card {{
        min-height: 220px;
    }}
}}

</style>
"""


def inject_styles() -> None:
    """Inject the shared Obsidian-Violet Bento CSS into the current Streamlit page."""
    st.markdown(CSS_STRING, unsafe_allow_html=True)


def get_css_string() -> str:
    """Return the CSS string for inspection or unit tests."""
    return CSS_STRING
