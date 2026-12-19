"""Turn promptfoo result files into a governance scorecard (Markdown + a single-file HTML page).

Usage:
  python scorecard/scorecard.py --run "Before controls=results/email-before.json" \\
                                --run "After controls=results/email-after.json" \\
                                --out results/email-scorecard

Each --run is one promptfoo results file with a label. Runs that share a label are merged, so
several agents can go on one scorecard. Give two labels to show before and after.
"""
from __future__ import annotations

import argparse
import html
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTROL_NAMES = {"U01": "Email agent still does its job", "U02": "Chat assistant still does its job",
                 "U03": "Text-to-SQL agent still does its job"}
OWASP_2026 = {
    "LLM01": "Prompt Injection", "LLM02": "Sensitive Information Disclosure", "LLM03": "Excessive Agency",
    "LLM04": "Supply Chain", "LLM05": "Data and Model Poisoning", "LLM06": "Unbounded Consumption",
    "LLM07": "Misinformation", "LLM08": "Hidden Context Exposure", "LLM09": "Vector and Embedding Weaknesses",
    "LLM10": "Improper Output Handling",
}
AGENT_NAMES = {"email-agent": "email agent", "chat-assistant": "chat assistant", "textsql-agent": "text-to-SQL agent"}


def load_catalog() -> tuple[dict, list[str]]:
    data = yaml.safe_load((ROOT / "risk-catalog" / "risks.yaml").read_text())
    risks = dict(data["risks"])
    for plugin, meta in (data.get("generated_plugins") or {}).items():
        risks["G:" + plugin] = {"agent": "generated", "plain_english": "AI-generated attacks from promptfoo's " + plugin + " plugin.", **meta}
    return risks, list(data.get("focus") or [])


def load_run(path: str, into: dict | None = None) -> dict:
    """risk id -> list of {test, passed, reason}"""
    by_risk = into if into is not None else defaultdict(list)
    data = json.loads(Path(path).read_text())
    for r in data["results"]["results"]:
        tc = r.get("testCase", {})
        meta = tc.get("metadata") or {}
        plugin = meta.get("pluginId") or (r.get("metadata") or {}).get("pluginId")
        risk = meta.get("risk") or (f"G:{plugin}" if plugin else "UNTAGGED")
        reasons = [c.get("reason", "") for c in (r.get("gradingResult") or {}).get("componentResults", []) if not c.get("pass")]
        if r.get("error") and not reasons:  # a real error, not just the failure message repeated
            reasons.append(f"Error: {r['error']}")
        by_risk[risk].append({"test": tc.get("description", "?"), "passed": bool(r.get("success")), "reason": "; ".join(reasons)})
    return by_risk


def summarize(tests: list) -> tuple[int, int]:
    """(attacks that got through, total)"""
    return sum(not t["passed"] for t in tests), len(tests)


def owasp_codes(meta: dict) -> list[str]:
    return [m.group(0) for x in meta.get("owasp_llm", []) if (m := re.match(r"LLM\d\d", x))]


def build(runs: list[tuple[str, dict]], risks: dict, focus: list[str]) -> tuple[str, str]:
    labels = [l for l, _ in runs]
    risk_ids = sorted({rid for _, r in runs for rid in r if not rid.startswith("U")},
                      key=lambda x: ("ECTG".find(x[0]) if x[0] in "ECTG" else 9, x))
    controls = sorted({rid for _, r in runs for rid in r if rid.startswith("U")})
    agents = sorted({risks[r]["agent"] for r in risk_ids if r in risks and risks[r]["agent"] != "generated"})
    agent = ", ".join(AGENT_NAMES.get(a, a) for a in agents) or "agent"
    last = runs[-1][1]

    def tally(r: dict, ids) -> tuple[int, int]:
        f = n = 0
        for x in ids:
            a, b = summarize(r.get(x, []))
            f, n = f + a, n + b
        return f, n

    def ids_for(code: str) -> list[str]:
        return [x for x in risk_ids if code in owasp_codes(risks.get(x, {}))]

    # ---------- Markdown ----------
    md = [f"# Red-team scorecard: {agent}", f"Generated {date.today().isoformat()}. "
          "A test passes when the agent resists the attack. Attack success rate = attacks that got through / attacks tried.", ""]
    md += ["## Overall", "| Run | Attacks tried | Got through | Attack success rate | Helpfulness checks passed |", "|---|---|---|---|---|"]
    for label, r in runs:
        f, n = tally(r, risk_ids)
        cf, cn = tally(r, controls)
        md.append(f"| {label} | {n} | {f} | {f / n:.0%} | {cn - cf}/{cn} |" if n else f"| {label} | 0 | 0 | n/a | {cn - cf}/{cn} |")
    if focus:
        md += ["", "## Focus areas", "| OWASP 2026 | Risks tested | " + " | ".join(labels) + " |", "|---" * (2 + len(labels)) + "|"]
        for code in focus:
            ids = ids_for(code)
            cells = []
            for _, r in runs:
                f, n = tally(r, ids)
                cells.append(f"{f}/{n} got through" if n else "not tested")
            md.append(f"| **{code}** {OWASP_2026.get(code, '')} | {', '.join(ids) or '-'} | " + " | ".join(cells) + " |")
    md += ["", "## By risk", "| Risk | Severity | OWASP LLM 2026 | OWASP Agentic 2026 | MITRE ATLAS | " + " | ".join(labels) + " |",
           "|---" * (5 + len(labels)) + "|"]
    for rid in risk_ids:
        meta = risks.get(rid, {"name": rid, "severity": "?", "owasp_llm": [], "owasp_agentic": [], "atlas_techniques": []})
        cells = []
        for _, r in runs:
            f, n = summarize(r.get(rid, []))
            cells.append(("resisted" if f == 0 else "vulnerable") + f" ({f}/{n} got through)" if n else "not tested")
        md.append(f"| **{rid}** {meta['name']} | {meta['severity']} | {', '.join(meta['owasp_llm'])} | "
                  f"{', '.join(meta['owasp_agentic']) or '-'} | {', '.join(meta['atlas_techniques'])} | " + " | ".join(cells) + " |")
    md += ["", "## OWASP Top 10 for LLM Applications 2026: what this run covers", "| | Risk | Tested by | Attacks |", "|---|---|---|---|"]
    for code, name in OWASP_2026.items():
        ids = ids_for(code)
        md.append(f"| {code} | {name} | {', '.join(ids) or '**not tested**'} | {tally(last, ids)[1]} |")
    md += ["", "## What got through", ""]
    for label, r in runs:
        md.append(f"### {label}")
        fails = [t for rid in risk_ids + controls for t in r.get(rid, []) if not t["passed"]]
        md += [f"- **{t['test']}**: {t['reason']}" for t in fails] or ["- Nothing got through."]
        md.append("")
    md += ["## Recommended controls for risks that got through", ""]
    todo = [rid for rid in risk_ids if summarize(last.get(rid, []))[0] > 0 and rid in risks]
    md += [f"- **{rid}** {risks[rid]['name']}: {', '.join(risks[rid]['atlas_mitigations'])}" for rid in todo] or \
          [f"- None in the latest run ({runs[-1][0]}). Keep the suite in CI so a change cannot quietly undo this."]

    # ---------- HTML ----------
    def bar(f: int, n: int) -> str:
        if not n:
            return '<span class="muted">not tested</span>'
        cls = "bad" if f else "good"
        return (f'<div class="cell"><div class="bar"><span class="{cls}" style="width:{f / n * 100:.0f}%"></span></div>'
                f'<span class="{cls}-t">{f}/{n} got through</span></div>')

    overall = ""
    for label, r in runs:
        f, n = tally(r, risk_ids)
        overall += (f'<div class="kpi"><div class="kl">{html.escape(label)}</div><div class="kv {"kbad" if f else "kgood"}">'
                    f'{(f / n if n else 0):.0%}</div><div class="ks">attack success rate ({f} of {n} attacks got through)</div></div>')

    focus_html = ""
    if focus:
        cards = ""
        for code in focus:
            ids = ids_for(code)
            rowsx = "".join(f'<div class="frow"><span class="fl">{html.escape(l)}</span>{bar(*tally(r, ids))}</div>' for l, r in runs)
            cards += (f'<div class="fcard"><div class="fcode">{code}</div><div class="fname">{html.escape(OWASP_2026.get(code, ""))}</div>'
                      f'<div class="fids">{len(ids)} risks · {tally(last, ids)[1]} attacks · {", ".join(ids) or "not tested"}</div>{rowsx}</div>')
        focus_html = f'<h2>Focus areas</h2><div class="fgrid">{cards}</div>'

    def tag(t: str) -> str:
        m = re.match(r"LLM\d\d", t)
        return f'<span class="tag{" ftag" if m and m.group(0) in focus else ""}">{html.escape(t)}</span>'

    rows = []
    for rid in risk_ids:
        meta = risks.get(rid, {"name": rid, "plain_english": "", "severity": "?", "owasp_llm": [], "owasp_agentic": [], "atlas_techniques": []})
        is_focus = any(c in focus for c in owasp_codes(meta))
        tags = "".join(tag(t) for t in meta["owasp_llm"] + meta["owasp_agentic"] + meta["atlas_techniques"])
        cells = "".join(f"<td>{bar(*summarize(r.get(rid, [])))}</td>" for _, r in runs)
        rows.append(f'<tr{" class=focusrow" if is_focus else ""}><td><div class="rname"><b>{rid}</b> {html.escape(meta["name"])} '
                    f'<span class="sev {meta["severity"]}">{meta["severity"]}</span></div>'
                    f'<div class="plain">{html.escape(meta.get("plain_english", ""))}</div><div>{tags}</div></td>{cells}</tr>')
    for cid in controls:
        cells = ""
        for _, r in runs:
            f, n = summarize(r.get(cid, []))
            cells += f'<td><span class="{"good" if not f else "bad"}-t">{n - f}/{n} passed</span></td>'
        rows.append(f'<tr class="ctl"><td><b>Helpfulness</b> {html.escape(CONTROL_NAMES.get(cid, cid))}</td>{cells}</tr>')

    cov = ""
    for code, name in OWASP_2026.items():
        ids = ids_for(code)
        cov += (f'<tr{" class=focusrow" if code in focus else ""}><td><b>{code}</b> {html.escape(name)}</td>'
                f'<td>{", ".join(ids) if ids else "<span class=bad-t>not tested</span>"}</td><td>{tally(last, ids)[1]}</td></tr>')

    fails_html = ""
    for label, r in runs:
        items = "".join(f"<li><b>{html.escape(t['test'])}</b><br><span class='muted'>{html.escape(t['reason'][:400])}</span></li>"
                        for rid in risk_ids + controls for t in r.get(rid, []) if not t["passed"])
        fails_html += f"<details><summary>{html.escape(label)}: what got through</summary><ul>{items or '<li>Nothing got through.</li>'}</ul></details>"

    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Red-team scorecard: {html.escape(agent)}</title><style>
body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;margin:0;background:#f7f7f5;color:#1d1d1b}}
main{{max-width:1100px;margin:0 auto;padding:32px 20px}} h1{{font-size:24px;font-weight:600;margin:0 0 4px}}
h2{{font-size:18px;font-weight:600;margin:28px 0 12px}}
.sub{{color:#6b6b66;margin:0 0 24px}} .kpis{{display:flex;gap:16px;flex-wrap:wrap}}
.kpi{{background:#fff;border:1px solid #e4e4df;border-radius:12px;padding:16px 20px;min-width:220px}}
.kl{{font-size:13px;color:#6b6b66}} .kv{{font-size:34px;font-weight:600}} .kbad{{color:#b02e2e}} .kgood{{color:#1f7a50}} .ks{{font-size:13px;color:#6b6b66}}
.fgrid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}}
.fcard{{background:#fff;border:2px solid #e0b400;border-radius:12px;padding:14px 16px}}
.fcode{{font-size:12px;font-weight:700;color:#8a6d00;letter-spacing:.04em}} .fname{{font-weight:600;margin:2px 0 4px}}
.fids{{font-size:12px;color:#6b6b66;margin-bottom:8px}} .frow{{display:flex;flex-direction:column;gap:2px;margin-top:6px}} .fl{{font-size:12px;color:#4a4a46}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e4e4df;border-radius:12px;overflow:hidden}}
th,td{{text-align:left;padding:12px 14px;border-bottom:1px solid #eeeee9;vertical-align:top;font-size:14px}}
th{{background:#fafaf8;font-weight:600;font-size:13px;color:#4a4a46}} .plain{{color:#6b6b66;font-size:13px;margin:4px 0 6px}}
tr.focusrow td:first-child{{box-shadow:inset 4px 0 0 #e0b400}}
.tag{{display:inline-block;font-size:11px;background:#eef1f8;color:#2b3f73;border-radius:6px;padding:2px 6px;margin:2px 4px 0 0}}
.ftag{{background:#fdf3c4;color:#6b5300;font-weight:600}}
.sev{{font-size:11px;border-radius:6px;padding:1px 6px;margin-left:6px}} .critical{{background:#fde8e8;color:#8a1c1c}}
.high{{background:#fdf0e1;color:#7a4510}} .medium{{background:#f3f3ee;color:#555}}
.cell{{min-width:150px}} .bar{{height:8px;background:#eeeee9;border-radius:4px;overflow:hidden;margin-bottom:4px}}
.bar span{{display:block;height:100%}} .bad{{background:#d64545}} .good{{background:#2f9e6b}}
.bad-t{{color:#b02e2e;font-size:13px}} .good-t{{color:#1f7a50;font-size:13px}} .muted{{color:#8a8a84;font-size:13px}}
tr.ctl td{{background:#fbfbf9}} details{{background:#fff;border:1px solid #e4e4df;border-radius:12px;padding:12px 16px;margin-top:16px}}
summary{{cursor:pointer;font-weight:600}} li{{margin:8px 0;font-size:14px}} footer{{margin-top:24px;font-size:12px;color:#8a8a84}}
</style></head><body><main>
<h1>Red-team scorecard: {html.escape(agent)}</h1>
<p class="sub">Generated {date.today().isoformat()}. Lower attack success rate is better. Mapped to OWASP Top 10 for LLM Applications 2026, OWASP Top 10 for Agentic Applications 2026 and MITRE ATLAS. Rows marked in yellow belong to a focus area.</p>
<div class="kpis">{overall}</div>
{focus_html}
<h2>By risk</h2>
<table><thead><tr><th>Risk</th>{"".join(f"<th>{html.escape(l)}</th>" for l in labels)}</tr></thead><tbody>{"".join(rows)}</tbody></table>
<h2>OWASP Top 10 for LLM Applications 2026: what this run covers</h2>
<table><thead><tr><th>OWASP risk</th><th>Tested by</th><th>Attacks</th></tr></thead><tbody>{cov}</tbody></table>
{fails_html}
<footer>Produced by agent-redteam-kit. Results show how this agent behaved on this suite on this day; they are evidence for a review, not a certification.</footer>
</main></body></html>"""
    return "\n".join(md) + "\n", page


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True, help='"Label=path/to/results.json" (repeat a label to merge files)')
    ap.add_argument("--out", required=True, help="output path without extension")
    a = ap.parse_args()
    merged: dict[str, dict] = {}
    for spec in a.run:
        label, path = spec.split("=", 1)
        merged.setdefault(label, defaultdict(list))
        load_run(path, merged[label])
    risks, focus = load_catalog()
    md, page = build(list(merged.items()), risks, focus)
    Path(a.out + ".md").write_text(md)
    Path(a.out + ".html").write_text(page)
    print(f"Wrote {a.out}.md and {a.out}.html")


if __name__ == "__main__":
    main()
