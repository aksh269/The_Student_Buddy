from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional


def _get_placement_dirs() -> List[Path]:
    root = Path(__file__).resolve().parents[3] / "db" / "document" / "daiict_document"
    return [
        root / "placements",
        root / "Academic" / "UG Internships",
    ]


def evaluate_placement_rules(
    ctc_lpa: Optional[float] = None,
    current_offer_ctc_lpa: Optional[float] = None,
    is_dream_company: bool = False,
    switches_used: int = 0,
    offers_rejected: int = 0,
    has_active_offer: bool = False,
) -> Dict[str, Any]:
    """
    Deterministic evaluator grounded in DAU / DA-IICT Placement Policy (2025-26):
    - Category I: CTC >= 10 LPA
    - Category II: CTC < 10 LPA
    - Dream companies lift switching restrictions; accepting Dream exits placement drive.
    - Max 1 offer rejection allowed; 2nd rejection permanently removes student from drive.
    """
    notes: List[str] = []
    eligible = True

    def categorize(ctc: Optional[float]) -> str:
        if ctc is None:
            return "Unknown"
        return "Category I (>= 10 LPA)" if ctc >= 10.0 else "Category II (< 10 LPA)"

    target_category = categorize(ctc_lpa)
    current_category = categorize(current_offer_ctc_lpa)

    if offers_rejected >= 2:
        eligible = False
        notes.append(
            "Ineligible: Under the Offer Rejection Policy, a student may reject at most 1 offer. "
            "Rejecting a 2nd offer removes the student from the placement drive."
        )
    elif offers_rejected == 1:
        notes.append(
            "Warning: You have used your 1 permitted offer rejection. "
            "Any second rejection will permanently remove you from the placement drive."
        )

    if is_dream_company:
        notes.append(
            "Dream Company Exception: Standard switching restrictions are lifted for Dream companies—all students "
            "(including already placed students) can apply. Securing a Dream offer automatically rejects all prior offers and exits the drive."
        )
    elif has_active_offer:
        if switches_used >= 1:
            eligible = False
            notes.append(
                "Standard switching restriction: You have already exhausted your single switch option "
                "(only Dream category companies remain open to you)."
            )
        else:
            if ctc_lpa is not None and current_offer_ctc_lpa is not None:
                if current_offer_ctc_lpa < 10.0 and ctc_lpa >= 10.0:
                    notes.append(
                        "Valid upgrade path: Moving from a Category II (< 10 LPA) offer to a Category I (>= 10 LPA) company."
                    )
                elif current_offer_ctc_lpa >= 10.0 and ctc_lpa < 10.0:
                    eligible = False
                    notes.append(
                        "Not eligible under standard switch rules: Target company is Category II (< 10 LPA) while you already hold a Category I offer."
                    )

    return {
        "eligible": eligible,
        "target_category": target_category,
        "current_offer_category": current_category,
        "is_dream_company": is_dream_company,
        "policy_notes": notes,
    }


def extract_placement_parameters(query: str) -> Dict[str, Any]:
    """Extract numeric CTC/LPA and policy flags from natural language query."""
    lpa_matches = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*lpa\b", query or "", re.IGNORECASE)]
    q_lower = (query or "").lower()
    return {
        "ctc_lpa": lpa_matches[-1] if lpa_matches else None,
        "current_offer_ctc_lpa": lpa_matches[0] if len(lpa_matches) >= 2 else None,
        "is_dream_company": "dream" in q_lower,
        "has_active_offer": any(w in q_lower for w in ["already placed", "current offer", "have an offer", "existing offer", "switch"]),
        "offers_rejected": 2 if "two offer" in q_lower or "2 offer" in q_lower or "second offer" in q_lower else (1 if "reject" in q_lower else 0),
    }


def search_placement_docs(query: str, max_results: int = 4) -> List[Dict[str, Any]]:
    root = Path(__file__).resolve().parents[3] / "db" / "document" / "daiict_document"
    terms = set(re.findall(r"[a-z0-9]{2,}", (query or "").lower()))
    scored: List[tuple[float, Dict[str, Any]]] = []

    for folder in _get_placement_dirs():
        if not folder.exists():
            continue
        for path in folder.rglob("*.md"):
            if not path.is_file() or path.name == "metadata_log.jsonl":
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            text_lower = text.lower()
            score = sum(min(text_lower.count(t), 5) for t in terms)
            if any(t in path.name.lower() for t in terms):
                score += 4.0
            if score > 0 or len(scored) < max_results:
                rel_path = path.relative_to(root).as_posix()
                scored.append((
                    score,
                    {
                        "id": rel_path,
                        "source_path": rel_path,
                        "title": path.stem.replace("_", " "),
                        "excerpt": text[:2000],
                    },
                ))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:max_results]]
