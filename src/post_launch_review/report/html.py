"""Self-contained HTML report (no JavaScript, strict CSP, light and dark).

Layout: a chart-blue field holding the finding, the key figures and the clipboard chart with
its triage tag; then, on white, why the verdict, what to do next, the targets table, the
before/after statistics, what customers said, the method and the family footer.
"""

from __future__ import annotations

from html import escape

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..engine import fmt
from ..models import Report, Result
from ..stats import effect_label
from .chart import TAG_SPACE, Geometry, clipboard
from .common import (
    BLUE,
    BLUE_DEEP,
    FIELD_INK_2,
    FIELD_RULE,
    GRID_MAJOR,
    GRID_MINOR,
    MONO,
    REPO,
    SANS,
    STATUS,
    STATUS_WORD,
    TOOL,
    TRIAGE,
    TRIAGE_INK,
    VERDICT_WORD,
    ZONE,
    ZONE_EDGE,
    figures,
    font_face_css,
    plural,
    post_days,
    pts,
    target_text,
    value,
)
from .presentation import enhance_report

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"
CHART_W = 640

LIGHT = {
    "paper": "#FFFFFF", "ink": "#111111", "ink-2": "#555555", "rule": "#E4E4E4",
    "field": BLUE, "field-ink": "#FFFFFF", "field-ink-2": FIELD_INK_2, "field-rule": FIELD_RULE,
    "board": BLUE_DEEP, "sheet": "#FFFFFF", "sheet-edge": "#D9E3EA", "gmin": GRID_MINOR,
    "gmaj": GRID_MAJOR, "zone": ZONE, "zone-edge": ZONE_EDGE, "srule": "#D5DEE5",
    "metal": "#C7CDD4", "metal-2": "#7D8794", "metal-3": "#E9EDF1", "string": "#1B1B1B",
    "hit": STATUS["hit"], "partial": STATUS["partial"], "miss": STATUS["miss"],
    "nodata": STATUS["no data"], "track": "#EEF2F5", "focus": "#111111", "panel": "#F6F8FA",
    "pos": "#15803D", "neg": "#B91C1C", "neu": "#D5DADF", "quote": "#0369A1",
}
DARK = {
    "paper": "#121212", "ink": "#F2F2F2", "ink-2": "#B8B8B8", "rule": "#2E2E2E",
    "field": "#0B4F78", "field-ink": "#FFFFFF", "field-ink-2": "#CFE3F2",
    "field-rule": "#3C7FA8", "board": "#062F48", "sheet": "#171C21", "sheet-edge": "#04131D",
    "gmin": "#1E2830", "gmaj": "#2A3A47", "zone": "#123247", "zone-edge": "#7CC4F2",
    "srule": "#2A333B", "metal": "#9AA3AD", "metal-2": "#5B646E", "metal-3": "#C3CAD1",
    "string": "#0A0A0A", "hit": "#4ADE80", "partial": "#FBBF24", "miss": "#F87171",
    "nodata": "#B8B8B8", "track": "#22282E", "focus": "#F2F2F2", "panel": "#1A1A1A",
    "pos": "#4ADE80", "neg": "#F87171", "neu": "#3A4148", "quote": "#7CC4F2",
}


def e(text: object) -> str:
    return escape(str(text), quote=True)


def _vars(tokens: dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in tokens.items())


def _css() -> str:
    dark = _vars(DARK)
    tags = "".join(f".tag-{k}{{fill:{TRIAGE[k]}}}.ti-{k}{{fill:{TRIAGE_INK[k]}}}"
                   for k in TRIAGE)
    return font_face_css() + f"""
:root{{{_vars(LIGHT)};color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark};color-scheme:dark}}}}
:root[data-theme=dark]{{{dark};color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 {SANS};
-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}}
a:focus-visible{{outline:2px solid var(--focus);outline-offset:2px;border-radius:2px}}
.mono,code{{font-family:{MONO};font-size:13px}}
.wrap{{width:min(1120px,100% - 2*max(5vw,16px));margin-inline:auto}}
.skip{{position:absolute;left:-9999px}}.skip:focus{{left:16px;top:16px;background:var(--paper);
padding:8px 12px;z-index:9}}
h1,h2,h3{{margin:0}}
h2{{font-size:24px;line-height:1.25;letter-spacing:-.01em;font-weight:700}}
h3{{font-size:16px;line-height:1.4;font-weight:700}}
p{{margin:0}}
.small{{font-size:13px;line-height:1.5;color:var(--ink-2)}}
.num{{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}}

/* The field: finding, figures and the clipboard. */
.band{{background:var(--field);color:var(--field-ink);padding:48px 0 56px;overflow:hidden}}
.lede{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,{CHART_W}px);gap:32px 56px;
align-items:start;grid-template-areas:"text chart" "figs chart"}}
.lede .text{{grid-area:text;min-width:0}}
.lede .figs{{grid-area:figs;min-width:0;align-self:end}}
.lede .chart{{grid-area:chart;min-width:0}}
.meta{{font-size:13px;color:var(--field-ink-2);overflow-wrap:anywhere}}
.meta .mono{{font-size:13px}}
h1{{font-size:52px;line-height:1.05;letter-spacing:-.02em;font-weight:800;margin:12px 0 20px;
max-width:14ch;text-wrap:balance}}
h1 .hero{{white-space:nowrap;text-decoration:underline;text-decoration-thickness:4px;
text-underline-offset:8px}}
.context{{max-width:52ch;color:var(--field-ink)}}
.figs{{display:grid;grid-template-columns:1fr 1fr;gap:0 32px;margin:0;padding:0}}
.figs div{{display:flex;flex-direction:column-reverse;justify-content:flex-end;
padding:14px 0 18px;border-top:1px solid var(--field-rule);min-width:0}}
.figs dd{{margin:0;font-size:48px;line-height:1;font-weight:800;letter-spacing:-.02em;
font-variant-numeric:tabular-nums}}
.figs dt{{font-size:13px;color:var(--field-ink-2);margin-top:8px}}
figure{{margin:0}}
.chart svg{{display:block;width:100%;height:auto;font-family:{SANS}}}
.chart figcaption{{margin-top:12px;font-size:13px;color:var(--field-ink-2);max-width:62ch}}
.board{{fill:var(--board)}}.paper{{fill:var(--sheet)}}.paper-edge{{fill:var(--sheet-edge)}}
.clip{{fill:var(--metal)}}.clip2{{fill:var(--metal-2)}}.clip3{{fill:var(--metal-3)}}
.gmin{{stroke:var(--gmin);stroke-width:1}}.gmaj{{stroke:var(--gmaj);stroke-width:1}}
.formt{{fill:var(--ink);font-weight:800}}.lab{{fill:var(--ink-2)}}
.val{{fill:var(--ink);font-weight:600}}.fline{{stroke:var(--ink);stroke-width:1}}
.zone{{fill:var(--zone)}}.tline{{stroke:var(--zone-edge);stroke-width:1.25;stroke-dasharray:5 4}}
.tlab{{fill:var(--zone-edge);font-weight:600;paint-order:stroke;stroke:var(--zone);
stroke-width:3px;stroke-linejoin:round}}
.trace{{stroke:var(--ink);stroke-width:1.75;fill:none;stroke-linejoin:round;stroke-linecap:round}}
.proj{{stroke:var(--partial);stroke-width:1.5;stroke-dasharray:2 3}}
.projl{{fill:var(--partial);font-weight:700;paint-order:stroke;stroke:var(--sheet);
stroke-width:4px;stroke-linejoin:round}}
.launch{{stroke:var(--ink);stroke-width:1.25;stroke-dasharray:3 4}}
.launchl{{fill:var(--ink);font-weight:700}}
.name{{fill:var(--ink);font-weight:700}}.sub{{fill:var(--ink-2)}}
.srule{{stroke:var(--srule);stroke-width:1}}
.s-hit,.s-held{{fill:var(--hit)}}.s-partial{{fill:var(--partial)}}
.s-miss,.s-breached{{fill:var(--miss)}}.s-no-data{{fill:var(--nodata)}}
.dot{{stroke:var(--sheet);stroke-width:2}}
.string{{stroke:var(--string);stroke-width:1.5;fill:none}}
.eyelet{{fill:var(--sheet);stroke:#8A6A2A;stroke-width:3}}
{tags}
.tagrule-keep,.tagrule-kill,.tagrule-undecided{{stroke:#FFFFFF;stroke-opacity:.5}}
.tagrule-iterate{{stroke:#111111;stroke-opacity:.35}}

/* Details on white. */
main section{{padding:72px 0 0}}
.lead-in{{max-width:70ch;margin-top:8px;color:var(--ink-2)}}
.why{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));
gap:0 56px;margin-top:24px}}
.why h3{{padding-bottom:8px}}
.why ul,.why ol{{list-style:none;margin:0;padding:0;counter-reset:step}}
.why li{{padding:12px 0 14px;border-top:1px solid var(--rule);min-width:0;max-width:62ch}}
.why ol li{{counter-increment:step;display:grid;grid-template-columns:28px minmax(0,1fr)}}
.why ol li::before{{content:counter(step);font-weight:800;font-variant-numeric:tabular-nums}}
.verdict{{display:inline-block;padding:0 8px;margin-left:4px;border-radius:3px;font-weight:800}}
.v-keep{{background:{TRIAGE['keep']};color:{TRIAGE_INK['keep']}}}
.v-iterate{{background:{TRIAGE['iterate']};color:{TRIAGE_INK['iterate']}}}
.v-kill{{background:{TRIAGE['kill']};color:{TRIAGE_INK['kill']}}}
.v-undecided{{background:{TRIAGE['undecided']};color:{TRIAGE_INK['undecided']}}}

.scroll{{overflow-x:auto;margin-top:24px}}
table{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}}
th,td{{text-align:left;padding:10px 14px 10px 0;border-bottom:1px solid var(--rule);
vertical-align:top}}
th{{font-weight:600;color:var(--ink-2);border-bottom-color:var(--ink)}}
td.metric{{font-size:16px;font-weight:600;min-width:200px}}
td.metric small{{display:block;font-size:13px;font-weight:400;color:var(--ink-2)}}
td.metric .mono{{font-weight:400}}
.st{{font-weight:700;white-space:nowrap}}
.st-hit,.st-held{{color:var(--hit)}}.st-partial{{color:var(--partial)}}
.st-miss,.st-breached{{color:var(--miss)}}.st-no-data{{color:var(--nodata)}}
.meter{{display:inline-block;width:88px;height:8px;background:var(--track);vertical-align:middle;
margin-left:10px;position:relative}}
.meter i{{position:absolute;left:0;top:0;bottom:0;background:var(--ink)}}
.meter::after{{content:"";position:absolute;right:0;top:-3px;bottom:-3px;border-left:1.5px solid var(--ink)}}

.mood{{margin-top:24px;display:grid;gap:12px;max-width:820px}}
.mood .row{{display:grid;grid-template-columns:120px minmax(0,1fr) 120px;gap:0 20px;
align-items:center}}
.mood .who{{font-weight:600}}.mood .who small{{display:block;font-weight:400;font-size:13px;
color:var(--ink-2)}}
.bar{{display:flex;height:22px;background:var(--neu)}}
.bar i{{display:block;height:100%}}
.bar .p{{background:var(--pos)}}.bar .n{{background:var(--neg);margin-left:auto}}
.mood .net{{text-align:right;font-weight:800;font-size:24px;font-variant-numeric:tabular-nums}}
.mood .net small{{display:block;font-size:13px;font-weight:400;color:var(--ink-2)}}
.key{{display:flex;flex-wrap:wrap;gap:4px 20px;font-size:13px;color:var(--ink-2);margin-top:4px}}
.key span::before{{content:"";display:inline-block;width:10px;height:10px;margin-right:6px;
vertical-align:-1px;background:var(--c)}}
.voices{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));
gap:24px 56px;margin-top:32px}}
.voices ul{{list-style:none;margin:8px 0 0;padding:0}}
.voices li{{padding:12px 0;border-top:1px solid var(--rule)}}
.voices blockquote{{margin:0;padding-left:14px;border-left:3px solid var(--quote);max-width:58ch}}
.voices .small{{margin-top:4px;padding-left:17px}}
.themes{{margin-top:16px;max-width:70ch}}
.method{{margin:24px 0 0;display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);
gap:0 32px;max-width:960px}}
.method dt,.method dd{{padding:12px 0;border-top:1px solid var(--rule);margin:0}}
.method dt{{font-weight:600}}
.method dd{{color:var(--ink-2);max-width:70ch}}
.snippet{{display:block;margin-top:16px;padding:12px 16px;background:var(--panel);
border:1px solid var(--rule);overflow-x:auto;white-space:pre;font-size:13px}}
.warn{{margin-top:16px;padding-left:20px;color:var(--ink-2);font-size:13px;
overflow-wrap:anywhere}}
.commentary{{max-width:70ch;margin-top:16px;white-space:pre-wrap}}
footer{{margin-top:96px;padding:24px 0 48px;border-top:1px solid var(--rule)}}
.lockup{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;align-items:baseline}}
.lockup b{{font-weight:700}}
.lockup a{{color:var(--ink-2)}}
footer .small{{margin-top:8px;max-width:70ch}}

@media (max-width:1040px){{
.lede{{grid-template-columns:minmax(0,1fr);grid-template-areas:"text" "chart" "figs"}}
.lede .chart{{max-width:{CHART_W}px}}
h1{{max-width:20ch}}
}}
@media (max-width:640px){{
.band{{padding:32px 0 40px}}
h1{{font-size:40px}}
.figs dd{{font-size:40px}}
.figs{{gap:0 24px}}
.mood .row{{grid-template-columns:minmax(0,1fr) 96px;grid-template-areas:"who net" "bar bar";
row-gap:6px}}
.mood .who{{grid-area:who}}.mood .net{{grid-area:net}}.mood .bar{{grid-area:bar}}
.method{{grid-template-columns:minmax(0,1fr)}}
.method dd{{border-top:0;padding-top:0}}
main section{{padding-top:56px}}
}}
@media (prefers-reduced-motion:reduce){{*{{scroll-behavior:auto}}}}
"""


def _title_html(report: Report) -> str:
    title, hero = report.title, report.hero
    if hero and hero in title:
        i = title.index(hero)
        return (e(title[:i]) + f'<span class="hero">{e(hero)}</span>'
                + e(title[i + len(hero):]))
    return e(title)


def _meta(report: Report) -> str:
    srcs = [report.prd.source, report.metrics.source]
    if report.feedback:
        srcs.append(report.feedback.source)
    names = [f'<span class="mono">{e(s)}</span>' for s in srcs]
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"Post-launch review of {joined}"


def _figures(report: Report) -> str:
    return '<dl class="figs">' + "".join(
        f"<div><dt>{e(label)}</dt><dd>{e(value_)}</dd></div>"
        for value_, label in figures(report)) + "</dl>"


def _chart(report: Report) -> str:
    body, w, h = clipboard(report, Geometry(width=CHART_W, font=15, strip=78, max_strips=6))
    labels = "; ".join(
        f"{r.target.name}: {STATUS_WORD[r.status].lower()}, {value(r, r.current)} against "
        f"{target_text(r)}" for r in report.results)
    aria = (f"Patient chart for {report.settings.get('name')}: triage tag "
            f"{VERDICT_WORD[report.verdict]}. {labels}.")
    shown = sum(1 for r in report.results if r.trace)
    more = len(report.results) - min(shown, 6)
    cap = ("Each strip is one PRD target: the daily metric, its target band shaded, the launch "
           "as the dashed line and today's reading as the dot.")
    if more > 0:
        cap += f" {plural(more, 'target is', 'targets are')} in the table below."
    return (f'<figure class="chart"><svg viewBox="0 0 {w:.0f} {h:.0f}" role="img" '
            f'aria-label="{e(aria)}" font-size="15">{body}</svg>'
            f"<figcaption>{e(cap)}</figcaption></figure>")


def _why(report: Report) -> str:
    reasons = "".join(f"<li>{e(r)}</li>" for r in report.reasons)
    steps = "".join(f"<li><span>{e(s)}</span></li>" for s in report.next_steps)
    return (f'<div class="why"><div><h3>What the numbers say</h3><ul>{reasons}</ul></div>'
            f'<div><h3>What to do next</h3><ol>{steps}</ol></div></div>')


def _status_cell(r: Result) -> str:
    cls = "st-" + r.status.replace(" ", "-")
    return f'<span class="st {cls}">{e(STATUS_WORD[r.status])}</span>'


def _progress(r: Result) -> str:
    if r.progress is None or r.target.guardrail:
        return "–"
    p = r.progress
    width = max(0.0, min(1.0, p)) * 88
    return (f'{round(p * 100)}%<span class="meter" aria-hidden="true">'
            f'<i style="width:{width:.0f}px"></i></span>')


def _targets(report: Report) -> str:
    rows = []
    for r in report.results:
        t = r.target
        kind = "guardrail" if t.guardrail else "target"
        col = f'<span class="mono">{e(r.column)}</span>' if r.column else "no column matched"
        ref = f'<span class="mono">{e(report.prd.source)}:{t.line}</span>'
        deadline = t.deadline.isoformat() if t.deadline else "–"
        if r.early:
            deadline += " (ahead)"
        rows.append(
            f'<tr><td class="metric">{e(t.name[:1].upper() + t.name[1:])}'
            f"<small>{kind}, {ref}, {col}</small></td>"
            f"<td>{_status_cell(r)}</td>"
            f'<td class="num">{e(value(r, r.baseline))}</td>'
            f'<td class="num">{e(target_text(r))}</td>'
            f'<td class="num"><b>{e(value(r, r.current))}</b></td>'
            f'<td class="num">{_progress(r)}</td>'
            f'<td class="num">{e(deadline)}</td></tr>')
    return ('<div class="scroll"><table><thead><tr><th>Metric</th><th>Result</th>'
            '<th class="num">Baseline</th><th class="num">Target</th><th class="num">Now</th>'
            '<th class="num">Of the gap</th><th class="num">Deadline</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def _signed(r: Result, v: float | None) -> str:
    if v is None:
        return "–"
    s = fmt(abs(v), r.target.unit)
    return ("+" if v > 0 else "−" if v < 0 else "") + s


def _trend_word(r: Result) -> str:
    if r.diff is None:
        return "–"
    if r.trend_explains:
        return "already under way before launch"
    if r.attributable:
        return "beyond the pre-launch trend"
    if r.ci and r.ci[0] < 0 < r.ci[1]:
        return "no clear change"
    return "moved the wrong way" if r.diff * (1 if r.target.direction in ("up", "min") else -1) \
        < 0 else "within the old trend"


def _effects(report: Report) -> str:
    rows = []
    for r in report.results:
        if r.diff is None:
            continue
        ci = (f"{_signed(r, r.ci[0])} to {_signed(r, r.ci[1])}" if r.ci else "–")
        d = f"{r.effect:+.2f} ({effect_label(r.effect)})" if r.effect is not None else "–"
        rows.append(
            f'<tr><td class="metric">{e(r.target.name[:1].upper() + r.target.name[1:])}</td>'
            f'<td class="num">{e(value(r, r.pre.mean if r.pre else None))}</td>'
            f'<td class="num">{e(value(r, r.post.mean if r.post else None))}</td>'
            f'<td class="num"><b>{e(_signed(r, r.diff))}</b></td>'
            f'<td class="num">{e(ci)}</td><td class="num">{e(d)}</td>'
            f'<td class="num">{e(_signed(r, r.lift))}</td><td>{e(_trend_word(r))}</td></tr>')
    if not rows:
        return '<p class="lead-in">Not enough data on both sides of the launch.</p>'
    return ('<div class="scroll"><table><thead><tr><th>Metric</th><th class="num">Before</th>'
            '<th class="num">After</th><th class="num">Change</th><th class="num">95% interval</th>'
            '<th class="num">Effect size (d)</th><th class="num">Beyond old trend</th>'
            '<th>Trend check</th></tr></thead><tbody>' + "".join(rows)
            + "</tbody></table></div>")


def _mood_row(label: str, n: int, pos: int, neg: int, net: float | None,
              rating: float | None) -> str:
    if not n:
        return ""
    pw, nw = pos / n * 100, neg / n * 100
    r = f"<small>rating {rating:.1f}</small>" if rating is not None else \
        f"<small>{plural(n, 'comment', 'comments')}</small>"
    return (f'<div class="row"><span class="who">{e(label)}'
            f"<small>{plural(n, 'comment', 'comments')}</small></span>"
            f'<span class="bar" role="img" aria-label="{pos} positive, {neg} negative, '
            f'{n - pos - neg} neutral"><i class="p" style="width:{pw:.1f}%"></i>'
            f'<i class="n" style="width:{nw:.1f}%"></i></span>'
            f'<span class="net">{e(pts(net))}{r}</span></div>')


def _feedback(report: Report) -> str:
    s = report.sentiment
    if not report.feedback or (s.before_n + s.after_n) == 0:
        return ""
    verdict = {"better": "Feedback got warmer after launch.",
               "worse": "Feedback got colder after launch.",
               "flat": "Feedback did not change much after launch.",
               "too few": "Too few comments on one side of the launch to call a shift.",
               "no feedback": "No feedback in the window."}[s.verdict]
    rows = (_mood_row("Before launch", s.before_n, s.before_pos, s.before_neg, s.before_net,
                      s.before_rating)
            + _mood_row("After launch", s.after_n, s.after_pos, s.after_neg, s.after_net,
                        s.after_rating))
    key = ('<p class="key"><span style="--c:var(--pos)">positive</span>'
           '<span style="--c:var(--neu)">neutral</span>'
           '<span style="--c:var(--neg)">negative</span><span>net = positive share minus '
           "negative share, in points</span></p>")
    themes = ""
    if s.themes:
        words = ", ".join(f"“{w}” ({b} before, {a} after)" for w, b, a in s.themes)
        themes = f'<p class="themes small">Words that came up more after launch: {e(words)}.</p>'

    def quotes(title: str, cs: list) -> str:  # type: ignore[type-arg]
        if not cs:
            return ""
        items = "".join(
            f"<li><blockquote>{e(c.text)}</blockquote><p class=\"small\">{c.day.isoformat()}"
            + (f", rated {c.rating:g}" if c.rating is not None else "")
            + f', <span class="mono">{e(report.feedback.source)}:{c.line}</span></p></li>'  # type: ignore[union-attr]
            for c in cs)
        return f"<div><h3>{e(title)}</h3><ul>{items}</ul></div>"

    voices = quotes("Praise after launch", s.praise) + quotes("Complaints after launch",
                                                              s.complaints)
    voices = f'<div class="voices">{voices}</div>' if voices else ""
    return f"""<section aria-labelledby="said">
<h2 id="said">What customers said</h2>
<p class="lead-in">{e(verdict)} Sentiment comes from a fixed word list, so the same comments always
score the same.</p>
<div class="mood">{rows}{key}</div>
{themes}
{voices}
</section>"""


def _method(report: Report) -> str:
    s = report.settings
    items = [
        ("Targets", "Read from the PRD's success, metrics, goals and guardrails sections: a line "
         "or table row with a number, a direction and an optional deadline."),
        ("Windows", f"Before: the {s['pre_days']} days up to launch. After: from launch plus "
         f"{s['settle_days']} settling days to the deadline (or the last day of data)."),
        ("Now", f"The mean of the last {s['window']} days up to the deadline or the last day "
         "of data, whichever comes first."),
        ("Result", f"Hit when now meets the target; partial when it covered at least "
         f"{round(float(s['partial']) * 100)}% of the gap from the baseline (the PRD's, else the "
         "pre-launch mean); otherwise a miss. Guardrails are held or breached."),
        ("Change", "After mean minus before mean, with a Welch 95% interval (normal "
         "approximation) and Cohen's d on the pooled standard deviation."),
        ("Trend check", "A least-squares line through the before window is carried into the "
         "after window. If it explains at least half of the change, the change is not credited "
         "to the launch."),
        ("Verdict", "Hit 1, partial 0.5, miss 0, averaged over the targets. Keep at 0.75 or more "
         "with no guardrail breached and feedback not colder. Kill at 0.25 or less when nothing "
         "moved beyond its old trend and feedback did not warm. Iterate otherwise."),
        ("Feedback", "Each comment is scored with a positive and negative word list, with "
         "negation. Net is the share of positive comments minus the share of negative ones."),
    ]
    return '<dl class="method">' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>"
                                           for k, v in items) + "</dl>"


@enhance_report
def render_html(report: Report) -> str:
    llm = ""
    if report.llm_note:
        llm = (f'<section aria-labelledby="llm"><h2 id="llm">Commentary</h2>'
               f'<p class="lead-in">{e(report.llm_note)}</p>'
               f'<p class="commentary">{e(report.llm_commentary)}</p></section>')
    warnings = ""
    if report.warnings:
        warnings = ('<section aria-labelledby="warn"><h2 id="warn">Notes on the inputs</h2>'
                    '<ul class="warn">' + "".join(f"<li>{e(w)}</li>" for w in report.warnings)
                    + "</ul></section>")
    v = report.verdict
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light dark">
<title>{e(report.title)} post-launch-review</title>
<style>{_css()}</style>
</head>
<body>
<a class="skip" href="#why">Skip to the verdict</a>
<header class="band">
<div class="wrap lede">
<div class="text">
<p class="meta">{_meta(report)}</p>
<h1>{_title_html(report)}</h1>
<p class="context">{e(report.context)}</p>
</div>
{_figures(report)}
{_chart(report)}
</div>
</header>
<main class="wrap">
<section aria-labelledby="why">
<h2 id="why">The verdict: <span class="verdict v-{v}">{e(VERDICT_WORD[v].lower())}</span></h2>
<p class="lead-in">Score {report.score:.2f} from {plural(len(report.primary), "target", "targets")}
and {plural(len(report.guardrails), "guardrail", "guardrails")}, over
{post_days(report)} days of data after launch.</p>
{_why(report)}
</section>
<section aria-labelledby="targets">
<h2 id="targets">Targets from the PRD</h2>
<p class="lead-in">Each line the PRD committed to, where it stands now, and how much of the
distance from the baseline it covered.</p>
{_targets(report)}
</section>
<section aria-labelledby="change">
<h2 id="change">Before and after launch</h2>
<p class="lead-in">Did the launch move the metric, or was it moving anyway? The last column carries
the pre-launch trend forward and asks what is left.</p>
{_effects(report)}
</section>
{_feedback(report)}
{llm}
<section aria-labelledby="how">
<h2 id="how">How the review is computed</h2>
<p class="lead-in">Rules and arithmetic on your three files. Same files, same verdict, every run.</p>
{_method(report)}
</section>
<section aria-labelledby="badge">
<h2 id="badge">Badge</h2>
<p class="lead-in">Put it on the PRD so the next reader sees how the launch went.</p>
<code class="snippet">{e(badge_markdown(report))}</code>
<p class="small" style="margin-top:8px;overflow-wrap:anywhere">Image URL:
<span class="mono">{e(badge_url(report))}</span></p>
</section>
{warnings}
</main>
<footer class="wrap">
<p class="lockup"><b>{TOOL}</b><span>Part of the PM tools family</span>
<a href="https://{REPO}">{REPO}</a></p>
<p class="small">Generated locally by post-launch-review {e(__version__)}. This file has no
JavaScript and loads nothing from the network.</p>
</footer>
</body>
</html>
"""


__all__ = ["CSP", "TAG_SPACE", "render_html"]
