from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, List, Optional

LOGGER = logging.getLogger(__name__)

_AUTHORITY_QUERY_RE = re.compile(
    r"\b(dean|director|registrar|board\s+of\s+studies|bos|chairman|executive\s+assistant|chancellor|vice[\s-]*chancellor)\b",
    re.IGNORECASE,
)

_ENTITY_CACHE: Optional[List[Dict[str, str]]] = None


def _doc_root() -> Path:
    return Path(__file__).resolve().parents[2] / "db" / "document" / "daiict_document"


def _clean_email(text: str) -> str:
    return (
        text.replace("[at]", "@")
        .replace("[dot]", ".")
        .replace("(at)", "@")
        .replace("(dot)", ".")
        .strip()
    )


def _load_entities_from_disk() -> List[Dict[str, str]]:
    """
    Parse authoritative leadership, dean, and key administrative role mappings
    directly from canonical DA-IICT markdown files so tables/chunk splits never drop role bindings.
    """
    root = _doc_root()
    entries: List[Dict[str, str]] = []

    # 1. Board of Studies: Dean (AP), Dean (Research), Dean (Faculty), Convenor UG
    bos_path = root / "faculty" / "boards_of_studies_v2.md"
    if bos_path.exists():
        text = bos_path.read_text(encoding="utf-8", errors="ignore")
        email_match = re.search(r"([A-Za-z0-9_.\-\[\]]+(?:\[at\]|@)[A-Za-z0-9_.\-\[\]]+)", text)
        bos_email = _clean_email(email_match.group(1)) if email_match else "dean_ap@dau.ac.in"

        for role_label, name, extra_role in re.findall(
            r"\d+\.\s+\*\*([^*:]+):\*\*\s*([^\n\-]+?)\s*-\s*([^\n]+)",
            text,
        ):
            entries.append(
                {
                    "role": role_label.strip(),
                    "name": name.strip(),
                    "office_detail": extra_role.strip(),
                    "email": bos_email if "academic programs" in role_label.lower() else "",
                    "phone": "",
                    "source_path": "faculty/boards_of_studies_v2.md",
                    "preferred_chunk_id": "faculty/boards_of_studies_v2.md_6",
                    "keywords": f"{role_label} {name} {extra_role} dean ap board of studies bos chairman",
                }
            )
        # Ensure Chairman alias for Dean AP is explicitly searchable
        if any("academic programs" in e["role"].lower() for e in entries):
            for e in entries:
                if "academic programs" in e["role"].lower():
                    e["keywords"] += " dean ap dean_ap dean academic programmes chairman"

    # 2. Public Self Disclosure 2025: Director General, Director SoT, Director SoL, Registrar
    disclosure_path = (
        root
        / "administration"
        / "daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md"
    )
    if disclosure_path.exists():
        text = disclosure_path.read_text(encoding="utf-8", errors="ignore")
        blocks = re.findall(
            r"(Director General|Director\s*-\s*School of Technology|Director\s*-\s*School of Law|Registrar)\s*\n"
            r"Name:\s*([^\n]+)\s*\n"
            r"Email:\s*([^\n]+)\s*\n"
            r"(?:Mobile|Phone):\s*([^\n]+)",
            text,
            flags=re.IGNORECASE,
        )
        for role_label, name, email, phone in blocks:
            clean_role = role_label.strip()
            kw = f"{clean_role} {name} director college institute daiict dau"
            if "law" in clean_role.lower():
                kw += " school of law sol"
            elif "registrar" in clean_role.lower():
                kw = f"registrar {name} contact mobile phone email"
            entries.append(
                {
                    "role": clean_role,
                    "name": name.strip(),
                    "office_detail": "",
                    "email": _clean_email(email),
                    "phone": phone.strip(),
                    "source_path": "administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md",
                    "preferred_chunk_id": (
                        "administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md_5"
                        if "school" in clean_role.lower() or "registrar" in clean_role.lower()
                        else "administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md_4"
                    ),
                    "keywords": kw.lower(),
                }
            )

    # 3. Dean (Students)
    ds_path = root / "student_services" / "dean_students_v2.md"
    if ds_path.exists():
        text = ds_path.read_text(encoding="utf-8", errors="ignore")
        name_m = re.search(r"current Dean is\s+\*\*([^*]+)\*\*", text, re.IGNORECASE)
        email_m = re.search(r"\*\*Email:\*\*\s*([^\s\n]+)", text)
        phone_m = re.search(r"\*\*Phone:\*\*\s*([^\n]+)", text)
        if name_m:
            entries.append(
                {
                    "role": "Dean (Students)",
                    "name": name_m.group(1).strip(),
                    "office_detail": "Associate Professor",
                    "email": _clean_email(email_m.group(1)) if email_m else "dean_students@dau.ac.in",
                    "phone": phone_m.group(1).strip() if phone_m else "",
                    "source_path": "student_services/dean_students_v2.md",
                    "preferred_chunk_id": "student_services/dean_students_v2.md_2",
                    "keywords": "dean students student services kalyan sasidhar",
                }
            )

    # 4. Staff List: Executive Assistant - Dean (AP) explicit disambiguation entry
    staff_path = root / "faculty" / "staff_list.md"
    if staff_path.exists():
        text = staff_path.read_text(encoding="utf-8", errors="ignore")
        ea_m = re.search(
            r"###\s*([^\n]+)\n+(?:[^\n]+\n+)?Executive Assistant\s*[–-]\s*Dean\s*\(AP\)\s*\n+([^\n]+)",
            text,
            re.IGNORECASE,
        )
        if ea_m:
            contact_line = ea_m.group(2).strip()
            parts = contact_line.split(None, 1)
            entries.append(
                {
                    "role": "Executive Assistant – Dean (AP)",
                    "name": ea_m.group(1).strip(),
                    "office_detail": "Staff assistant to Dean (AP) — NOT the Dean (Academic Programs)",
                    "email": _clean_email(parts[0]) if parts else "",
                    "phone": parts[1].strip() if len(parts) > 1 else "",
                    "source_path": "faculty/staff_list.md",
                    "preferred_chunk_id": "faculty/staff_list.md_67",
                    "keywords": "executive assistant dean ap pritesh panchal staff",
                }
            )

    return entries


def get_key_entities() -> List[Dict[str, str]]:
    global _ENTITY_CACHE
    if _ENTITY_CACHE is None:
        _ENTITY_CACHE = _load_entities_from_disk()
    return _ENTITY_CACHE


def _match_entries(query: str) -> List[Dict[str, str]]:
    if not query or not _AUTHORITY_QUERY_RE.search(query):
        return []
    q_lower = query.lower()
    entries = get_key_entities()
    matched: List[Dict[str, str]] = []

    want_ea = bool(re.search(r"executive\s+assistant", q_lower))
    want_dean_ap = bool(re.search(r"\bdean[\s\-\(\)]*(?:of\s+)?(?:ap|academic\s+program)|board\s+of\s+studies|\bbos\b", q_lower))
    want_dean_res = bool(re.search(r"dean[\s\-\(\)]*(?:of\s+)?(?:research|\br\b)", q_lower))
    want_dean_fac = bool(re.search(r"dean[\s\-\(\)]*(?:of\s+)?(?:faculty|\bf\b)", q_lower))
    want_dean_stu = bool(re.search(r"dean[\s\-\(\)]*(?:of\s+)?(?:student|students)", q_lower))
    want_director = bool(re.search(r"\bdirector\b", q_lower))
    want_law_dir = bool(re.search(r"school\s+of\s+law", q_lower))
    want_registrar = bool(re.search(r"\bregistrar\b", q_lower))

    for entry in entries:
        role_l = entry["role"].lower()
        if want_ea and "executive assistant" in role_l:
            matched.append(entry)
        elif want_dean_ap and not want_ea and ("academic programs" in role_l or "convenor" in role_l):
            matched.append(entry)
        elif want_dean_ap and want_ea and "academic programs" in role_l:
            matched.append(entry)
        elif want_dean_res and "research" in role_l:
            matched.append(entry)
        elif want_dean_fac and "faculty" in role_l:
            matched.append(entry)
        elif want_dean_stu and "students" in role_l:
            matched.append(entry)
        elif want_law_dir and "school of law" in role_l:
            matched.append(entry)
        elif want_director and not want_law_dir and ("director" in role_l and "law" not in role_l):
            matched.append(entry)
        elif want_registrar and "registrar" in role_l:
            matched.append(entry)

    # Deduplicate preserving order
    seen = set()
    unique: List[Dict[str, str]] = []
    for item in matched:
        key = (item["role"], item["name"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def preferred_authority_chunk_ids(query: str) -> List[str]:
    """Return canonical Chroma chunk IDs backing any institutional leadership roles in query."""
    matched = _match_entries(query)
    q_lower = (query or "").lower()
    want_ea = bool(re.search(r"executive\s+assistant", q_lower))
    seen: set[str] = set()
    ids: List[str] = []
    for item in matched:
        if "executive assistant" in item["role"].lower() and not want_ea:
            continue
        cid = item.get("preferred_chunk_id") or ""
        if cid and cid not in seen:
            seen.add(cid)
            ids.append(cid)
    return ids


def format_authority_directory_note(query: str) -> str:
    """Return a compact, role-disambiguated authority reference header when applicable."""
    matched = _match_entries(query)
    if not matched:
        return ""
    lines = ["[Verified Institutional Role & Authority Reference]"]
    for item in matched:
        parts = [f"- **{item['role']}**: {item['name']}"]
        if item.get("office_detail"):
            parts.append(f"({item['office_detail']})")
        if item.get("email"):
            parts.append(f"| Email: {item['email']}")
        if item.get("phone"):
            parts.append(f"| Phone: {item['phone']}")
        parts.append(f"[source: {item['source_path']}]")
        lines.append(" ".join(parts))
    return "\n".join(lines)
