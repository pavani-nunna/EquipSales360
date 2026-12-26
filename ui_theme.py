"""EquipSales360 visual design system.

Presentation-only: global CSS plus small HTML component builders (KPI cards,
status pills, record cards, tables, charts, empty states ...).

Nothing in this file touches the database, SQL, calculations or business rules.
All user-entered text is HTML-escaped before it is placed into markup.
"""
from html import escape as _escape
from urllib.parse import quote as _quote

import streamlit as st

# --------------------------------------------------------------------------
# Design tokens
# --------------------------------------------------------------------------
NAVY = "#101B2D"
NAVY_2 = "#18263B"
NAVY_3 = "#26364D"
CANVAS = "#F4F6F8"
CARD = "#FFFFFF"
ORANGE = "#F28C28"
ORANGE_DARK = "#D97706"
INK = "#172033"
MUTED = "#64748B"
LINE = "#E3E8EE"

# Consistent chart colours used across every module.
CHART_COLORS = [ORANGE, "#1F3A5F", "#4F7CAC", "#2A9D8F", "#94A3B8", "#D97706", "#7A8FB0"]

STAGE_COLORS = {
    "New": "#94A3B8",
    "Contacted": "#4F7CAC",
    "Qualified": "#1F3A5F",
    "Proposal": "#F28C28",
    "Negotiation": "#D97706",
    "Won": "#2A9D8F",
    "Lost": "#D64545",
}

# --------------------------------------------------------------------------
# Icons (24x24 line icons, stroke = currentColor)
# --------------------------------------------------------------------------
_ICONS = {
    "dashboard": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
    "map": '<path d="M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z"/><path d="M15 5.764v15"/><path d="M9 3.236v15"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "clipboard": '<rect width="8" height="4" x="8" y="2" rx="1" ry="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="m9 14 2 2 4-4"/>',
    "truck": '<path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "scale": '<path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="M7 21h10"/><path d="M12 3v18"/><path d="M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"/>',
    "trending": '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
    "briefcase": '<path d="M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/><rect width="20" height="14" x="2" y="6" rx="2"/>',
    "wrench": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    "compass": '<circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>',
    "chart": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    "rupee": '<path d="M6 3h12"/><path d="M6 8h12"/><path d="m6 13 8.5 8"/><path d="M6 13h3"/><path d="M9 13c6.667 0 6.667-10 0-10"/>',
    "check": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "calendar": '<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M16 2v4"/><path d="M8 2v4"/><path d="M3 10h18"/>',
    "pin": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
    "layers": '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/>',
    "filter": '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>',
    "activity": '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
    "sparkles": '<path d="M9.94 14.06 8 20l-1.94-5.94L0 12l6.06-2.06L8 4l1.94 5.94L16 12z" transform="translate(3 0)"/><path d="M19 3v4"/><path d="M21 5h-4"/>',
    "gauge": '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
    "store": '<path d="m2 7 4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7"/><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4"/><path d="M2 7h20"/><path d="M22 7v3a2 2 0 0 1-2 2a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 16 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 12 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 8 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 4 12a2 2 0 0 1-2-2V7"/>',
    "calculator": '<rect width="16" height="20" x="4" y="2" rx="2"/><line x1="8" x2="16" y1="6" y2="6"/><line x1="16" x2="16" y1="14" y2="18"/><path d="M16 10h.01"/><path d="M12 10h.01"/><path d="M8 10h.01"/><path d="M12 14h.01"/><path d="M8 14h.01"/><path d="M12 18h.01"/><path d="M8 18h.01"/>',
    "route": '<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>',
    "heart": '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
    "message": '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>',
    "archive": '<rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/>',
    "layout": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M9 21V9"/>',
    "bot": '<path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/>',
    "inbox": '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
}

# Module title -> icon (used by the page headers and sidebar).
_MODULE_ICONS = {
    "Dashboard": "dashboard",
    "Territory Intelligence": "map",
    "Customers & Leads": "users",
    "Site Assessment": "clipboard",
    "Equipment Library": "truck",
    "Equipment Recommendation": "target",
    "Equipment Comparison": "scale",
    "Productivity & ROI": "trending",
    "Sales Management": "briefcase",
    "After-Sales": "wrench",
    "Field Activities Management": "compass",
    "Reports": "chart",
}
# Sidebar order (must match the order of the navigation radio in app.py).
_LEGACY_NAV = list(_MODULE_ICONS.values())
_NAV_ORDER = list(_LEGACY_NAV)
_NAV_GROUPS = {}


def set_navigation(icon_names):
    """Set the sidebar icon order (must match the order of the navigation radio)."""
    global _NAV_ORDER, _NAV_GROUPS
    _NAV_ORDER = list(icon_names)
    _NAV_GROUPS = {}


def set_navigation_groups(groups):
    """Several sidebar radios, each with its own icon order: {widget_key: [icon names]} (Streamlit >= 1.39 adds .st-key-<key>)."""
    global _NAV_GROUPS
    _NAV_GROUPS = {k: list(v) for k, v in groups.items()}


def icon_svg(name, size=20, stroke=2):
    """Return an inline SVG for a named line icon."""
    body = _ICONS.get(name, _ICONS["layers"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{stroke}" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>'
    )


def _icon_mask_url(name):
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
        "stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
        + _ICONS[name].replace('"', "'")
        + "</svg>"
    )
    return "url(\"data:image/svg+xml," + _quote(svg) + "\")"


_SB = '[data-testid="stSidebar"]'
_OPTS = (
    f'{_SB} [role="radiogroup"] > label',          # older Streamlit (baseweb)
    f'{_SB} [data-testid="stRadioOption"]',        # newer Streamlit
)


def _opt(suffix=""):
    return ", ".join(f"{o}{suffix}" for o in _OPTS)


def _sidebar_nav_css():
    css = f"""
{_SB} [data-testid="stRadio"] [data-testid="stWidgetLabel"] {{ padding: 0 8px; }}
{_SB} [data-testid="stRadio"] [data-testid="stWidgetLabel"] p {{
  font-size: 10.5px !important; font-weight: 700 !important; letter-spacing: .16em; color: #7487a3 !important; text-transform: uppercase; margin: 10px 0 6px;
}}
{_SB} [role="radiogroup"] {{ gap: 3px; }}
{_SB} [role="radiogroup"] > div {{ width: 100%; }}
{_opt()} {{
  position: relative; display: flex; align-items: center; gap: 12px; width: 100%;
  padding: 10px 12px 10px 14px; margin: 0; border-radius: 10px; cursor: pointer;
  transition: background .15s ease;
}}
{_SB} [role="radiogroup"] > label > div:first-child,
{_SB} [data-testid="stRadioOption"] > div > div:first-child:not([data-testid="stMarkdownContainer"]) {{ display: none !important; }}
{_opt("::before")} {{
  content: ""; flex: 0 0 18px; width: 18px; height: 18px; background-color: #8396b1;
  -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat; -webkit-mask-size: contain; mask-size: contain;
  -webkit-mask-position: center; mask-position: center;
}}
{_opt(" p")} {{ color: #C3CEDD !important; font-size: 14px; font-weight: 550; line-height: 1.25; margin: 0; }}
{_opt(":hover")} {{ background: var(--eq-navy-3); }}
{_opt(":hover p")} {{ color: #fff !important; }}
{_opt(":has(input:checked)")} {{ background: var(--eq-navy-2); box-shadow: inset 3px 0 0 var(--eq-orange); }}
{_opt(":has(input:checked)::before")} {{ background-color: var(--eq-orange); }}
{_opt(":has(input:checked) p")} {{ color: #fff !important; font-weight: 700; }}
"""
    scopes = [(f".st-key-{k} ", icons) for k, icons in _NAV_GROUPS.items()] if _NAV_GROUPS else [("", _NAV_ORDER)]
    for scope, icons in scopes:
        for index, name in enumerate(icons, start=1):
            url = _icon_mask_url(name)
            css += (
                f'{_SB} {scope}[role="radiogroup"] > label:nth-of-type({index})::before, '
                f'{_SB} {scope}[role="radiogroup"] > div:nth-of-type({index}) > [data-testid="stRadioOption"]::before '
                f"{{ -webkit-mask-image: {url}; mask-image: {url}; }}\n"
            )
    return css



# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
class Raw(str):
    """Marks a string as trusted HTML (already escaped / built by this module)."""


def esc(value, default="—"):
    """Escape a value for HTML; empty values become *default*."""
    if isinstance(value, Raw):
        return str(value)
    if value is None or (isinstance(value, str) and not value.strip()):
        return _escape(str(default))
    return _escape(str(value))


def _html(markup):
    """Collapse markup to one line so Markdown never treats it as a code block."""
    return "".join(line.strip() for line in markup.splitlines())


def render(markup):
    """Render trusted HTML."""
    st.markdown(_html(markup), unsafe_allow_html=True)


def money(value, decimals=0):
    try:
        return f"₹{float(value or 0):,.{decimals}f}"
    except (TypeError, ValueError):
        return "₹0"


# Status -> pill tone ------------------------------------------------------
_TONES = {
    # lead stages
    "New": "neutral", "Contacted": "info", "Qualified": "navy",
    "Proposal": "brand", "Negotiation": "warning", "Won": "success", "Lost": "danger",
    # project status
    "Identified": "neutral", "Planning": "info", "Active": "success", "Completed": "success",
    # field activity status
    "Planned": "info", "Follow-up Required": "warning", "Cancelled": "danger",
    # follow-ups
    "Overdue": "danger", "Due today": "warning", "Due in next 7 days": "info",
    # satisfaction
    "Very satisfied": "success", "Satisfied": "success", "Neutral": "neutral",
    "Dissatisfied": "warning", "Very dissatisfied": "danger", "Not recorded": "neutral",
}


def plural(count, word):
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def pill(text, tone=None):
    """Small status badge. *tone* defaults from the text (stage/status names)."""
    tone = tone or _TONES.get(str(text), "neutral")
    return Raw(f'<span class="eq-pill eq-pill-{tone}">{esc(text)}</span>')


def _pills(items):
    return "".join(str(p if isinstance(p, Raw) else pill(p)) for p in items if p)


# --------------------------------------------------------------------------
# CSS
# --------------------------------------------------------------------------
_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
  --eq-navy: #101B2D; --eq-navy-2: #18263B; --eq-navy-3: #26364D;
  --eq-orange: #F28C28; --eq-orange-d: #D97706;
  --eq-ink: #172033; --eq-muted: #64748B; --eq-line: #E3E8EE;
  --eq-canvas: #F4F6F8; --eq-card: #FFFFFF;
  --eq-green: #1E8E63; --eq-red: #C93A3A; --eq-amber: #B7791F; --eq-blue: #2F6DB5;
  --eq-shadow: 0 1px 2px rgba(16,27,45,.04), 0 4px 14px rgba(16,27,45,.05);
  --eq-shadow-lg: 0 2px 4px rgba(16,27,45,.05), 0 10px 26px rgba(16,27,45,.09);
  --eq-radius: 14px;
  --eq-font: Inter, "Source Sans", "Source Sans Pro", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}
[class^="eq-"], [class*=" eq-"], table.eq-table, table.eq-compare { font-family: var(--eq-font); }

/* ---------- Base ---------- */
html, body, .stApp, [data-testid="stAppViewContainer"] {
  background: var(--eq-canvas) !important;
  color: var(--eq-ink);
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stDecoration"], footer, [data-testid="stStatusWidget"] { display: none !important; }
[data-testid="stMainBlockContainer"], .block-container {
  max-width: 1480px;
  padding: 1.6rem 2.2rem 3.5rem !important;
}
[data-testid="stMarkdownContainer"] p, label, input, textarea, button, select {
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
}
[data-testid="stHeaderActionElements"] { display: none !important; }
hr { border: 0 !important; border-top: 1px solid var(--eq-line) !important; margin: 1.6rem 0 !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--eq-muted) !important; font-size: 12.5px; }

h1, h2, h3, h4 { color: var(--eq-ink) !important; letter-spacing: -.02em; font-family: Inter, sans-serif; }
h2, [data-testid="stMarkdownContainer"] h2 { font-size: 1.25rem !important; font-weight: 700 !important; }
h3, [data-testid="stMarkdownContainer"] h3 { font-size: 1.05rem !important; font-weight: 700 !important; padding: .4rem 0 .3rem !important; }

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"] {
  background: var(--eq-navy) !important;
  border-right: 1px solid #1c2b43;
}
[data-testid="stSidebar"] > div:first-child { background: var(--eq-navy) !important; }
[data-testid="stSidebarUserContent"] { padding-top: .6rem; }
[data-testid="stSidebar"] * { color: #E6ECF4; }
[data-testid="stSidebarCollapseButton"] button, [data-testid="stSidebarCollapsedControl"] button { color: #9fb0c7 !important; }

.eq-brand { display: flex; align-items: center; gap: 12px; padding: 6px 8px 18px; margin-bottom: 6px; border-bottom: 1px solid #1f3049; }
.eq-brand-mark { flex: 0 0 42px; height: 42px; border-radius: 11px; display: grid; place-items: center;
  background: linear-gradient(145deg, #F7A04A, #E27A10); color: #101B2D !important; box-shadow: 0 6px 16px rgba(242,140,40,.35); }
.eq-brand-mark svg { stroke: #101B2D; }
.eq-brand-name { font-size: 19px; font-weight: 800; letter-spacing: -.03em; color: #fff !important; line-height: 1.1; }
.eq-brand-name b { color: var(--eq-orange); font-weight: 800; }
.eq-brand-tag { font-size: 11px; color: #8fa1ba !important; margin-top: 3px; line-height: 1.3; }

SIDEBAR_NAV_RULES
.eq-side-foot { margin: 22px 8px 4px; padding-top: 14px; border-top: 1px solid #1f3049; font-size: 11px; color: #70829d !important; line-height: 1.5; }

/* ---------- Page headers ---------- */
.eq-hero {
  position: relative; overflow: hidden; display: flex; align-items: center; justify-content: space-between; gap: 24px;
  padding: 28px 32px; margin: 0 0 22px; border-radius: 18px; color: #fff;
  background: linear-gradient(115deg, #101B2D 0%, #172a45 60%, #223a5a 100%);
  box-shadow: var(--eq-shadow-lg);
}
.eq-hero::after { content: ""; position: absolute; right: -60px; top: -120px; width: 280px; height: 280px; border-radius: 50%; border: 38px solid rgba(242,140,40,.16); pointer-events: none; }
.eq-hero-eyebrow { color: #FFB56B; font-size: 11px; font-weight: 700; letter-spacing: .18em; text-transform: uppercase; margin-bottom: 10px; }
.eq-hero h1 { color: #fff !important; font-size: clamp(26px, 3vw, 34px) !important; font-weight: 800 !important; letter-spacing: -.035em !important; margin: 0 0 6px !important; padding: 0 !important; line-height: 1.1 !important; }
.eq-hero-sub { color: #BFCCDD; font-size: 14px; }
.eq-hero-side { position: relative; z-index: 1; text-align: right; min-width: 150px; }
.eq-hero-date { font-size: 13px; color: #BFCCDD; }
.eq-hero-date b { display: block; font-size: 20px; color: #fff; font-weight: 700; letter-spacing: -.02em; }

.eq-page-head { display: flex; align-items: center; gap: 16px; margin: 0 0 20px; padding: 0 0 18px; border-bottom: 1px solid var(--eq-line); }
.eq-page-icon { flex: 0 0 54px; height: 54px; border-radius: 14px; display: grid; place-items: center;
  background: linear-gradient(145deg, #18263B, #101B2D); color: var(--eq-orange); box-shadow: 0 6px 16px rgba(16,27,45,.18); }
.eq-page-meta { color: var(--eq-orange-d); font-size: 11px; font-weight: 700; letter-spacing: .15em; text-transform: uppercase; margin-bottom: 3px; }
.eq-page-head h1.eq-page-title { color: var(--eq-ink) !important; font-size: clamp(22px, 2.4vw, 30px) !important; font-weight: 800 !important; letter-spacing: -.035em !important; line-height: 1.12 !important; margin: 0 !important; padding: 0 !important; }
.eq-page-sub { color: var(--eq-muted); font-size: 14px; margin: 5px 0 0; line-height: 1.45; }
.eq-page-meta { margin: 0 !important; }
[data-testid="stSidebarNav"], [data-testid="stSidebarNavItems"] { display: none !important; }
.eq-page-index { margin-left: auto; align-self: flex-start; font-size: 12px; font-weight: 700; color: var(--eq-muted); background: #fff; border: 1px solid var(--eq-line); padding: 5px 11px; border-radius: 999px; }

/* ---------- Section headings ---------- */
.eq-section { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; margin: 30px 0 14px; }
.eq-section-left { display: flex; align-items: center; gap: 12px; }
.eq-section-num { flex: 0 0 28px; height: 28px; border-radius: 8px; display: grid; place-items: center; background: #FFF1E0; color: var(--eq-orange-d); font-weight: 800; font-size: 13px; }
.eq-section h2.eq-section-title { padding: 0 !important; margin: 0 !important; font-size: 17px !important; font-weight: 750; letter-spacing: -.02em; color: var(--eq-ink); margin: 0; }
.eq-section-sub { font-size: 12.5px; color: var(--eq-muted); margin: 2px 0 0; }
.eq-subhead { font-size: 13px; font-weight: 700; color: var(--eq-ink); margin: 4px 0 10px; letter-spacing: -.01em; }
.eq-form-section { display: flex; align-items: center; gap: 10px; font-size: 12px; font-weight: 750; letter-spacing: .1em; text-transform: uppercase; color: var(--eq-navy-3); margin: 8px 0 10px; }
.eq-form-section::after { content: ""; flex: 1; height: 1px; background: var(--eq-line); }
.eq-form-section i { width: 6px; height: 6px; border-radius: 2px; background: var(--eq-orange); display: inline-block; }

/* ---------- KPI cards ---------- */
.eq-kpi-grid { display: grid; gap: 16px; margin: 0 0 8px; }
.eq-kpi-grid.c2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.eq-kpi-grid.c3 { grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }
.eq-kpi-grid.c4 { grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); }
.eq-kpi-grid.c5 { grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); }
.eq-kpi-grid.c5 .eq-kpi { flex-direction: column; gap: 10px; }
.eq-kpi-grid.c5 .eq-kpi-icon { flex: 0 0 auto; width: 44px; }
.eq-kpi-grid { margin-bottom: 18px; }
.eq-kpi {
  position: relative; display: flex; gap: 14px; align-items: flex-start; padding: 18px 18px 16px;
  background: var(--eq-card); border: 1px solid var(--eq-line); border-radius: var(--eq-radius); box-shadow: var(--eq-shadow);
  transition: box-shadow .18s ease, transform .18s ease; min-width: 0;
}
.eq-kpi:hover { box-shadow: var(--eq-shadow-lg); transform: translateY(-1px); }
.eq-kpi-icon { flex: 0 0 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; background: #FFF1E0; color: var(--eq-orange-d); }
.eq-kpi.t-success .eq-kpi-icon { background: #E6F5EE; color: var(--eq-green); }
.eq-kpi.t-danger .eq-kpi-icon { background: #FBEAEA; color: var(--eq-red); }
.eq-kpi.t-warning .eq-kpi-icon { background: #FFF4DB; color: var(--eq-amber); }
.eq-kpi.t-info .eq-kpi-icon { background: #E8F0FA; color: var(--eq-blue); }
.eq-kpi.t-navy .eq-kpi-icon { background: #E9EDF3; color: var(--eq-navy-3); }
.eq-kpi-body { min-width: 0; flex: 1; }
.eq-kpi-value { font-size: clamp(19px, 1.65vw, 25px); font-weight: 800; letter-spacing: -.03em; color: var(--eq-navy); line-height: 1.15; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.eq-kpi-label { font-size: 13px; color: var(--eq-muted); font-weight: 550; margin-top: 3px; }
.eq-kpi-sub { font-size: 12px; margin-top: 6px; color: var(--eq-muted); }
.eq-kpi-sub.up { color: var(--eq-green); font-weight: 650; }
.eq-kpi-sub.down { color: var(--eq-red); font-weight: 650; }

/* native st.metric (still used in a few places) */
[data-testid="stMetric"] { background: #fff; border: 1px solid var(--eq-line); border-radius: var(--eq-radius); padding: 16px 18px; box-shadow: var(--eq-shadow); }
[data-testid="stMetricLabel"] p { color: var(--eq-muted) !important; font-size: 13px !important; font-weight: 550 !important; }
[data-testid="stMetricValue"] { color: var(--eq-navy) !important; font-weight: 800 !important; letter-spacing: -.03em; }

/* ---------- Cards / panels ---------- */
.eq-card { background: var(--eq-card); border: 1px solid var(--eq-line); border-radius: var(--eq-radius); box-shadow: var(--eq-shadow); padding: 20px 22px; margin: 0 0 14px; }
.eq-card-title { font-size: 14.5px; font-weight: 750; color: var(--eq-ink); letter-spacing: -.01em; margin: 0 0 2px; }
.eq-card-sub { font-size: 12.5px; color: var(--eq-muted); margin: 0 0 14px; }
.eq-card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 14px; }

/* record cards */
.eq-record { background: var(--eq-card); border: 1px solid var(--eq-line); border-left: 4px solid var(--eq-orange); border-radius: var(--eq-radius); box-shadow: var(--eq-shadow); padding: 18px 22px 16px; margin: 0 0 14px; }
.eq-record-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; margin-bottom: 14px; flex-wrap: wrap; }
.eq-record-id { font-size: 11px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--eq-orange-d); margin-bottom: 3px; }
.eq-record-title { font-size: 17px; font-weight: 750; letter-spacing: -.02em; color: var(--eq-ink); line-height: 1.25; }
.eq-record-sub { font-size: 13px; color: var(--eq-muted); margin-top: 2px; }
.eq-badges { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.eq-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px 24px; }
.eq-field-l { font-size: 10.5px; font-weight: 700; letter-spacing: .09em; text-transform: uppercase; color: #8693A6; margin-bottom: 3px; }
.eq-field-v { font-size: 14px; color: var(--eq-ink); font-weight: 550; word-break: break-word; }
.eq-text-blocks { display: grid; gap: 10px; margin-top: 14px; }
.eq-text-block { background: #F8FAFC; border: 1px solid #EDF1F5; border-radius: 10px; padding: 10px 14px; }
.eq-text-block .eq-field-v { font-weight: 450; font-size: 13.5px; line-height: 1.55; color: #334155; white-space: pre-wrap; }

/* ---------- Pills ---------- */
.eq-pill { display: inline-flex; align-items: center; gap: 5px; padding: 3px 10px; border-radius: 999px; font-size: 11.5px; font-weight: 700; white-space: nowrap; line-height: 1.5; border: 1px solid transparent; }
.eq-pill::before { content: ""; width: 6px; height: 6px; border-radius: 50%; background: currentColor; opacity: .85; }
.eq-pill-success { background: #E6F5EE; color: #17714E; border-color: #CBEBDC; }
.eq-pill-danger { background: #FBEAEA; color: #A62D2D; border-color: #F3CFCF; }
.eq-pill-warning { background: #FFF4DB; color: #8A5A0B; border-color: #F6E2AE; }
.eq-pill-info { background: #E8F0FA; color: #245A96; border-color: #CFE0F4; }
.eq-pill-navy { background: #E9EDF3; color: #26364D; border-color: #D5DCE7; }
.eq-pill-brand { background: #FFF1E0; color: #B45F07; border-color: #FBD9B0; }
.eq-pill-neutral { background: #F1F4F8; color: #526173; border-color: #E3E8EE; }
.eq-chip { display: inline-block; padding: 3px 10px; margin: 2px 4px 2px 0; border-radius: 8px; background: #FFF1E0; color: #B45F07; font-size: 12px; font-weight: 650; }

/* ---------- Tables ---------- */
.eq-table-wrap { overflow-x: auto; background: #fff; border: 1px solid var(--eq-line); border-radius: var(--eq-radius); box-shadow: var(--eq-shadow); margin: 0 0 14px; }
table.eq-table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
table.eq-table thead th { background: #F8FAFC; color: #6B7A90; font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; text-align: left; padding: 13px 16px; border-bottom: 1px solid var(--eq-line); white-space: nowrap; }
table.eq-table tbody td { padding: 11px 16px; border-bottom: 1px solid #EEF1F5; color: var(--eq-ink); vertical-align: middle; }
table.eq-table tbody tr:last-child td { border-bottom: 0; }
table.eq-table tbody tr:hover td { background: #FBFCFD; }
table.eq-table td.num, table.eq-table th.num { text-align: right; font-variant-numeric: tabular-nums; }
table.eq-table td.strong { font-weight: 650; }
.eq-table-foot { font-size: 12px; color: var(--eq-muted); padding: 10px 16px; border-top: 1px solid var(--eq-line); background: #FAFBFC; }
.eq-sub { display: block; font-size: 12px; color: var(--eq-muted); font-weight: 450; margin-top: 2px; }

/* ---------- Charts (pure CSS) ---------- */
.eq-bars { display: grid; gap: 13px; }
.eq-bar-row { display: grid; grid-template-columns: minmax(88px, 34%) 1fr auto; gap: 12px; align-items: center; }
.eq-bar-label { font-size: 13px; color: #334155; font-weight: 550; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.eq-bar-track { height: 10px; background: #EDF1F5; border-radius: 999px; overflow: hidden; }
.eq-bar-fill { height: 100%; border-radius: 999px; background: var(--eq-orange); }
.eq-bar-val { font-size: 13px; font-weight: 700; color: var(--eq-navy); font-variant-numeric: tabular-nums; text-align: right; white-space: nowrap; }
.eq-bar-val small { color: var(--eq-muted); font-weight: 500; margin-left: 6px; }

.eq-cols { display: flex; align-items: flex-end; gap: 10px; height: 190px; padding: 6px 4px 0; }
.eq-col { flex: 1; min-width: 0; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; height: 100%; gap: 6px; }
.eq-col-bars { flex: 1; width: 100%; display: flex; align-items: flex-end; justify-content: center; gap: 4px; }
.eq-col-bar { width: 42%; max-width: 22px; border-radius: 6px 6px 2px 2px; min-height: 2px; }
.eq-col-label { font-size: 11px; color: var(--eq-muted); font-weight: 600; }
.eq-legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: 12px; color: var(--eq-muted); margin-top: 12px; }
.eq-legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }

.eq-donut-wrap { display: flex; align-items: center; gap: 22px; flex-wrap: wrap; }
.eq-donut { position: relative; width: 150px; height: 150px; border-radius: 50%; flex: 0 0 150px; }
.eq-donut::after { content: ""; position: absolute; inset: 24px; border-radius: 50%; background: #fff; }
.eq-donut-center { position: absolute; inset: 0; z-index: 1; display: grid; place-content: center; text-align: center; }
.eq-donut-center b { font-size: 24px; font-weight: 800; color: var(--eq-navy); letter-spacing: -.03em; line-height: 1; }
.eq-donut-center span { font-size: 11px; color: var(--eq-muted); margin-top: 4px; }
.eq-donut-legend { display: grid; gap: 8px; flex: 1; min-width: 150px; }
.eq-donut-legend div { display: flex; align-items: center; justify-content: space-between; gap: 12px; font-size: 13px; color: #334155; }
.eq-donut-legend i { width: 10px; height: 10px; border-radius: 3px; display: inline-block; margin-right: 8px; }
.eq-donut-legend b { font-variant-numeric: tabular-nums; color: var(--eq-navy); }

.eq-progress { margin: 6px 0 4px; }
.eq-progress-top { display: flex; justify-content: space-between; font-size: 12.5px; color: var(--eq-muted); margin-bottom: 8px; font-weight: 550; }
.eq-progress-top b { color: var(--eq-navy); font-weight: 750; }
.eq-progress-track { height: 12px; background: #EDF1F5; border-radius: 999px; overflow: hidden; }
.eq-progress-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #F28C28, #D97706); }
.eq-progress-fill.green { background: linear-gradient(90deg, #35B084, #1E8E63); }
.eq-split { display: flex; height: 14px; border-radius: 999px; overflow: hidden; background: #EDF1F5; }

/* ---------- Stage strip ---------- */
.eq-stage-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(118px, 1fr)); gap: 12px; margin: 0 0 14px; }
.eq-stage { background: #fff; border: 1px solid var(--eq-line); border-top: 4px solid var(--c, #94A3B8); border-radius: 12px; padding: 12px 14px; box-shadow: var(--eq-shadow); }
.eq-stage-name { font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--eq-muted); }
.eq-stage-count { font-size: 24px; font-weight: 800; color: var(--eq-navy); letter-spacing: -.03em; margin-top: 4px; line-height: 1.1; }
.eq-stage-val { font-size: 12px; color: var(--eq-muted); margin-top: 2px; }

/* ---------- Notes, empty states, checklists, steps, feed ---------- */
.eq-note { display: flex; gap: 12px; align-items: flex-start; padding: 13px 16px; margin: 0 0 18px; border-radius: 12px; font-size: 13px; line-height: 1.55; background: #EEF4FB; border: 1px solid #D5E3F4; color: #27456B; }
.eq-note svg { flex: 0 0 18px; margin-top: 2px; }
.eq-note.warn { background: #FFF7E6; border-color: #F5E0AD; color: #7A4F08; }
.eq-note.brand { background: #FFF4E6; border-color: #FAD8AE; color: #8A4B06; }
.eq-empty { text-align: center; padding: 38px 24px; background: #fff; border: 1.5px dashed #D3DBE5; border-radius: var(--eq-radius); margin: 0 0 14px; }
.eq-empty-icon { width: 54px; height: 54px; border-radius: 16px; background: #F1F4F8; color: #8A98AB; display: grid; place-items: center; margin: 0 auto 14px; }
.eq-empty-title { font-size: 15px; font-weight: 700; color: var(--eq-ink); }
.eq-empty-text { font-size: 13px; color: var(--eq-muted); max-width: 440px; margin: 6px auto 0; line-height: 1.5; }

.eq-check { list-style: none; margin: 0; padding: 0; display: grid; gap: 11px; }
.eq-check li { display: flex; gap: 12px; align-items: flex-start; font-size: 13.5px; line-height: 1.55; color: #334155; }
.eq-check li svg { flex: 0 0 18px; margin-top: 2px; color: var(--eq-orange-d); }

.eq-steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; }
.eq-step { background: #fff; border: 1px solid var(--eq-line); border-radius: var(--eq-radius); padding: 16px 18px; box-shadow: var(--eq-shadow); }
.eq-step-n { width: 30px; height: 30px; border-radius: 9px; background: var(--eq-navy); color: var(--eq-orange); font-weight: 800; font-size: 14px; display: grid; place-items: center; margin-bottom: 10px; }
.eq-step-text { font-size: 13px; color: #475569; line-height: 1.5; }

.eq-feed { display: grid; gap: 0; }
.eq-feed-item { display: flex; gap: 14px; align-items: flex-start; padding: 12px 0; border-bottom: 1px solid #EEF1F5; }
.eq-feed-item:last-child { border-bottom: 0; padding-bottom: 0; }
.eq-feed-dot { flex: 0 0 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; background: #FFF1E0; color: var(--eq-orange-d); }
.eq-feed-dot.info { background: #E8F0FA; color: var(--eq-blue); }
.eq-feed-dot.navy { background: #E9EDF3; color: var(--eq-navy-3); }
.eq-feed-main { flex: 1; min-width: 0; }
.eq-feed-title { font-size: 13.5px; font-weight: 650; color: var(--eq-ink); }
.eq-feed-sub { font-size: 12.5px; color: var(--eq-muted); margin-top: 2px; }
.eq-feed-date { font-size: 12px; color: #8693A6; white-space: nowrap; }

/* ---------- Equipment catalogue / recommendation / comparison ---------- */
.eq-equip-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 18px; margin: 0 0 14px; }
.eq-equip { background: #fff; border: 1px solid var(--eq-line); border-radius: 16px; box-shadow: var(--eq-shadow); overflow: hidden; display: flex; flex-direction: column; transition: box-shadow .18s ease, transform .18s ease; }
.eq-equip:hover { box-shadow: var(--eq-shadow-lg); transform: translateY(-2px); }
.eq-equip-banner { position: relative; height: 104px; padding: 16px 18px; background: linear-gradient(120deg, #101B2D 0%, #1c3250 100%); color: var(--eq-orange); display: flex; justify-content: space-between; align-items: flex-start; overflow: hidden; }
.eq-equip-banner::after { content: ""; position: absolute; right: -30px; bottom: -60px; width: 150px; height: 150px; border-radius: 50%; border: 22px solid rgba(242,140,40,.14); }
.eq-equip-banner svg { opacity: .95; }
.eq-equip-cat { position: relative; z-index: 1; align-self: flex-end; font-size: 11px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: #FFD2A1; }
.eq-equip-body { padding: 16px 18px 18px; display: flex; flex-direction: column; gap: 12px; flex: 1; }
.eq-equip-brand { font-size: 11px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--eq-orange-d); }
.eq-equip-name { font-size: 19px; font-weight: 800; letter-spacing: -.025em; color: var(--eq-ink); line-height: 1.2; margin-top: 2px; }
.eq-equip-app { font-size: 13px; color: #475569; line-height: 1.5; }
.eq-specs { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.eq-spec { background: #F8FAFC; border: 1px solid #EDF1F5; border-radius: 10px; padding: 9px 12px; }
.eq-spec-l { font-size: 10.5px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #8693A6; }
.eq-spec-v { font-size: 15px; font-weight: 750; color: var(--eq-navy); margin-top: 2px; letter-spacing: -.01em; }
.eq-spec-v.na { color: #A3AFBF; font-weight: 550; font-size: 13px; }
.eq-equip-note { font-size: 12px; color: var(--eq-muted); border-top: 1px dashed var(--eq-line); padding-top: 10px; line-height: 1.5; }

.eq-rank { display: flex; gap: 18px; background: #fff; border: 1px solid var(--eq-line); border-radius: 16px; box-shadow: var(--eq-shadow); padding: 20px 22px; margin: 0 0 16px; }
.eq-rank.top { border-color: #F7C58F; box-shadow: 0 0 0 3px rgba(242,140,40,.12), var(--eq-shadow); }
.eq-rank-badge { flex: 0 0 46px; height: 46px; border-radius: 13px; background: var(--eq-navy); color: #fff; font-weight: 800; font-size: 18px; display: grid; place-items: center; }
.eq-rank.top .eq-rank-badge { background: linear-gradient(145deg, #F7A04A, #E27A10); color: #101B2D; }
.eq-rank-main { flex: 1; min-width: 0; }
.eq-rank-head { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; align-items: flex-start; margin-bottom: 12px; }
.eq-rank-score { min-width: 190px; }

.eq-compare-wrap { overflow-x: auto; background: #fff; border: 1px solid var(--eq-line); border-radius: 16px; box-shadow: var(--eq-shadow); margin-bottom: 14px; }
table.eq-compare { width: 100%; border-collapse: collapse; table-layout: fixed; min-width: 560px; }
table.eq-compare th, table.eq-compare td { padding: 14px 18px; border-bottom: 1px solid #EEF1F5; text-align: left; vertical-align: top; font-size: 13.5px; }
table.eq-compare tr:last-child td { border-bottom: 0; }
table.eq-compare td.rowlabel { width: 170px; background: #F8FAFC; color: #6B7A90; font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; vertical-align: middle; }
table.eq-compare thead th { background: linear-gradient(120deg, #101B2D, #1c3250); color: #fff; padding: 18px; border-bottom: 0; }
table.eq-compare thead th:first-child { background: #101B2D; }
.eq-cmp-brand { font-size: 10.5px; letter-spacing: .12em; text-transform: uppercase; color: #FFB56B; font-weight: 700; }
.eq-cmp-name { font-size: 17px; font-weight: 800; letter-spacing: -.02em; margin-top: 2px; color: #fff; }
.eq-cmp-val { font-size: 16px; font-weight: 750; color: var(--eq-navy); }
.eq-cmp-val.na { font-size: 13px; color: #A3AFBF; font-weight: 550; }
.eq-cmp-bar { height: 6px; border-radius: 999px; background: #EDF1F5; margin-top: 8px; overflow: hidden; }
.eq-cmp-bar i { display: block; height: 100%; background: #94A3B8; border-radius: 999px; }
.eq-cmp-hi .eq-cmp-bar i { background: var(--eq-orange); }
.eq-cmp-tag { display: inline-block; font-size: 10px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; background: #FFF1E0; color: #B45F07; padding: 2px 7px; border-radius: 6px; margin-left: 8px; vertical-align: 2px; }

/* ---------- Streamlit widgets ---------- */
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label { color: #334155 !important; font-weight: 600 !important; font-size: 13px !important; }
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"] { border-radius: 10px !important; background: #fff !important; }
[data-baseweb="input"], [data-baseweb="textarea"] { border: 1px solid #D5DDE7 !important; transition: border-color .15s ease, box-shadow .15s ease; }
[data-baseweb="base-input"] { border-color: transparent !important; }
[data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within { border-color: var(--eq-orange) !important; box-shadow: 0 0 0 3px rgba(242,140,40,.18) !important; }
[data-baseweb="select"] > div:first-child { border-radius: 10px !important; border: 1px solid #D5DDE7 !important; background: #fff !important; min-height: 42px; }
[data-baseweb="select"] > div:first-child:focus-within { border-color: var(--eq-orange) !important; box-shadow: 0 0 0 3px rgba(242,140,40,.18) !important; }
[data-testid="stNumberInput"] button { border-radius: 8px; }
[data-testid="stDateInput"] [data-baseweb="input"] { min-height: 42px; }
[data-baseweb="tag"] { background: #FFF1E0 !important; color: #B45F07 !important; border-radius: 8px !important; }
[data-baseweb="tag"] span { color: #B45F07 !important; }
[data-testid="stSlider"] [role="slider"] { background: var(--eq-orange) !important; }
[data-testid="stCheckbox"] label span, [data-testid="stRadio"] label p { color: #334155; }
[data-testid="stMain"] [data-testid="stRadio"] [role="radiogroup"] label { background: #fff; border: 1px solid #DCE3EB; border-radius: 10px; padding: 8px 14px; margin-right: 8px; }
[data-testid="stMain"] [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) { border-color: var(--eq-orange); background: #FFF6EC; }

/* forms */
[data-testid="stForm"] { background: #fff; border: 1px solid var(--eq-line) !important; border-radius: 16px !important; padding: 24px 26px 18px !important; box-shadow: var(--eq-shadow); }

/* buttons */
.stButton > button, [data-testid="stFormSubmitButton"] > button, [data-testid="stDownloadButton"] > button {
  border-radius: 10px !important; font-weight: 700 !important; font-size: 14px !important; padding: .5rem 1.15rem !important;
  border: 1px solid #D5DDE7 !important; background: #fff !important; color: var(--eq-navy) !important; transition: all .15s ease; box-shadow: 0 1px 2px rgba(16,27,45,.05);
}
.stButton > button:hover, [data-testid="stDownloadButton"] > button:hover { border-color: var(--eq-orange) !important; color: var(--eq-orange-d) !important; background: #FFFAF4 !important; }
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button, [data-testid="stBaseButton-primary"] {
  background: var(--eq-orange) !important; border-color: var(--eq-orange) !important; color: #fff !important; box-shadow: 0 4px 12px rgba(242,140,40,.32);
}
.stButton > button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] > button:hover, [data-testid="stBaseButton-primary"]:hover {
  background: var(--eq-orange-d) !important; border-color: var(--eq-orange-d) !important; color: #fff !important;
}
.stButton > button[kind="primary"] p, [data-testid="stFormSubmitButton"] > button p { color: #fff !important; }

/* tabs (older: button[role=tab] / newer: div[role=tab]) */
[data-testid="stTabs"] > div[data-orientation="horizontal"] { border-bottom: 1px solid var(--eq-line) !important; box-shadow: none !important; }
[data-testid="stTabs"] [role="tablist"] { gap: 4px; border-bottom: 0 !important; box-shadow: none !important; margin-bottom: 0; }
[data-testid="stTabs"] [role="tab"] { height: auto; padding: 12px 18px !important; border-radius: 10px 10px 0 0; color: var(--eq-muted); position: relative; }
[data-testid="stTabs"] [role="tab"] p { font-size: 14px; font-weight: 650; color: inherit !important; }
[data-testid="stTabs"] [role="tab"]:hover { color: var(--eq-ink); background: rgba(16,27,45,.04); }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { color: var(--eq-orange-d) !important; background: rgba(242,140,40,.07); }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] p { color: var(--eq-orange-d) !important; }
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: var(--eq-orange) !important; height: 3px; border-radius: 3px 3px 0 0; }
[data-testid="stTabs"] .react-aria-SelectionIndicator { background: var(--eq-orange) !important; height: 3px !important; border-radius: 3px 3px 0 0; bottom: 0; }
[data-testid="stTabs"] [data-baseweb="tab-border"] { background: transparent !important; }

/* containers, expanders, alerts, dataframes */
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .eq-card-anchor),
[data-testid="stVerticalBlock"]:has(> .element-container .eq-card-anchor),
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"] > .element-container .eq-card-anchor) {
  background: #fff; border: 1px solid var(--eq-line) !important; border-left: 4px solid var(--eq-orange) !important; border-radius: 16px !important;
  box-shadow: var(--eq-shadow); padding: 6px 12px 12px !important; margin-bottom: 14px;
}
.eq-card-anchor { display: none; }
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .eq-card-anchor) .eq-record,
[data-testid="stVerticalBlockBorderWrapper"] .eq-card-anchor ~ .eq-record { border: 0; border-radius: 0; box-shadow: none; padding: 12px 10px 4px; margin: 0; background: transparent; }
[data-testid="stExpander"] { background: #fff; border: 1px solid var(--eq-line) !important; border-radius: 12px !important; box-shadow: var(--eq-shadow); }
[data-testid="stExpander"] summary { font-weight: 650; }
[data-testid="stAlert"] { border-radius: 12px; border: 1px solid var(--eq-line); }
[data-testid="stDataFrame"] { border: 1px solid var(--eq-line); border-radius: var(--eq-radius); overflow: hidden; box-shadow: var(--eq-shadow); }
[data-testid="stProgress"] > div > div > div > div { background: var(--eq-orange) !important; }

/* ---------- Responsive ---------- */
@media (max-width: 1100px) {
  [data-testid="stMainBlockContainer"], .block-container { padding: 1.2rem 1.2rem 3rem !important; }
  .eq-hero { padding: 22px 22px; }
  .eq-hero-side { display: none; }
}
@media (max-width: 760px) {
  .eq-page-index { display: none; }
  .eq-bar-row { grid-template-columns: minmax(70px, 38%) 1fr auto; }
  .eq-rank { flex-direction: column; }
  [data-testid="stForm"] { padding: 16px 14px 12px !important; }
}
/* Sidebar select boxes: dark text on white so the chosen value is readable */
[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] *,
[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="combobox"],
[data-testid="stSidebar"] [data-testid="stSelectbox"] input { color: #172033 !important; -webkit-text-fill-color: #172033 !important; opacity: 1 !important; }
[data-testid="stSidebar"] [data-testid="stSelectbox"] label p { color: #9fb0c8 !important; font-size: 12px !important; }
</style>
"""


def apply_dashboard_theme(nav_icons=None, nav_groups=None):
    """Apply the shared EquipSales360 design system to every module.

    *nav_icons* optionally replaces the sidebar icon order (used by the AI
    platform shell, which has a different navigation from the legacy app).
    """
    set_navigation(nav_icons or _LEGACY_NAV)
    if nav_groups:
        set_navigation_groups(nav_groups)
    st.markdown(_CSS.replace("SIDEBAR_NAV_RULES", _sidebar_nav_css()), unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Layout components
# --------------------------------------------------------------------------
def render_sidebar_brand():
    """Brand block at the top of the navigation sidebar."""
    st.sidebar.markdown(
        _html(
            f"""
            <div class="eq-brand">
              <div class="eq-brand-mark">{icon_svg("gear", 24, 2.2)}</div>
              <div>
                <div class="eq-brand-name">Equip<b>Sales</b>360</div>
                <div class="eq-brand-tag">Equipment Application &amp; Sales Intelligence</div>
              </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_sidebar_footer():
    st.sidebar.markdown(
        '<div class="eq-side-foot">EquipSales360 · Sales engineering workspace<br>'
        "Figures reflect records entered in this application.</div>",
        unsafe_allow_html=True,
    )


def render_dashboard_header():
    """Branded Dashboard hero."""
    from datetime import date

    today = date.today()
    render(
        f"""
        <section class="eq-hero">
          <div>
            <div class="eq-hero-eyebrow">Executive overview</div>
            <h1>EquipSales360</h1>
            <div class="eq-hero-sub">Equipment application, customer intelligence &amp; sales decision support</div>
          </div>
          <div class="eq-hero-side">
            <div class="eq-hero-date">Today<b>{today.strftime('%d %b %Y')}</b></div>
          </div>
        </section>
        """
    )


def render_module_header(title, subtitle, module_number, icon):
    """Consistent page heading for every module (signature unchanged)."""
    key = _MODULE_ICONS.get(title)
    if key is None:  # titles such as "After-Sales & Customer Relationship"
        for name, ico in _MODULE_ICONS.items():
            if title.startswith(name.split(" ")[0]):
                key = ico
                break
    glyph = icon_svg(key, 26, 1.9) if key else f'<span style="font-size:24px">{esc(icon)}</span>'
    render(
        f"""
        <section class="eq-page-head">
          <div class="eq-page-icon">{glyph}</div>
          <div>
            <div class="eq-page-meta">EquipSales360 · Module {esc(module_number)}</div>
            <h1 class="eq-page-title">{esc(title)}</h1>
            <div class="eq-page-sub">{esc(subtitle)}</div>
          </div>
          <div class="eq-page-index">{esc(module_number)} / 11</div>
        </section>
        """
    )


def page_header(title, subtitle, icon="layers", eyebrow="EquipSales360 AI", badge=None):
    """Generic page heading used by the AI platform modules."""
    badge_html = f'<div class="eq-page-index">{esc(badge)}</div>' if badge else ""
    render(
        f"""
        <section class="eq-page-head">
          <div class="eq-page-icon">{icon_svg(icon, 26, 1.9)}</div>
          <div>
            <div class="eq-page-meta">{esc(eyebrow)}</div>
            <h1 class="eq-page-title">{esc(title)}</h1>
            <div class="eq-page-sub">{esc(subtitle)}</div>
          </div>
          {badge_html}
        </section>
        """
    )


def demo_banner(text="DEMONSTRATION DATA - fictional company, simulated and illustrative figures. Not real business data."):
    render(f'<div class="eq-note brand">{icon_svg("alert", 18)}<div><b>{esc(text)}</b></div></div>')


_LABEL_TONES = {
    "Actual": "success", "Verified": "success", "Based on supplied source": "info",
    "Estimated": "warning", "Assumed": "warning", "Sample information": "neutral",
    "Unverified": "danger", "Demonstration (simulated)": "brand", "Simulated": "brand",
    "Fact": "success", "Assumption": "warning", "Estimate": "warning",
}


def label_pill(text):
    """Pill for a data-provenance label (Actual / Estimated / Simulated ...)."""
    return pill(text, _LABEL_TONES.get(str(text), "neutral"))


def section_header(title, subtitle=None, number=None):
    """Section title with an optional number badge and sub-line."""
    badge = f'<div class="eq-section-num">{esc(number)}</div>' if number is not None else ""
    sub = f'<div class="eq-section-sub">{esc(subtitle)}</div>' if subtitle else ""
    render(
        f"""
        <div class="eq-section">
          <div class="eq-section-left">{badge}
            <div><h2 class="eq-section-title">{esc(title)}</h2>{sub}</div>
          </div>
        </div>
        """
    )


def subhead(text):
    render(f'<div class="eq-subhead">{esc(text)}</div>')


def form_section(text):
    """Section divider used inside forms (replaces in-form subheaders)."""
    render(f'<div class="eq-form-section"><i></i>{esc(text)}</div>')


def note(text, kind="info"):
    """Callout for static guidance and disclaimers. kind: info | warn | brand."""
    ico = "alert" if kind == "warn" else "file"
    cls = "" if kind == "info" else f" {kind}"
    render(f'<div class="eq-note{cls}">{icon_svg(ico, 18)}<div>{esc(text)}</div></div>')


def empty_state(title, text="", icon="inbox"):
    render(
        f"""
        <div class="eq-empty">
          <div class="eq-empty-icon">{icon_svg(icon, 26, 1.7)}</div>
          <div class="eq-empty-title">{esc(title)}</div>
          <div class="eq-empty-text">{esc(text, '')}</div>
        </div>
        """
    )


# --------------------------------------------------------------------------
# Data components
# --------------------------------------------------------------------------
def kpi(label, value, icon="chart", tone="default", sub=None, sub_tone=None):
    """Build one KPI card (HTML string)."""
    sub_html = ""
    if sub:
        cls = f" {sub_tone}" if sub_tone in ("up", "down") else ""
        sub_html = f'<div class="eq-kpi-sub{cls}">{esc(sub)}</div>'
    tone_cls = "" if tone == "default" else f" t-{tone}"
    return (
        f'<div class="eq-kpi{tone_cls}"><div class="eq-kpi-icon">{icon_svg(icon, 22, 1.9)}</div>'
        f'<div class="eq-kpi-body"><div class="eq-kpi-value">{esc(value)}</div>'
        f'<div class="eq-kpi-label">{esc(label)}</div>{sub_html}</div></div>'
    )


def kpi_grid(cards, cols=4):
    """Render a responsive grid of KPI cards built with :func:`kpi`."""
    render(f'<div class="eq-kpi-grid c{cols}">{"".join(cards)}</div>')


def fields_html(fields):
    cells = "".join(
        f'<div><div class="eq-field-l">{esc(label)}</div><div class="eq-field-v">{esc(value)}</div></div>'
        for label, value in fields
    )
    return f'<div class="eq-fields">{cells}</div>'


def text_blocks_html(blocks):
    items = "".join(
        f'<div class="eq-text-block"><div class="eq-field-l">{esc(label)}</div>'
        f'<div class="eq-field-v">{esc(value)}</div></div>'
        for label, value in blocks
    )
    return f'<div class="eq-text-blocks">{items}</div>' if items else ""


def record_card_html(title, record_id=None, subtitle=None, badges=(), fields=(), blocks=(), accent=None, extra="", anchor=False):
    """Return the HTML of a CRM-style record card."""
    rid = f'<div class="eq-record-id">{esc(record_id)}</div>' if record_id else ""
    sub = f'<div class="eq-record-sub">{esc(subtitle)}</div>' if subtitle else ""
    style = f' style="border-left-color:{accent}"' if accent else ""
    marker = '<span class="eq-card-anchor"></span>' if anchor else ""
    return _html(
        f"""
        {marker}<div class="eq-record"{style}>
          <div class="eq-record-head">
            <div>{rid}<div class="eq-record-title">{esc(title)}</div>{sub}</div>
            <div class="eq-badges">{_pills(badges)}</div>
          </div>
          {fields_html(fields) if fields else ""}
          {text_blocks_html(blocks)}
          {extra}
        </div>
        """
    )


def record_card(*args, **kwargs):
    st.markdown(record_card_html(*args, **kwargs), unsafe_allow_html=True)


def table_html(headers, rows, num_cols=(), strong_cols=(0,), footer=None):
    """HTML table. Cell values are escaped unless wrapped in Raw / pill()."""
    head = "".join(
        f'<th class="{"num" if i in num_cols else ""}">{esc(h)}</th>' for i, h in enumerate(headers)
    )
    body = ""
    for row in rows:
        cells = ""
        for i, value in enumerate(row):
            cls = []
            if i in num_cols:
                cls.append("num")
            if i in strong_cols:
                cls.append("strong")
            cells += f'<td class="{" ".join(cls)}">{esc(value)}</td>'
        body += f"<tr>{cells}</tr>"
    foot = f'<div class="eq-table-foot">{esc(footer)}</div>' if footer else ""
    return _html(
        f'<div class="eq-table-wrap"><table class="eq-table"><thead><tr>{head}</tr></thead>'
        f"<tbody>{body}</tbody></table>{foot}</div>"
    )


def table(headers, rows, **kwargs):
    st.markdown(table_html(headers, rows, **kwargs), unsafe_allow_html=True)


def cell_with_sub(main, sub):
    """Table cell with a muted second line."""
    return Raw(f'{esc(main)}<span class="eq-sub">{esc(sub)}</span>')


def bars_html(items, color=None, show_pct=False):
    """Horizontal bars. items: list of (label, value, display_text[, colour])."""
    if not items:
        return ""
    peak = max((float(i[1]) for i in items), default=0) or 1
    total = sum(float(i[1]) for i in items) or 1
    rows = []
    for position, item in enumerate(items):
        label, value, shown = item[0], float(item[1]), item[2]
        fill = item[3] if len(item) > 3 else (color or CHART_COLORS[0])
        width = max(value / peak * 100, 1.5 if value > 0 else 0)
        pct = f"<small>{value / total * 100:.0f}%</small>" if show_pct else ""
        rows.append(
            f'<div class="eq-bar-row"><div class="eq-bar-label" title="{esc(label)}">{esc(label)}</div>'
            f'<div class="eq-bar-track"><div class="eq-bar-fill" style="width:{width:.1f}%;background:{fill}"></div></div>'
            f'<div class="eq-bar-val">{esc(shown)}{pct}</div></div>'
        )
    return f'<div class="eq-bars">{"".join(rows)}</div>'


def columns_chart_html(labels, series, colors=None, legend=None):
    """Grouped vertical bars. series: list of value lists (same length as labels)."""
    colors = colors or CHART_COLORS
    peak = max((max(s) if s else 0) for s in series) or 1
    cols = ""
    for index, label in enumerate(labels):
        bars = "".join(
            f'<div class="eq-col-bar" title="{esc(label)}: {s[index]:,.0f}" '
            f'style="height:{max(s[index] / peak * 100, 1.5 if s[index] > 0 else 0):.1f}%;background:{colors[n % len(colors)]}"></div>'
            for n, s in enumerate(series)
        )
        cols += f'<div class="eq-col"><div class="eq-col-bars">{bars}</div><div class="eq-col-label">{esc(label)}</div></div>'
    leg = ""
    if legend:
        leg = '<div class="eq-legend">' + "".join(
            f'<span><i style="background:{colors[n % len(colors)]}"></i>{esc(name)}</span>'
            for n, name in enumerate(legend)
        ) + "</div>"
    return f'<div class="eq-cols">{cols}</div>{leg}'


def donut_html(items, center_value, center_label):
    """Donut chart. items: list of (label, value, colour)."""
    total = sum(float(v) for _, v, _ in items)
    if total <= 0:
        return ""
    angle, stops = 0.0, []
    for _, value, color in items:
        sweep = float(value) / total * 360
        if sweep > 0:
            stops.append(f"{color} {angle:.2f}deg {angle + sweep:.2f}deg")
        angle += sweep
    legend = "".join(
        f'<div><span><i style="background:{c}"></i>{esc(l)}</span><b>{esc(f"{float(v):g}")}</b></div>'
        for l, v, c in items if float(v) > 0
    )
    return (
        f'<div class="eq-donut-wrap"><div class="eq-donut" style="background:conic-gradient({", ".join(stops)})">'
        f'<div class="eq-donut-center"><b>{esc(center_value)}</b><span>{esc(center_label)}</span></div></div>'
        f'<div class="eq-donut-legend">{legend}</div></div>'
    )


def progress_html(percent, label, right_text=None, tone=None):
    pct = min(max(float(percent), 0.0), 100.0)
    right = esc(right_text) if right_text is not None else f"{percent:.1f}%"
    cls = " green" if tone == "green" else ""
    return (
        f'<div class="eq-progress"><div class="eq-progress-top"><span>{esc(label)}</span><b>{right}</b></div>'
        f'<div class="eq-progress-track"><div class="eq-progress-fill{cls}" style="width:{pct:.1f}%"></div></div></div>'
    )


def stage_strip_html(stage_data):
    """stage_data: list of (stage, count, value_text)."""
    cells = "".join(
        f'<div class="eq-stage" style="--c:{STAGE_COLORS.get(stage, "#94A3B8")}">'
        f'<div class="eq-stage-name">{esc(stage)}</div><div class="eq-stage-count">{esc(count)}</div>'
        f'<div class="eq-stage-val">{esc(value)}</div></div>'
        for stage, count, value in stage_data
    )
    return f'<div class="eq-stage-strip">{cells}</div>'


def panel(inner_html, title=None, subtitle=None):
    """Wrap trusted inner HTML in a white card with an optional title."""
    head = ""
    if title:
        sub = f'<div class="eq-card-sub">{esc(subtitle)}</div>' if subtitle else '<div style="height:12px"></div>'
        head = f'<div class="eq-card-title">{esc(title)}</div>{sub}'
    st.markdown(_html(f'<div class="eq-card">{head}{inner_html}</div>'), unsafe_allow_html=True)


def checklist(items, title=None, subtitle=None):
    """Card with a check-marked list (used for review points / assumptions)."""
    lis = "".join(f"<li>{icon_svg('check', 18)}<span>{esc(i)}</span></li>" for i in items)
    panel(f'<ul class="eq-check">{lis}</ul>', title, subtitle)


def steps(items):
    cells = "".join(
        f'<div class="eq-step"><div class="eq-step-n">{n}</div><div class="eq-step-text">{esc(text)}</div></div>'
        for n, text in enumerate(items, 1)
    )
    render(f'<div class="eq-steps">{cells}</div>')


def feed_html(entries):
    """entries: list of (icon, kind, title, subtitle, date_text)."""
    if not entries:
        return ""
    rows = "".join(
        f'<div class="eq-feed-item"><div class="eq-feed-dot {kind}">{icon_svg(ico, 17)}</div>'
        f'<div class="eq-feed-main"><div class="eq-feed-title">{esc(title)}</div>'
        f'<div class="eq-feed-sub">{esc(sub)}</div></div><div class="eq-feed-date">{esc(when)}</div></div>'
        for ico, kind, title, sub, when in entries
    )
    return f'<div class="eq-feed">{rows}</div>'


def csv_bytes(headers, rows):
    """Build CSV bytes (UTF-8 with BOM so Excel opens ₹ and accents correctly)."""
    import csv
    import io

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return ("﻿" + buffer.getvalue()).encode("utf-8")
