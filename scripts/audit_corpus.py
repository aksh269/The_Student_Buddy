from __future__ import annotations

import csv
import hashlib
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from db.get_connection import get_chroma_client

DOCS_ROOT = REPO_ROOT / "db" / "document" / "daiict_document"
OUT_CSV = REPO_ROOT / "data_audit" / "inventory.csv"

PROGRAM_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("B.Tech ICT", re.compile(r"\bb\.?\s*tech\.?\s*(?:\(?\s*ict\s*\)?|in\s+information\s+and\s+communication)", re.I)),
    ("B.Tech Honours", re.compile(r"\bb\.?\s*tech\.?\s*\(?honours\)?|\bict[\s-]*cs\b", re.I)),
    ("B.Tech MnC", re.compile(r"\bmnc\b|mathematics\s+and\s+computing", re.I)),
    ("B.Tech EVD", re.compile(r"\bevd\b|electronics\s+and\s+vlsi", re.I)),
    ("B.Tech CS&AI", re.compile(r"\bcs\s*&\s*ai\b|computer\s+science\s+and\s+ai", re.I)),
    ("BS-MS IT", re.compile(r"\bbs[\s-]*ms\b.*\bit\b|\bbsms\b.*\bit\b", re.I)),
    ("BS-MS AI", re.compile(r"\bbs[\s-]*ms\b.*\bai\b|\bbsms\b.*\bai\b", re.I)),
    ("M.Sc. IT", re.compile(r"\bm\.?\s*sc\.?\s*\(?it\)?|m\.?\s*sc\.?\s+in\s+information\s+technology", re.I)),
    ("M.Sc. DS", re.compile(r"\bm\.?\s*sc\.?\s*\(?ds\)?|data\s+science", re.I)),
    ("M.Sc. AA", re.compile(r"\bm\.?\s*sc\.?\s*\(?aa\)?|agriculture\s+analytics", re.I)),
    ("M.Tech ICT", re.compile(r"\bm\.?\s*tech\.?\b", re.I)),
    ("M.Des CD", re.compile(r"\bm\.?\s*des\.?\b.*\bcd\b|communication\s+design", re.I)),
    ("M.Des IUxD", re.compile(r"\biuxd\b|interaction\s+and\s+user\s+experience", re.I)),
    ("PhD", re.compile(r"\bph\.?\s*d\.?\b|doctoral", re.I)),
]

YEAR_RE = re.compile(
    r"(?:ay|academic\s+year|w\.?e\.?f\.?|effective\s+(?:from)?|batch\s+of|autumn|winter|monsoon|spring)?\s*"
    r"(20(?:1\d|2[0-9])(?:[-–/]\d{2,4})?)",
    re.I,
)


def _load_chroma_chunk_counts() -> Dict[str, int]:
    counts: Dict[str, int] = defaultdict(int)
    try:
        client = get_chroma_client(str(REPO_ROOT / "db" / "chroma_db"))
        col = client.get_collection("documents_collection")
        data = col.get(include=["metadatas"])
        for meta in data.get("metadatas") or []:
            if not meta:
                continue
            sp = str(meta.get("source_path") or meta.get("source_file") or "").replace("\\", "/")
            if sp:
                counts[sp] += 1
    except Exception as exc:
        print(f"Warning: could not read ChromaDB chunk counts: {exc}")
    return counts


def _detect_title(text: str, rel_path: str) -> str:
    m_fm = re.search(r'^title:\s*["\']?(.+?)["\']?\s*$', text[:1200], re.M | re.I)
    if m_fm:
        return m_fm.group(1).strip()
    m_h1 = re.search(r"^#\s+(.+)$", text, re.M)
    if m_h1:
        return m_h1.group(1).strip()
    return Path(rel_path).stem.replace("_", " ")


def _detect_programs(text: str, rel_path: str) -> str:
    combined = f"{rel_path}\n{text[:4000]}"
    found = [name for name, pat in PROGRAM_PATTERNS if pat.search(combined)]
    return "; ".join(found) if found else "ALL"


def _detect_years(text: str, rel_path: str) -> str:
    combined = f"{rel_path}\n{text[:3000]}"
    years: List[str] = []
    for m in YEAR_RE.finditer(combined):
        y = m.group(1)
        if y not in years:
            years.append(y)
    return "; ".join(years[:5]) if years else ""


def _normalize_for_dedup(text: str) -> str:
    # Strip YAML front-matter and whitespace to detect exact/near-exact duplicates
    body = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text, flags=re.S)
    return re.sub(r"\s+", " ", body).strip().lower()


def _is_empty_or_garbage(text: str) -> str:
    stripped = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text, flags=re.S).strip()
    if len(stripped) < 40:
        return "empty_or_too_short"
    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
    non_heading = [ln for ln in lines if not ln.startswith("#")]
    if not non_heading:
        return "headers_only"
    alnum = sum(ch.isalnum() for ch in stripped)
    if alnum / max(len(stripped), 1) < 0.35:
        return "low_alnum_garbage"
    if stripped.count("\ufffd") > 5:
        return "encoding_garbage"
    return ""


def _canonical_family_key(rel_path: str) -> str:
    p = Path(rel_path)
    stem = p.stem.lower()
    stem = re.sub(r"(?:_v\d+|_tab|_pdf)$", "", stem)
    stem = stem.replace("daiict_ac_in_sites_default_files_other_files_", "")
    stem = re.sub(r"[^a-z0-9]+", "_", stem).strip("_")
    return stem


def main() -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    chunk_counts = _load_chroma_chunk_counts()

    files = sorted(
        p for p in DOCS_ROOT.rglob("*")
        if p.is_file() and p.name != "metadata_log.jsonl"
    )

    # First pass: collect normalized hashes and stem families
    records = []
    hash_to_canonical: Dict[str, str] = {}
    family_members: Dict[str, List[str]] = defaultdict(list)

    for path in files:
        rel = path.relative_to(DOCS_ROOT).as_posix()
        category = rel.split("/")[0] if "/" in rel else "root"
        size = path.stat().st_size
        text = path.read_text(encoding="utf-8", errors="replace") if path.suffix.lower() in {".md", ".txt"} else ""
        norm = _normalize_for_dedup(text) if text else ""
        norm_hash = hashlib.sha256(norm.encode("utf-8")).hexdigest() if norm else ""

        fam = _canonical_family_key(rel)
        family_members[fam].append(rel)

        if norm_hash and norm_hash not in hash_to_canonical:
            hash_to_canonical[norm_hash] = rel

        records.append({
            "path": rel,
            "folder_category": category,
            "size": size,
            "num_chunks": chunk_counts.get(rel, chunk_counts.get(path.name, 0)),
            "detected_title": _detect_title(text, rel) if text else path.stem,
            "detected_programs": _detect_programs(text, rel) if text else "ALL",
            "detected_year": _detect_years(text, rel) if text else "",
            "norm_hash": norm_hash,
            "family": fam,
            "empty_or_garbage": _is_empty_or_garbage(text) if path.suffix.lower() in {".md", ".txt"} else "binary_pdf",
        })

    # Choose canonical representative per stem family (prefer _v2 > shortest clean path in rules/student_services)
    family_canonical: Dict[str, str] = {}
    for fam, members in family_members.items():
        if len(members) <= 1:
            continue
        def _rank(m: str) -> Tuple[int, int, str]:
            # Prefer _v2, then shorter/cleaner name, avoid _tab/_pdf
            is_v2 = 0 if "_v2" in m.lower() else 1
            is_tab_pdf = 1 if ("_tab" in m.lower() or "_pdf" in m.lower() or "daiict_ac_in_" in m.lower()) else 0
            return (is_tab_pdf, is_v2, len(m), m)
        family_canonical[fam] = sorted(members, key=_rank)[0]

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "path",
                "folder_category",
                "size",
                "num_chunks",
                "detected_title",
                "detected_programs",
                "detected_year",
                "is_duplicate_of",
                "empty_or_garbage",
            ],
        )
        writer.writeheader()
        for rec in records:
            dup_of = ""
            h = rec["norm_hash"]
            if h and hash_to_canonical.get(h) and hash_to_canonical[h] != rec["path"]:
                dup_of = hash_to_canonical[h]
            elif rec["family"] in family_canonical and family_canonical[rec["family"]] != rec["path"]:
                dup_of = family_canonical[rec["family"]]

            writer.writerow({
                "path": rec["path"],
                "folder_category": rec["folder_category"],
                "size": rec["size"],
                "num_chunks": rec["num_chunks"],
                "detected_title": rec["detected_title"],
                "detected_programs": rec["detected_programs"],
                "detected_year": rec["detected_year"],
                "is_duplicate_of": dup_of,
                "empty_or_garbage": rec["empty_or_garbage"],
            })

    total = len(records)
    dups = sum(1 for r in records if (r["norm_hash"] and hash_to_canonical.get(r["norm_hash"]) != r["path"]) or (r["family"] in family_canonical and family_canonical[r["family"]] != r["path"]))
    garbage = sum(1 for r in records if r["empty_or_garbage"])
    print(f"Wrote {OUT_CSV}: {total} files, {dups} duplicates/near-duplicates, {garbage} flagged empty/garbage/binary.")


if __name__ == "__main__":
    main()
