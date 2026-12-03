from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Dict

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_ROOT = REPO_ROOT / "db" / "document" / "daiict_document"
INVENTORY_CSV = REPO_ROOT / "data_audit" / "inventory.csv"


def _infer_doc_type(rel: str) -> str:
    low = rel.lower()
    if "admissions" in low:
        return "admissions"
    if "scholarship" in low or "fellowship" in low:
        return "scholarship"
    if "academic requirement" in low or "rules" in low or "guidelines" in low or "policy" in low:
        return "policy"
    if "course" in low:
        return "course"
    if "faculty" in low or "staff" in low:
        return "faculty_directory"
    if "placement" in low:
        return "placements"
    if "programs_of_study" in low:
        return "programme_overview"
    if "student_services" in low or "contact" in low:
        return "student_services"
    if "announcement" in low or "notice" in low or "fees" in low:
        return "notice"
    return "general"


def _infer_level(programme: str, rel: str) -> str:
    low = f"{programme} {rel}".lower()
    has_ug = any(k in low for k in ("b.tech", "btech", "bs-ms", "bs_ms", "undergraduate"))
    has_pg = any(k in low for k in ("m.sc", "msc", "m.tech", "mtech", "m.des", "mdes", "postgraduate"))
    has_phd = "phd" in low or "ph.d" in low or "doctoral" in low
    levels = [lbl for cond, lbl in ((has_ug, "UG"), (has_pg, "PG"), (has_phd, "PhD")) if cond]
    return "; ".join(levels) if len(levels) == 1 else ("ALL" if not levels else "; ".join(levels))


def _infer_category(rel: str) -> str:
    low = rel.lower()
    if "nri_foreign" in low or "dafs" in low:
        return "NRI-Foreign-DAFS"
    if "gujarat" in low or "acpc" in low:
        return "Gujarat-ACPC"
    if "all_india" in low:
        return "All India"
    return "ALL"


def _upsert_frontmatter(text: str, additions: Dict[str, str]) -> str:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, flags=re.S)
    if m:
        fm_lines = m.group(1).splitlines()
        body = m.group(2)
        existing_keys = set()
        updated_lines = []
        for ln in fm_lines:
            if ":" in ln and not ln.lstrip().startswith("-"):
                k = ln.split(":", 1)[0].strip()
                existing_keys.add(k)
                if k in additions:
                    val = additions[k].replace('"', '\\"')
                    updated_lines.append(f'{k}: "{val}"')
                    continue
            updated_lines.append(ln)
        for k, v in additions.items():
            if k not in existing_keys:
                val = v.replace('"', '\\"')
                updated_lines.append(f'{k}: "{val}"')
        return "---\n" + "\n".join(updated_lines) + "\n---\n" + body
    else:
        fm_block = "\n".join(f'{k}: "{v.replace(chr(34), chr(92)+chr(34))}"' for k, v in additions.items())
        return f"---\n{fm_block}\n---\n\n{text}"


def main() -> None:
    inv: Dict[str, Dict[str, str]] = {}
    with INVENTORY_CSV.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            inv[row["path"]] = row

    updated = 0
    for rel, row in inv.items():
        path = DOCS_ROOT / rel
        if not path.is_file() or path.suffix.lower() != ".md":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        prog = row.get("detected_programs") or "ALL"
        years = [y.strip() for y in (row.get("detected_year") or "").split(";") if y.strip()]
        latest_year = max(years) if years else ""
        dup_of = (row.get("is_duplicate_of") or "").strip()

        additions = {
            "doc_type": _infer_doc_type(rel),
            "programme": prog,
            "level": _infer_level(prog, rel),
            "admission_category": _infer_category(rel),
            "academic_year": latest_year,
            "effective_from": latest_year,
            "canonical": "false" if dup_of else "true",
            "supersedes": "",
        }
        new_text = _upsert_frontmatter(text, additions)
        if new_text != text:
            path.write_text(new_text, encoding="utf-8")
            updated += 1

    print(f"Updated YAML front-matter on {updated} markdown files.")


if __name__ == "__main__":
    main()
