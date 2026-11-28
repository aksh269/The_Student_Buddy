from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List


def _get_admin_dirs() -> List[Path]:
    root = Path(__file__).resolve().parents[3] / "db" / "document" / "daiict_document"
    return [
        root / "Academic Rules-Guidelines",
        root / "Announcement",
        root / "student_services",
        root / "administration",
    ]


def search_admin_procedures(query: str, max_results: int = 4) -> List[Dict[str, Any]]:
    """Search administrative rules, leave policies, ID card, medical, and vehicle guidelines."""
    root = Path(__file__).resolve().parents[3] / "db" / "document" / "daiict_document"
    stop = {"draft", "write", "letter", "application", "email", "form", "how", "what", "procedure", "for", "the", "to", "a", "my"}
    terms = [t for t in re.findall(r"[a-z0-9]{2,}", (query or "").lower()) if t not in stop]

    scored: List[tuple[float, Dict[str, Any]]] = []
    for folder in _get_admin_dirs():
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
            name_lower = path.name.lower()
            score = 0.0
            for t in terms:
                if t in name_lower:
                    score += 6.0
                if t in text_lower:
                    score += min(text_lower.count(t), 5) * 1.5

            if score > 0:
                rel_path = path.relative_to(root).as_posix()
                scored.append((
                    score,
                    {
                        "id": rel_path,
                        "source_path": rel_path,
                        "title": path.stem.replace("_", " "),
                        "excerpt": text[:2500],
                    },
                ))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:max_results]]


def detect_application_type(query: str) -> str:
    q = (query or "").lower()
    if any(w in q for w in ["leave", "medical", "sick", "missed exam", "in-sem", "end-sem", "absent"]):
        return "exam_or_medical_leave"
    if any(w in q for w in ["id card", "identity card", "lost id"]):
        return "id_card_replacement"
    if any(w in q for w in ["withdrawal", "drop semester", "withdraw"]):
        return "semester_withdrawal"
    if any(w in q for w in ["late registration", "fine", "course adjustment"]):
        return "late_registration"
    if any(w in q for w in ["vehicle", "bike", "scooter", "parking"]):
        return "vehicle_permit"
    return "general_request"


def build_application_template(application_type: str) -> str:
    templates = {
        "exam_or_medical_leave": (
            "Subject: Application for Medical / Emergency Examination Leave\n\n"
            "To,\nThe Dean (Academics),\nDA-IICT / Dhirubhai Ambani University, Gandhinagar\n\n"
            "Respected Sir/Madam,\n\n"
            "I am [Student Name], Student ID [Student ID], enrolled in [Program & Semester]. "
            "Due to [illness / medical emergency / family emergency] from [Start Date] to [End Date], "
            "I was unable to appear for the [In-Semester / End-Semester] examination for [Course Code(s)].\n\n"
            "As per the Student Leave Policy, I am submitting this application within 3 days of the missed examination(s), "
            "along with the attached medical certificate from a registered medical practitioner / supporting documentation.\n\n"
            "I kindly request approval for a re-examination or alternative assessment.\n\n"
            "Sincerely,\n[Student Name]\n[Student ID] | [Phone / Email]"
        ),
        "id_card_replacement": (
            "Subject: Request for Duplicate / Replacement Student ID Card\n\n"
            "To,\nThe Student Services / Administration Office,\nDA-IICT / DAU, Gandhinagar\n\n"
            "Respected Sir/Madam,\n\n"
            "I, [Student Name] (ID: [Student ID], Program: [Program]), wish to report the loss/damage of my Student ID card "
            "and request issuance of a duplicate ID card. I have completed the prescribed fee payment / supporting declaration.\n\n"
            "Sincerely,\n[Student Name] | [Student ID]"
        ),
        "semester_withdrawal": (
            "Subject: Application for Semester Withdrawal\n\n"
            "To,\nThe Dean (Academics),\nDA-IICT / DAU, Gandhinagar\n\n"
            "Respected Sir/Madam,\n\n"
            "Due to [reason causing >3 consecutive weeks of absence], I am unable to continue academic sessions this semester "
            "and formally request semester withdrawal as per institutional academic guidelines.\n\n"
            "Sincerely,\n[Student Name] | [Student ID]"
        ),
    }
    return templates.get(application_type, templates["exam_or_medical_leave"])
