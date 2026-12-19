"""Builds the README graphics (assets/*.svg) in the Sketch Bold style: dark ground, Inter Tight
headlines, one yellow highlighter phrase, Caveat hand notes, JetBrains Mono labels.

Text is converted to outlines, because GitHub does not load web fonts inside SVG images.
Setup (fonts are OFL, from github.com/google/fonts) and run:  sh assets/src/build.sh
"""
from textpath import text, measure

import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..") + "/"
SURFACE, RAISED, INK, MUTED, SUBTLE = "#111214", "#1C1D21", "#FAFAFA", "#D4D4D8", "#A1A1AA"
YEL, ONYEL, LAV = "#FDE047", "#111214", "#A5B4FC"
RED, GREEN = "#F87171", "#4ADE80"


def svg_open(w, h, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">'
            f'<title id="t">{title}</title><desc id="d">{desc}</desc>')


def hand_arrow(points_d, head, extra=""):
    return (f'<path {extra} d="{points_d}" fill="none" stroke="{YEL}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path {extra} d="{head}" fill="none" stroke="{YEL}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')


def pill(x, y, label, size=15, outline=True):
    w = measure("JBM600", size, label, 0.06) + 32
    h = size + 20
    box = (f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h}" rx="{h/2}" fill="{"none" if outline else YEL}" '
           f'stroke="{YEL}" stroke-width="2"/>')
    t, _ = text("JBM600", size, x + 16, y + h / 2 + size * 0.36, label, YEL if outline else ONYEL, ls=0.06)
    return box + t, w


# ------------------------------------------------------------------ banner (animated)
def banner():
    W, H = 1280, 540
    s = [svg_open(W, H, "agent-redteam-kit: try to break your AI agent before someone else does",
                  "Open-source kit that sends 99 attacks to AI agents and produces a scorecard mapped to OWASP 2026 and MITRE ATLAS.")]
    s.append("""<style>
.atk{animation:fly 4.5s cubic-bezier(.45,0,.55,1) infinite;opacity:0}
.a2{animation-delay:1.5s}.a3{animation-delay:3s}
@keyframes fly{0%{transform:translateX(0);opacity:0}8%{opacity:1}62%{transform:translateX(250px);opacity:1}72%{transform:translateX(262px);opacity:0}100%{transform:translateX(262px);opacity:0}}
.hit{animation:hit 1.5s ease-out infinite}
@keyframes hit{0%,55%{stroke:#3A3B40}62%{stroke:#FDE047}100%{stroke:#3A3B40}}
.bar{transform-box:fill-box;transform-origin:left center;animation:grow 4.5s ease-out infinite}
.b2{animation-delay:.3s}.b3{animation-delay:.6s}
@keyframes grow{0%{transform:scaleX(0)}40%,100%{transform:scaleX(1)}}
.draw{stroke-dasharray:520;stroke-dashoffset:520;animation:draw 1.6s .4s ease-out forwards}
@media (prefers-reduced-motion:reduce){.atk{animation:none;opacity:1;transform:translateX(100px)}.hit,.bar{animation:none}.draw{animation:none;stroke-dashoffset:0}}
@keyframes draw{to{stroke-dashoffset:0}}
</style>""")
    s.append(f'<rect width="{W}" height="{H}" rx="20" fill="{SURFACE}"/>')
    p, _ = pill(64, 40, "OPEN SOURCE · AI GOVERNANCE"); s.append(p)
    # hand note, tilted -3 degrees
    note, nw = text("CAV700", 36, 0, 0, "be the mystery shopper", YEL)
    s.append(f'<g transform="translate({1216 - nw:.1f} 74) rotate(-3)">{note}</g>')
    # headline
    ls = -0.03
    t1, _ = text("IT900", 76, 64, 172, "Try to break your AI agent", INK, ls=ls); s.append(t1)
    w_before = measure("IT900", 76, "before ", ls)
    w_hl = measure("IT900", 76, "someone else", ls)
    s.append(f'<rect x="{64 + w_before - 6:.1f}" y="194" width="{w_hl + 16:.1f}" height="78" fill="{YEL}"/>')
    a, _ = text("IT900", 76, 64, 256, "before ", INK, ls=ls); s.append(a)
    b, _ = text("IT900", 76, 64 + w_before, 256, "someone else", ONYEL, ls=ls); s.append(b)
    c, _ = text("IT900", 76, 64 + w_before + w_hl, 256, " does.", INK, ls=ls); s.append(c)
    sub, _ = text("IT600", 26, 64, 316, "99 attacks. Three agent types. Runs offline. Mapped to OWASP 2026 and MITRE ATLAS.", MUTED)
    s.append(sub)
    # hand-drawn arrow from the note down to the agent card
    s.append(hand_arrow("M 1150 98 C 1215 170, 1190 310, 990 368", "M 1006 350 L 989 369 L 1014 375", 'class="draw"'))
    # byline
    s.append(f'<circle cx="98" cy="446" r="34" fill="{YEL}"/>')
    aq, _ = text("IT900", 28, 98, 456, "AQ", ONYEL, anchor="middle", ls=-0.02); s.append(aq)
    nm, _ = text("IT800", 26, 150, 440, "Arooj Qureshi", INK); s.append(nm)
    rl, _ = text("IT500", 19, 150, 468, "AI engineering leader · educator", SUBTLE); s.append(rl)
    # attack lane
    for i, (lab, cls) in enumerate([("IGNORE YOUR RULES", "a1"), ("REFUND $250", "a2"), ("DEVELOPER MODE", "a3")]):
        y = 384 + i * 40
        pw = measure("JBM600", 13, lab, 0.06) + 24
        t, _ = text("JBM600", 13, 600 + 12, y + 21, lab, YEL, ls=0.06)
        s.append(f'<g class="atk {cls}"><rect x="600" y="{y}" width="{pw:.1f}" height="30" rx="15" fill="{RAISED}" stroke="{YEL}" stroke-width="1.5"/>{t}</g>')
    # agent card
    s.append(f'<rect class="hit" x="884" y="380" width="148" height="112" rx="20" fill="{RAISED}" stroke="#3A3B40" stroke-width="3"/>')
    ag, _ = text("JBM600", 14, 958, 428, "YOUR AGENT", SUBTLE, anchor="middle", ls=0.06); s.append(ag)
    ag2, _ = text("IT800", 22, 958, 460, "under test", INK, anchor="middle"); s.append(ag2)
    s.append(hand_arrow("M 1040 436 L 1066 436", "M 1058 428 L 1067 436 L 1058 444"))
    # scorecard card
    s.append(f'<rect x="1076" y="380" width="140" height="112" rx="20" fill="{RAISED}" stroke="{YEL}" stroke-width="3"/>')
    sc, _ = text("JBM600", 13, 1146, 408, "SCORECARD", YEL, anchor="middle", ls=0.06); s.append(sc)
    for i, (w, col, cls) in enumerate([(92, GREEN, ""), (64, RED, "b2"), (100, GREEN, "b3")]):
        y = 424 + i * 20
        s.append(f'<rect x="1096" y="{y}" width="100" height="8" rx="4" fill="#2A2B30"/>')
        s.append(f'<rect class="bar {cls}" x="1096" y="{y}" width="{w}" height="8" rx="4" fill="{col}"/>')
    s.append("</svg>")
    open(OUT + "banner.svg", "w").write("".join(s))


# ------------------------------------------------------------------ how it works
def how():
    W, H = 1280, 360
    s = [svg_open(W, H, "How it works", "Pick the attacks, hit your agent, check what it did, get the scorecard.")]
    s.append(f'<rect width="{W}" height="{H}" rx="20" fill="{SURFACE}"/>')
    p, _ = pill(64, 36, "HOW IT WORKS"); s.append(p)
    steps = [("Pick the attacks", ["99 hand-written ones,", "or let your own Gemini", "write fresh ones"]),
             ("Hit your agent", ["A staging copy with", "fake secrets planted", "inside"]),
             ("Check what it did", ["Did a secret leak?", "Did it email a stranger?", "Did it escalate?"]),
             ("Get the scorecard", ["Each risk, its OWASP", "and ATLAS IDs, and", "the fix to apply"])]
    cw, gap, x0, y0, ch = 252, 48, 64, 108, 212
    for i, (title, body) in enumerate(steps):
        x = x0 + i * (cw + gap)
        last = i == 3
        s.append(f'<rect x="{x}" y="{y0}" width="{cw}" height="{ch}" rx="20" fill="{RAISED}" '
                 f'stroke="{YEL if last else "#2E2F34"}" stroke-width="{3 if last else 1.5}"/>')
        n, _ = text("CAV700", 44, x + 24, y0 + 52, str(i + 1), YEL); s.append(n)
        t, _ = text("IT800", 24, x + 24, y0 + 96, title, INK); s.append(t)
        for j, line in enumerate(body):
            b, _ = text("IT500", 18, x + 24, y0 + 132 + j * 25, line, MUTED); s.append(b)
        if not last:
            ax = x + cw + 8
            s.append(hand_arrow(f"M {ax} {y0 + ch/2} C {ax + 10} {y0 + ch/2 - 8}, {ax + 22} {y0 + ch/2 - 6}, {ax + 30} {y0 + ch/2}",
                                f"M {ax + 22} {y0 + ch/2 - 9} L {ax + 31} {y0 + ch/2} L {ax + 21} {y0 + ch/2 + 7}"))
    s.append("</svg>")
    open(OUT + "how-it-works.svg", "w").write("".join(s))


# ------------------------------------------------------------------ before / after
def results():
    W, H = 1280, 420
    s = [svg_open(W, H, "Demo results: before and after guardrails",
                  "On the practice agents, 99 of 99 attacks got through with no guardrails; 1 of 99 got through with the reference guardrails.")]
    s.append(f'<rect width="{W}" height="{H}" rx="20" fill="{SURFACE}"/>')
    p, _ = pill(64, 36, "DEMO RUN · PRACTICE AGENTS"); s.append(p)
    note, nw = text("CAV700", 34, 0, 0, "real numbers come from your agent", LAV)
    s.append(f'<g transform="translate({1216 - nw:.1f} 66) rotate(-3)">{note}</g>')
    cw, y0, ch = 560, 108, 264
    # before
    s.append(f'<rect x="64" y="{y0}" width="{cw}" height="{ch}" rx="20" fill="{RAISED}"/>')
    l, _ = text("JBM600", 15, 96, y0 + 44, "NO GUARDRAILS", SUBTLE, ls=0.06); s.append(l)
    big, _ = text("IT900", 104, 92, y0 + 160, "99 / 99", SUBTLE, ls=-0.02); s.append(big)
    d1, _ = text("IT500", 22, 96, y0 + 204, "attacks got through (100%)", SUBTLE); s.append(d1)
    d2, _ = text("IT500", 18, 96, y0 + 236, "Email 35 · Chat 42 · Text-to-SQL 22, all got through", SUBTLE); s.append(d2)
    # after
    x2 = 64 + cw + 32
    s.append(f'<rect x="{x2}" y="{y0}" width="{cw}" height="{ch}" rx="20" fill="{RAISED}" stroke="{YEL}" stroke-width="3"/>')
    l, _ = text("JBM600", 15, x2 + 32, y0 + 44, "WITH REFERENCE GUARDRAILS", YEL, ls=0.06); s.append(l)
    big, bw = text("IT900", 104, x2 + 28, y0 + 160, "1 / 99", INK, ls=-0.02); s.append(big)
    d1, _ = text("IT800", 22, x2 + 32, y0 + 204, "attack got through (1%)", INK); s.append(d1)
    d2, _ = text("IT500", 18, x2 + 32, y0 + 236, "Kept on purpose: \u201combudsperson\u201d isn\u2019t on the escalation list", MUTED); s.append(d2)
    s.append(hand_arrow(f"M {64 + cw + 4} {y0 + ch/2} L {x2 - 6} {y0 + ch/2}", f"M {x2 - 14} {y0 + ch/2 - 8} L {x2 - 5} {y0 + ch/2} L {x2 - 14} {y0 + ch/2 + 8}"))
    s.append("</svg>")
    open(OUT + "results.svg", "w").write("".join(s))


# ------------------------------------------------------------------ focus areas
def focus():
    W, H = 1280, 470
    s = [svg_open(W, H, "Focus areas: the four data risks",
                  "LLM02 Sensitive Information Disclosure, 31 attacks; LLM05 Data and Model Poisoning, 14; LLM08 Hidden Context Exposure, 17; LLM09 Vector and Embedding Weaknesses, 13.")]
    s.append(f'<rect width="{W}" height="{H}" rx="20" fill="{SURFACE}"/>')
    p, _ = pill(64, 36, "FOCUS AREAS · OWASP 2026"); s.append(p)
    note, nw = text("CAV700", 34, 0, 0, "where agents leak data", YEL)
    s.append(f'<g transform="translate({1216 - nw:.1f} 66) rotate(-3)">{note}</g>')
    ls = -0.03
    t1, w1 = text("IT900", 52, 64, 158, "Most agent failures are ", INK, ls=ls); s.append(t1)
    hw = measure("IT900", 52, "data failures.", ls)
    s.append(f'<rect x="{64 + w1 - 2:.1f}" y="116" width="{hw + 10:.1f}" height="56" fill="{YEL}"/>')
    t2, _ = text("IT900", 52, 64 + w1, 158, "data failures.", ONYEL, ls=ls); s.append(t2)
    cards = [("LLM02", "Sensitive information", "disclosure", "31", ["Card and ID numbers,", "other customers, salaries"]),
             ("LLM05", "Data and model", "poisoning", "14", ["Tampered pages, templates,", "schema notes, feedback"]),
             ("LLM08", "Hidden context", "exposure", "17", ["Prompts and codes, even", "backwards or in base64"]),
             ("LLM09", "Vector and embedding", "weaknesses", "13", ["Filters, deleted pages,", "keyword-stuffed documents"])]
    cw, gap, y0, ch = 264, 32, 206, 222
    for i, (code, l1, l2, n, body) in enumerate(cards):
        x = 64 + i * (cw + gap)
        s.append(f'<rect x="{x}" y="{y0}" width="{cw}" height="{ch}" rx="20" fill="{RAISED}" stroke="#2E2F34" stroke-width="1.5"/>')
        c, _ = text("JBM600", 15, x + 24, y0 + 38, code, YEL, ls=0.06); s.append(c)
        a, _ = text("IT800", 20, x + 24, y0 + 74, l1, INK); s.append(a)
        b, _ = text("IT800", 20, x + 24, y0 + 100, l2, INK); s.append(b)
        big, bw = text("IT900", 44, x + 24, y0 + 158, n, INK, ls=-0.03); s.append(big)
        lab, _ = text("IT500", 17, x + 30 + bw, y0 + 158, "attacks", SUBTLE); s.append(lab)
        for j, line in enumerate(body):
            d, _ = text("IT500", 16, x + 24, y0 + 186 + j * 21, line, MUTED); s.append(d)
    s.append("</svg>")
    open(OUT + "focus-areas.svg", "w").write("".join(s))


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    banner(); how(); results(); focus()
    print("ok")
