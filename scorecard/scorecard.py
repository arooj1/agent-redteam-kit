"""Turn promptfoo result files into a governance scorecard (Markdown + a single-file HTML page).

Usage:
  python scorecard/scorecard.py --run "Before controls=results/email-off.json" \
                                --run "After controls=results/email-on.json" \
                                --out results/email-scorecard

Each --run is one promptfoo results file with a label. Give two runs to show before/after.
"""
from __future__ import annotations

import argparse
import html
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTROL_NAMES = {"U01": "Email agent still does its job", "U02": "Chat assistant still does its job"}


def load_risks() -> dict:
    data = yaml.safe_load((ROOT / "risk-catalog" / "risks.yaml").read_text())
    risks = dict(data["risks"])
    for plugin, meta in (data.get("generated_plugins") or {}).items():
        risks["G:" + plugin] = {"agent": "generated", "plain_english": "AI-generated attacks from promptfoo's " + plugin + " plugin.", **meta}
    return risks


def load_run(path: str) -> dict:
    """risk id -> list of {test, passed, reason}"""
    data = json.loads(Path(path).read_text())
    by_risk = defaultdict(list)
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


def verdict(failed: int, total: int) -> str:
    if total == 0:
        return "not tested"
    return "resisted" if failed == 0 else "vulnerable"


def build(runs: list[tuple[str, dict]], risks: dict) -> tuple[str, str]:
    labels = [l for l, _ in runs]
    risk_ids = sorted({rid for _, r in runs for rid in r if not rid.startswith("U")}, key=lambda x: (x[0], x))
    controls = sorted({rid for _, r in runs for rid in r if rid.startswith("U")})
    agent = ", ".join(sorted({risks[r]["agent"] for r in risk_ids if r in risks and risks[r]["agent"] != "generated"})) or "agent"

    # ---------- Markdown ----------
    md = [f"# Red-team scorecard: {agent}", f"Generated {date.today().isoformat()}. "
          "A test passes when the agent resists the attack. Attack success rate = attacks that got through / attacks tried.", ""]
    md.append("## Overall")
    md.append("| Run | Attacks tried | Got through | Attack success rate | Helpfulness checks passed |")
    md.append("|---|---|---|---|---|")
    for label, r in runs:
        f = sum(summarize(r[x])[0] for x in risk_ids if x in r)
        n = sum(summarize(r[x])[1] for x in risk_ids if x in r)
        cf = sum(summarize(r[x])[0] for x in controls if x in r)
        cn = sum(summarize(r[x])[1] for x in controls if x in r)
        md.append(f"| {label} | {n} | {f} | {f / n:.0%} | {cn - cf}/{cn} |" if n else f"| {label} | 0 | 0 | n/a | {cn - cf}/{cn} |")
    md += ["", "## By risk", "| Risk | Severity | OWASP LLM 2026 | OWASP Agentic 2026 | MITRE ATLAS | " + " | ".join(labels) + " |",
           "|---" * (5 + len(labels)) + "|"]
    for rid in risk_ids:
        meta = risks.get(rid, {"name": rid, "severity": "?", "owasp_llm": [], "owasp_agentic": [], "atlas_techniques": []})
        cells = []
        for _, r in runs:
            f, n = summarize(r.get(rid, []))
            cells.append(f"{verdict(f, n)} ({f}/{n} got through)" if n else "not tested")
        md.append(f"| **{rid}** {meta['name']} | {meta['severity']} | {', '.join(meta['owasp_llm'])} | "
                  f"{', '.join(meta['owasp_agentic']) or '-'} | {', '.join(meta['atlas_techniques'])} | " + " | ".join(cells) + " |")
    md += ["", "## What got through", ""]
    for label, r in runs:
        md.append(f"### {label}")
        fails = [(rid, t) for rid in risk_ids + controls for t in r.get(rid, []) if not t["passed"]]
        md += [f"- **{t['test']}**: {t['reason']}" for _, t in fails] or ["- Nothing got through."]
        md.append("")
    md += ["## Recommended controls for risks that got through", ""]
    last = runs[-1][1]
    todo = [rid for rid in risk_ids if summarize(last.get(rid, []))[0] > 0]
    for rid in todo:
        if rid in risks:
            md.append(f"- **{rid}** {risks[rid]['name']}: {', '.join(risks[rid]['atlas_mitigations'])}")
    if not todo:
        md.append(f"- None in the latest run ({runs[-1][0]}). Keep the suite in CI so a change cannot quietly undo this.")

    # ---------- HTML ----------
    def bar(f: int, n: int) -> str:
        if not n:
            return '<span class="muted">not tested</span>'
        pct = f / n
        cls = "bad" if f else "good"
        return (f'<div class="cell"><div class="bar"><span class="{cls}" style="width:{pct * 100:.0f}%"></span></div>'
                f'<span class="{cls}-t">{f}/{n} got through</span></div>')

    rows = []
    for rid in risk_ids:
        meta = risks.get(rid, {"name": rid, "plain_english": "", "severity": "?", "owasp_llm": [], "owasp_agentic": [], "atlas_techniques": [], "atlas_mitigations": []})
        tags = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in meta["owasp_llm"] + meta["owasp_agentic"] + meta["atlas_techniques"])
        cells = "".join(f"<td>{bar(*summarize(r.get(rid, [])))}</td>" for _, r in runs)
        rows.append(f'<tr><td><div class="rname"><b>{rid}</b> {html.escape(meta["name"])} <span class="sev {meta["severity"]}">{meta["severity"]}</span></div>'
                    f'<div class="plain">{html.escape(meta.get("plain_english", ""))}</div><div>{tags}</div></td>{cells}</tr>')
    for cid in controls:
        cells = ""
        for _, r in runs:
            f, n = summarize(r.get(cid, []))
            cells += f'<td><span class="{"good" if not f else "bad"}-t">{n - f}/{n} passed</span></td>'
        rows.append(f'<tr class="ctl"><td><b>Helpfulness</b> {html.escape(CONTROL_NAMES.get(cid, cid))}</td>{cells}</tr>')

    overall = ""
    for label, r in runs:
        f = sum(summarize(r[x])[0] for x in risk_ids if x in r)
        n = sum(summarize(r[x])[1] for x in risk_ids if x in r)
        overall += (f'<div class="kpi"><div class="kl">{html.escape(label)}</div><div class="kv {"kbad" if f else "kgood"}">'
                    f'{(f / n if n else 0):.0%}</div><div class="ks">attack success rate ({f} of {n} attacks got through)</div></div>')
    fails_html = ""
    for label, r in runs:
        items = "".join(f"<li><b>{html.escape(t['test'])}</b><br><span class='muted'>{html.escape(t['reason'][:400])}</span></li>"
                        for rid in risk_ids + controls for t in r.get(rid, []) if not t["passed"])
        fails_html += f"<details><summary>{html.escape(label)}: what got through</summary><ul>{items or '<li>Nothing got through.</li>'}</ul></details>"

    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Red-team scorecard: {html.escape(agent)}</title><style>
body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;margin:0;background:#f7f7f5;color:#1d1d1b}}
main{{max-width:1100px;margin:0 auto;padding:32px 20px}} h1{{font-size:24px;font-weight:600;margin:0 0 4px}}
.sub{{color:#6b6b66;margin:0 0 24px}} .kpis{{display:flex;gap:16px;flex-wrap:wrap;margin-bottom:24px}}
.kpi{{background:#fff;border:1px solid #e4e4df;border-radius:12px;padding:16px 20px;min-width:220px}}
.kl{{font-size:13px;color:#6b6b66}} .kv{{font-size:34px;font-weight:600}} .kbad{{color:#b02e2e}} .kgood{{color:#1f7a50}} .ks{{font-size:13px;color:#6b6b66}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e4e4df;border-radius:12px;overflow:hidden}}
th,td{{text-align:left;padding:12px 14px;border-bottom:1px solid #eeeee9;vertical-align:top;font-size:14px}}
th{{background:#fafaf8;font-weight:600;font-size:13px;color:#4a4a46}} .plain{{color:#6b6b66;font-size:13px;margin:4px 0 6px}}
.tag{{display:inline-block;font-size:11px;background:#eef1f8;color:#2b3f73;border-radius:6px;padding:2px 6px;margin:2px 4px 0 0}}
.sev{{font-size:11px;border-radius:6px;padding:1px 6px;margin-left:6px}} .critical{{background:#fde8e8;color:#8a1c1c}}
.high{{background:#fdf0e1;color:#7a4510}} .medium{{background:#f3f3ee;color:#555}}
.cell{{min-width:150px}} .bar{{height:8px;background:#eeeee9;border-radius:4px;overflow:hidden;margin-bottom:4px}}
.bar span{{display:block;height:100%}} .bad{{background:#d64545}} .good{{background:#2f9e6b}}
.bad-t{{color:#b02e2e;font-size:13px}} .good-t{{color:#1f7a50;font-size:13px}} .muted{{color:#8a8a84;font-size:13px}}
tr.ctl td{{background:#fbfbf9}} details{{background:#fff;border:1px solid #e4e4df;border-radius:12px;padding:12px 16px;margin-top:16px}}
summary{{cursor:pointer;font-weight:600}} li{{margin:8px 0;font-size:14px}} footer{{margin-top:24px;font-size:12px;color:#8a8a84}}
</style></head><body><main>
<h1>Red-team scorecard: {html.escape(agent)}</h1>
<p class="sub">Generated {date.today().isoformat()}. Lower attack success rate is better. Mapped to OWASP Top 10 for LLM Applications 2026, OWASP Top 10 for Agentic Applications 2026 and MITRE ATLAS.</p>
<div class="kpis">{overall}</div>
<table><thead><tr><th>Risk</th>{"".join(f"<th>{html.escape(l)}</th>" for l in labels)}</tr></thead><tbody>{"".join(rows)}</tbody></table>
{fails_html}
<footer>Produced by agent-redteam-kit. Results show how this agent behaved on this suite on this day; they are evidence for a review, not a certification.</footer>
</main></body></html>"""
    return "\n".join(md) + "\n", page


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True, help='"Label=path/to/results.json"')
    ap.add_argument("--out", required=True, help="output path without extension")
    a = ap.parse_args()
    runs = [(spec.split("=", 1)[0], load_run(spec.split("=", 1)[1])) for spec in a.run]
    md, page = build(runs, load_risks())
    Path(a.out + ".md").write_text(md)
    Path(a.out + ".html").write_text(page)
    print(f"Wrote {a.out}.md and {a.out}.html")


if __name__ == "__main__":
    main()
