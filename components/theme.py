"""Visual theme: one stylesheet shared by every page.

Colours come from :mod:`config` so the CSS, the Plotly figures, and
``.streamlit/config.toml`` stay in agreement. Containers whose key starts
with ``card_`` are drawn as white cards; nothing here affects behaviour.
"""

from __future__ import annotations

import config

_CSS = """
<style>
:root {
  --ink: %(ink)s; --muted: %(muted)s; --line: %(line)s;
  --surface: %(surface)s; --canvas: %(canvas)s; --accent: %(accent)s;
  --positive: %(positive)s; --accent-soft: #EAF1FD;
  --shadow: 0 1px 2px rgba(29,37,48,.04), 0 6px 20px rgba(29,37,48,.04);
}
[data-testid="stHeader"] { background: var(--canvas); }
[data-testid="stMainBlockContainer"] {
  max-width: 1480px; padding: 4rem 2.25rem 2rem; }
.page-title { font-size: 1.75rem !important; font-weight: 650 !important;
  letter-spacing: -.022em; color: var(--ink); margin: 0; padding: 0 !important; }
.page-sub { color: var(--muted); margin: .3rem 0 .4rem !important;
  max-width: 90ch; font-size: .95rem !important; }
.section-title { font-size: 1rem !important; font-weight: 620 !important;
  padding: 0 !important; line-height: 1.35 !important; color: var(--ink);
  letter-spacing: -.01em; margin: 0; }
.section-sub { font-size: .84rem !important; color: var(--muted); margin: .1rem 0 0; }
/* Cards */
[class*="st-key-card_"] { background: var(--surface);
  border: 1px solid var(--line); border-radius: 16px;
  padding: 1.1rem 1.2rem; box-shadow: var(--shadow); }
div[data-testid="stMetric"] { background: var(--surface);
  border: 1px solid var(--line); border-radius: 14px; padding: .8rem .95rem; }
[class*="st-key-card_"] div[data-testid="stMetric"] {
  background: var(--canvas); border-color: transparent; border-radius: 12px;
  padding: .6rem .75rem; }
div[data-testid="stMetric"] label { color: var(--muted); }
div[data-testid="stMetric"] label * { white-space: normal;
  overflow: visible; }
div[data-testid="stMetricValue"], div[data-testid="stMetricValue"] * {
  color: var(--ink); white-space: normal; overflow-wrap: anywhere;
  line-height: 1.25; font-variant-numeric: tabular-nums; }
div[data-testid="stAlertContainer"] { border-radius: 12px; font-size: .88rem; }
/* Sidebar */
.brand { display: flex; gap: .7rem; align-items: center;
  margin-bottom: .8rem; }
.brand svg { flex: none; }
.brand-name { font-weight: 650; letter-spacing: -.015em; color: var(--ink);
  line-height: 1.2; }
.side-label { font-size: .75rem; font-weight: 600; color: var(--muted);
  margin: .4rem 0 0; }
.st-key-nav [role="radiogroup"] { gap: 2px; width: 100%%; }
.st-key-nav, .st-key-nav [data-testid="stRadio"],
.st-key-nav [role="radiogroup"] > div { width: 100%% !important; }
.st-key-nav label > div > div:has(+ [data-testid="stMarkdownContainer"]) {
  display: none; }
.st-key-nav [role="radiogroup"] label { width: 100%%; margin: 0;
  padding: .48rem .7rem; border-radius: 10px; cursor: pointer;
  transition: background .12s ease; }
.st-key-nav [role="radiogroup"] label:hover { background: rgba(29,37,48,.05); }
.st-key-nav [role="radiogroup"] label:has(input:checked) {
  background: var(--accent-soft); }
.st-key-nav [role="radiogroup"] label:has(input:checked) p {
  color: var(--accent); font-weight: 600; }
.st-key-nav [role="radiogroup"] label:has(input:focus-visible) {
  outline: 2px solid var(--accent); outline-offset: 1px; }
/* Map legend */
.map-legend { display: flex; flex-wrap: wrap; gap: .3rem 1rem;
  font-size: .78rem; color: var(--muted); }
.map-legend span { display: inline-flex; align-items: center; gap: .4rem; }
.map-legend i { width: 1.1rem; height: 0; border-top: 3px solid var(--c); }
.map-legend i.dash { border-top-style: dashed; border-top-width: 2px; }
.map-legend i.ring { width: .6rem; height: .6rem; border: 2px solid var(--c);
  border-radius: 50%%; }
.map-legend i.checked { background: #CFE0FB; }
.map-legend i.now { background: var(--c); }
.map-legend i.diamond { width: .55rem; height: .55rem; border: 0;
  background: var(--c); transform: rotate(45deg); }
/* Route itinerary */
.stops { list-style: none; margin: .2rem 0 .8rem; padding: 0; }
.stops li { position: relative; margin: 0; padding: 0 0 .95rem 2rem;
  color: var(--ink); font-size: .92rem; line-height: 1.35; }
.stops li::before { content: ""; position: absolute; left: .66rem; top: 1rem;
  bottom: -.2rem; width: 2px; background: var(--accent); opacity: .35; }
.stops li:last-child { padding-bottom: 0; }
.stops li:last-child::before { display: none; }
.stops .dot { position: absolute; left: .37rem; top: .28rem; width: .7rem;
  height: .7rem; border-radius: 50%%; background: var(--surface);
  border: 2px solid var(--accent); box-sizing: border-box; }
.stops .end { left: 0; top: 0; width: 1.4rem; height: 1.4rem; border: 0;
  color: #fff; font-size: .72rem; font-weight: 700; display: grid;
  place-items: center; background: var(--ink); }
.stops .end.start { background: var(--positive); }
.stops small { display: block; color: var(--muted); font-size: .78rem; }
/* Compact lists and algorithm cards */
.rows { margin: 0; }
.row { padding: .6rem 0; border-top: 1px solid var(--line); font-size: .9rem;
  color: var(--ink); line-height: 1.35; }
.row:first-child { border-top: 0; }
.row small { display: block; color: var(--muted); font-size: .78rem; }
.algo { display: grid; gap: .9rem; margin-bottom: .6rem;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); }
.algo.cols-3 { grid-template-columns: repeat(3, 1fr); }
.algo.cols-4 { grid-template-columns: repeat(4, 1fr); }
.algo > div { background: var(--surface); border: 1px solid var(--line);
  border-radius: 14px; padding: 1rem 1.1rem; }
.algo b { display: flex; align-items: center; gap: .5rem; color: var(--ink); }
.algo i { width: .6rem; height: .6rem; border-radius: 50%%; }
.algo p { margin: .35rem 0 0; font-size: .86rem; color: var(--muted); }
.algo .ms { font-family: "Material Symbols Rounded"; font-weight: 400;
  font-size: 1.2rem; line-height: 1; color: var(--accent);
  font-feature-settings: "liga"; white-space: nowrap; }
.algo .big { font-size: 1.6rem; font-weight: 640; color: var(--ink);
  letter-spacing: -.02em; margin-top: .3rem; line-height: 1.2;
  font-variant-numeric: tabular-nums; }
.algo.stats .big { margin-top: 0; }
.algo .badge { font-size: .72rem; font-weight: 600; color: #0A6B4A;
  background: #E4F5EE; border-radius: 99px; padding: .1rem .5rem; }
.group-title { font-size: 1.25rem !important; font-weight: 640 !important;
  letter-spacing: -.015em; color: var(--ink); margin: 1.4rem 0 .9rem !important;
  padding: 0 !important; }
.app-footer { margin-top: 2rem; padding-top: 1rem; font-size: .78rem;
  color: var(--muted); border-top: 1px solid var(--line); }
@media (max-width: 1360px) {
  [class*="st-key-split_"] > [data-testid="stLayoutWrapper"]
    > [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
  [class*="st-key-split_"] > [data-testid="stLayoutWrapper"]
    > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    flex: 1 1 100%%; min-width: 100%%; }
}
@media (max-width: 1000px) {
  .algo.cols-3, .algo.cols-4 { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 640px) {
  .algo.cols-3, .algo.cols-4 { grid-template-columns: 1fr; }
  [data-testid="stMainBlockContainer"] { padding: 4rem 1rem 1.5rem; }
  .page-title { font-size: 1.45rem !important; }
  [class*="st-key-card_"] { padding: .9rem; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
"""


def stylesheet() -> str:
    """Return the application stylesheet with the palette filled in."""
    return _CSS % {
        "ink": config.INK_COLOR,
        "muted": config.MUTED_COLOR,
        "line": config.LINE_COLOR,
        "surface": config.SURFACE_COLOR,
        "canvas": config.CANVAS_COLOR,
        "accent": config.ACCENT_COLOR,
        "positive": config.POSITIVE_COLOR,
    }
