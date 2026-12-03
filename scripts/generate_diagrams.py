"""Generate 8 consistent SVG diagrams and render them to PNG in Microsoft Edge at 2x scale."""
from __future__ import annotations

from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "docs" / "img"

FONT = "Inter, 'Segoe UI', Arial, sans-serif"
NAVY = "#1E3A5F"
BLUE = "#3B82F6"
BLUE_BG = "#EFF6FF"
TEAL = "#0D9488"     # Accent: New or changed in this project
TEAL_BG = "#CCFBF1"
AMBER = "#D97706"
AMBER_BG = "#FEF3C7"
SLATE_BG = "#F8FAFC"
BORDER = "#CBD5E1"
TEXT = "#0F172A"
MUTED = "#475569"


def svg_header(width: int, height: int, title: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="font-family:{FONT};background:#FFFFFF;">
  <defs>
    <filter id="shadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#0F172A" flood-opacity="0.08"/>
    </filter>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{NAVY}"/>
    </marker>
    <marker id="arrow-teal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{TEAL}"/>
    </marker>
  </defs>
  <text x="{width//2}" y="34" text-anchor="middle" font-size="20" font-weight="700" fill="{NAVY}">{title}</text>
'''


def legend(x: int, y: int) -> str:
    return f'''  <g transform="translate({x},{y})">
    <rect x="0" y="0" width="14" height="14" rx="3" fill="{BLUE_BG}" stroke="{BLUE}" stroke-width="2"/>
    <text x="22" y="12" font-size="12" fill="{MUTED}">Existing / Core</text>
    <rect x="145" y="0" width="14" height="14" rx="3" fill="{TEAL_BG}" stroke="{TEAL}" stroke-width="2"/>
    <text x="167" y="12" font-size="12" font-weight="600" fill="{TEAL}">New or Changed in This Project</text>
    <rect x="385" y="0" width="14" height="14" rx="3" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="2"/>
    <text x="407" y="12" font-size="12" fill="{AMBER}">Decision / Gate</text>
  </g>'''


def box(x: int, y: int, w: int, h: int, title: str, sub: str = "", kind: str = "core") -> str:
    if kind == "new":
        fill, stroke, tcol = TEAL_BG, TEAL, NAVY
    elif kind == "gate":
        fill, stroke, tcol = AMBER_BG, AMBER, NAVY
    elif kind == "neutral":
        fill, stroke, tcol = SLATE_BG, BORDER, TEXT
    else:
        fill, stroke, tcol = BLUE_BG, BLUE, NAVY
    lines = [
        f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="2" filter="url(#shadow)"/>'
    ]
    if sub:
        lines.append(f'  <text x="{x + w/2}" y="{y + h/2 - 6}" text-anchor="middle" font-size="14" font-weight="700" fill="{tcol}">{title}</text>')
        lines.append(f'  <text x="{x + w/2}" y="{y + h/2 + 14}" text-anchor="middle" font-size="12" fill="{MUTED}">{sub}</text>')
    else:
        lines.append(f'  <text x="{x + w/2}" y="{y + h/2 + 5}" text-anchor="middle" font-size="14" font-weight="700" fill="{tcol}">{title}</text>')
    return "\n".join(lines)


def arrow(x1: int, y1: int, x2: int, y2: int, label: str = "", teal: bool = False) -> str:
    m = "url(#arrow-teal)" if teal else "url(#arrow)"
    col = TEAL if teal else NAVY
    out = f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="2" marker-end="{m}"/>'
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 7
        out += f'\n  <text x="{mx}" y="{my}" text-anchor="middle" font-size="11" font-weight="600" fill="{col}">{label}</text>'
    return out


def build_diag1() -> str:
    s = svg_header(1060, 270, "Figure 1: StudentBuddy at a Glance")
    s += box(30, 85, 140, 74, "1. Student Asks", "Web or mobile chat", "neutral")
    s += arrow(170, 122, 200, 122)
    s += box(200, 85, 150, 74, "2. Safety &amp; Clarity", "Refuse unsafe / ask slot", "new")
    s += arrow(350, 122, 380, 122, "Clear", True)
    s += box(380, 85, 155, 74, "3. Search Docs", "Meaning + keywords", "core")
    s += arrow(535, 122, 565, 122)
    s += box(565, 85, 155, 74, "4. Pick Passages", "Remove duplicates", "new")
    s += arrow(720, 122, 750, 122)
    s += box(750, 85, 145, 74, "5. Write Answer", "Grounded + sources", "core")
    s += arrow(895, 122, 925, 122)
    s += box(925, 85, 115, 74, "6. Check", "No loops", "new")
    s += legend(270, 225)
    return s + "\n</svg>"


def build_diag2() -> str:
    s = svg_header(1000, 400, "Figure 2: Before vs After Architecture")
    s += f'  <rect x="30" y="60" width="440" height="280" rx="12" fill="{SLATE_BG}" stroke="{BORDER}" stroke-width="1.5"/>'
    s += f'  <text x="250" y="88" text-anchor="middle" font-size="16" font-weight="700" fill="{MUTED}">Before (Original Pipeline)</text>'
    s += box(60, 110, 380, 48, "1. Static Boilerplate Expansion", "Appended JEE/NRI/ACPC to every query", "neutral")
    s += arrow(250, 158, 250, 178)
    s += box(60, 178, 380, 48, "2. Unlabelled &amp; Duplicate Corpus", "559 files, 151 near-duplicate groups", "neutral")
    s += arrow(250, 226, 250, 246)
    s += box(60, 246, 380, 58, "3. No Clarification / Weak Checks", "Guessed on vague queries; contradictions", "neutral")

    s += f'  <rect x="530" y="60" width="440" height="280" rx="12" fill="{TEAL_BG}" fill-opacity="0.25" stroke="{TEAL}" stroke-width="2"/>'
    s += f'  <text x="750" y="88" text-anchor="middle" font-size="16" font-weight="700" fill="{TEAL}">After (Updated StudentBuddy)</text>'
    s += box(560, 110, 380, 48, "1. 3-Layer Clarification + Memory", "Asks programme/meaning with quick buttons", "new")
    s += arrow(750, 158, 750, 178, "", True)
    s += box(560, 178, 380, 48, "2. Clean Hybrid Search + Dedup", "558 labelled docs, alias expansion, RRF", "new")
    s += arrow(750, 226, 750, 246, "", True)
    s += box(560, 246, 380, 58, "3. Grounded Prompt + Safety + Retry", "Refuses unsafe, abstains if missing, 4096 cap", "new")
    s += legend(250, 362)
    return s + "\n</svg>"


def build_diag3() -> str:
    s = svg_header(1040, 270, "Figure 3: How the Knowledge Base Was Built")
    s += box(30, 85, 170, 76, "Raw Documents", "559 markdown files", "core")
    s += arrow(200, 123, 235, 123)
    s += box(235, 85, 185, 76, "Clean &amp; Deduplicate", "151 duplicate groups", "new")
    s += arrow(420, 123, 455, 123, "", True)
    s += box(455, 85, 185, 76, "Add Metadata Labels", "Programme, year, topic", "new")
    s += arrow(640, 123, 675, 123, "", True)
    s += box(675, 85, 165, 76, "Split into Sections", "Structured chunks", "core")
    s += arrow(840, 123, 875, 123)
    s += box(875, 85, 140, 76, "Search Indexes", "Dense + Keyword", "core")
    s += legend(260, 225)
    return s + "\n</svg>"


def build_diag4() -> str:
    s = svg_header(1060, 300, "Figure 4: One Question, Step by Step (Real Live Test)")
    s += box(30, 80, 175, 80, "Student Asks", "\"What are gate timings?\"", "neutral")
    s += arrow(205, 120, 240, 120)
    s += box(240, 80, 195, 80, "Clarification Gate", "Detects 2 meanings (~12 ms)", "new")
    s += arrow(435, 120, 470, 120, "Click option", True)
    s += box(470, 80, 185, 80, "Hybrid Search", "Dense + BM25 (~1.0 s)", "core")
    s += arrow(655, 120, 690, 120)
    s += box(690, 80, 175, 80, "LLM Answer", "Qwen3-14B (~12.2 s)", "core")
    s += arrow(865, 120, 900, 120)
    s += box(900, 80, 135, 80, "Grounded Reply", "Cited + checked", "new")
    s += f'  <text x="530" y="205" text-anchor="middle" font-size="13" fill="{MUTED}">Example from live Edge test &amp; e2e_final.json (Q10): Clarification prevented mixing up GATE exam dates with campus gate hours.</text>'
    s += legend(270, 250)
    return s + "\n</svg>"


def build_diag5() -> str:
    s = svg_header(980, 390, "Figure 5: The Clarification Decision Tree")
    s += box(30, 160, 190, 70, "Incoming Query", "\"fees\" / \"B.Tech ICT fees\"", "neutral")
    s += arrow(220, 195, 260, 195)
    s += box(260, 155, 200, 80, "Layer A: Word Rule", "Bare \"fees\" or \"gate\"?", "gate")
    s += arrow(360, 155, 360, 105, "Yes", True)
    s += box(260, 48, 220, 56, "Ask Corpus Options", "\"Which programme?\" + buttons", "new")
    s += arrow(460, 195, 510, 195, "No")
    s += box(510, 155, 200, 80, "Layer B/C: Slot &amp; Spread", "Short &amp; missing programme?", "gate")
    s += arrow(610, 155, 610, 105, "Yes", True)
    s += box(510, 48, 220, 56, "Ask Missing Detail", "e.g., \"Which semester?\"", "new")
    s += arrow(710, 195, 760, 195, "Clear")
    s += box(760, 160, 190, 70, "Search Documents", "\"B.Tech ICT fees\" -> direct", "core")
    s += legend(240, 335)
    return s + "\n</svg>"


def build_diag6() -> str:
    s = svg_header(980, 340, "Figure 6: How We Evaluated (Old vs New Method)")
    s += box(40, 85, 410, 175, "Old Evaluation (Baseline)", "138 queries, same-model judge only, no clarifier test", "neutral")
    s += arrow(450, 172, 520, 172, "Upgraded", True)
    s += box(520, 85, 420, 175, "New Multi-Stage Evaluation", "132 deduped gold + 84 vague/specific + 75 Edge UI tests", "new")
    s += f'  <text x="730" y="220" text-anchor="middle" font-size="12" fill="{NAVY}">+ 30-query human judge audit (86.7% agreement) + load test</text>'
    s += legend(240, 295)
    return s + "\n</svg>"


def build_diag7() -> str:
    s = svg_header(1040, 430, "Figure 7: Team Responsibilities (Data Ownership + Pipeline Stages)")
    # Row 1: Admissions Pair
    s += f'  <text x="520" y="68" text-anchor="middle" font-size="14" font-weight="700" fill="{MUTED}">Row 1 — Admissions Data Ownership (Collection, Cleaning, Labelling, Gold Q&amp;A)</text>'
    s += box(60, 82, 430, 70, "Purav Shah (202518020)", "B.Tech &amp; BS-MS admissions, eligibility, seats, fee structures", "core")
    s += box(550, 82, 430, 70, "Divya Mashruwala (202518042)", "PG &amp; PhD admissions, scholarships, fellowships, placements", "core")
    # Row 2: Academics Pair
    s += f'  <text x="520" y="182" text-anchor="middle" font-size="14" font-weight="700" fill="{MUTED}">Row 2 — Academics &amp; Campus Data Ownership</text>'
    s += box(60, 196, 430, 70, "Aksh Patel (202518046)", "Courses, curriculum, grading, exams, attendance, rechecking", "core")
    s += box(550, 196, 430, 70, "Sanil Shah (202518060)", "Hostel, campus services, faculty, student policies, events", "core")
    # Row 3: Shared Pipeline Stages
    s += f'  <text x="520" y="298" text-anchor="middle" font-size="14" font-weight="700" fill="{TEAL}">Row 3 — Shared Engineering &amp; Evaluation Pipeline Stages</text>'
    s += box(40, 312, 225, 76, "Ingestion &amp; Dedup", "Divya Mashruwala", "new")
    s += box(285, 312, 225, 76, "Search &amp; Deployment", "Purav Shah", "new")
    s += box(530, 312, 225, 76, "Clarifier &amp; Guardrails", "Aksh Patel", "new")
    s += box(775, 312, 225, 76, "Eval, Edge UI &amp; Report", "Sanil Shah", "new")
    return s + "\n</svg>"


def build_diag8() -> str:
    s = svg_header(1020, 310, "Figure 8: System Deployment (Local App + Lightning AI GPU)")
    s += box(30, 95, 185, 80, "Student Browser", "React + Vite UI", "core")
    s += arrow(215, 135, 255, 135, "SSE")
    s += box(255, 95, 240, 80, "StudentBuddy App", "FastAPI, Search, Guardrails", "new")
    s += arrow(495, 135, 555, 135, "HTTPS (.env)")
    s += box(555, 65, 225, 72, "LLM on Lightning GPU", "Qwen3-14B-AWQ (4096 ctx)", "core")
    s += arrow(495, 150, 555, 190, "Optional")
    s += box(555, 162, 225, 72, "Reranker on Lightning", "bge-reranker-v2-m3 (pending)", "gate")
    s += box(815, 95, 175, 80, "Local Indexes", "ChromaDB + BM25", "neutral")
    s += legend(250, 265)
    return s + "\n</svg>"


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    diagrams = [
        ("diag1_system_at_a_glance", build_diag1()),
        ("diag2_before_vs_after", build_diag2()),
        ("diag3_knowledge_base", build_diag3()),
        ("diag4_one_question_step_by_step", build_diag4()),
        ("diag5_clarification_tree", build_diag5()),
        ("diag6_evaluation_method", build_diag6()),
        ("diag7_team_responsibilities", build_diag7()),
        ("diag8_deployment", build_diag8()),
    ]
    for name, svg in diagrams:
        (IMG_DIR / f"{name}.svg").write_text(svg, encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 600}, device_scale_factor=2)
        for name, _ in diagrams:
            svg_path = (IMG_DIR / f"{name}.svg").resolve().as_uri()
            page.goto(svg_path, wait_until="load")
            el = page.locator("svg")
            el.screenshot(path=str(IMG_DIR / f"{name}.png"))
        browser.close()
    print(f"Generated {len(diagrams)} SVG+PNG diagrams in {IMG_DIR}")


if __name__ == "__main__":
    main()
