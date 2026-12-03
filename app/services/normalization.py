from __future__ import annotations

import difflib
import re
from typing import Dict, List, Optional, Tuple

# Domain vocabulary for fuzzy typo cleanup before intent/entity matching
DOMAIN_VOCAB: Tuple[str, ...] = (
    "eligibility",
    "curriculum",
    "syllabus",
    "scholarship",
    "scholarships",
    "fellowship",
    "fellowships",
    "hostel",
    "hostels",
    "admission",
    "admissions",
    "programme",
    "programmes",
    "program",
    "programs",
    "placement",
    "placements",
    "attendance",
    "rechecking",
    "examination",
    "examinations",
    "registration",
    "semester",
    "internship",
    "cafeteria",
    "timetable",
    "masters",
    "bachelors",
    "postgraduate",
    "undergraduate",
    "doctoral",
    "document",
    "documents",
    "certificate",
    "grievance",
    "sabbatical",
    "probation",
    "transcript",
    "categories",
    "category",
    "categorise",
    "backlog",
    "credits",
    "grading",
    "structure",
    "timings",
    "medical",
    "relaxation",
    "tuition",
    "counselling",
    "withdrawal",
    "refund",
)

_PRESERVE_UPPER_RE = re.compile(r"^[A-Z0-9&-]{2,}$")


def correct_query_typos(query: str) -> str:
    """Fix obvious spelling mistakes on domain words using fuzzy matching."""
    if not query:
        return query
    vocab_set = set(DOMAIN_VOCAB)

    def _replace_word(match: re.Match[str]) -> str:
        word = match.group(0)
        if len(word) < 5 or _PRESERVE_UPPER_RE.match(word):
            return word
        low = word.lower()
        if low in vocab_set:
            return word
        hits = difflib.get_close_matches(low, DOMAIN_VOCAB, n=1, cutoff=0.80)
        if hits:
            return hits[0]
        return word

    return re.sub(r"\b[A-Za-z]{4,}\b", _replace_word, query)


# Canonical alias map for query normalization and retrieval expansion
ALIAS_MAP: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(?:da-?iict|daiict|dau|dhirubhai\s+ambani\s+university)\b", re.I), "DAU DA-IICT Dhirubhai Ambani University"),
    (re.compile(r"\bmnc\b", re.I), "Mathematics and Computing (MnC)"),
    (re.compile(r"\bevd\b", re.I), "Electronics and VLSI Design (EVD)"),
    (re.compile(r"\biuxd\b", re.I), "Intelligent User Experience Design (IUxD)"),
    (re.compile(r"\bm\.?\s*sc\.?\s*\(?aa\)?\b|\bagriculture\s+analytics\b", re.I), "M.Sc. (Agriculture Analytics) (AA)"),
    (re.compile(r"\bm\.?\s*sc\.?\s*\(?ds\)?\b|\bdata\s+science\b", re.I), "M.Sc. (Data Science) (DS)"),
    (re.compile(r"\bsbg\b", re.I), "Student Body Government (SBG)"),
    (re.compile(r"\brbg\b", re.I), "Research Body Government (RBG)"),
    (re.compile(r"\bdac\b", re.I), "Disciplinary Action Committee (DAC)"),
    (re.compile(r"\bhmc\b", re.I), "Hostel Management Committee (HMC)"),
    (re.compile(r"\bpiaa?c\b", re.I), "Placements and Internship Affairs Action Committee (PIAAC)"),
    (re.compile(r"\bspc\b", re.I), "Student Placement Cell (SPC)"),
    (re.compile(r"\bisc\b", re.I), "International Students Cell (ISC)"),
    (re.compile(r"\bdafs\b", re.I), "Direct Admission of Foreign and NRI Students (DAFS)"),
    (re.compile(r"\bacpc\b", re.I), "Admission Committee for Professional Courses (ACPC)"),
    (re.compile(r"\bcpi\b|\bcgpa\b", re.I), "CPI CGPA"),
    (re.compile(r"\bspi\b", re.I), "SPI SGPA"),
    (re.compile(r"\bict[\s-]*cs\b|\bhonours\b", re.I), "B.Tech. (Honours) in ICT with minor in Computational Science"),
    (re.compile(r"\bict\b", re.I), "Information and Communication Technology (ICT)"),
    (re.compile(r"\bdean[\s\-\(\)]*ap\b", re.I), "Dean (Academic Programs) Dean AP"),
    (re.compile(r"\bdean[\s\-\(\)]*r\b", re.I), "Dean (Research)"),
    (re.compile(r"\bdean[\s\-\(\)]*f\b", re.I), "Dean (Faculty)"),
    (re.compile(r"\bsot\b", re.I), "School of Technology (SoT)"),
    (re.compile(r"\bsol\b", re.I), "School of Law (SoL)"),
    (re.compile(r"\bpgpc\b", re.I), "Postgraduate Programme Committee (PGPC)"),
    (re.compile(r"\bugpc\b", re.I), "Undergraduate Programme Committee (UGPC)"),
    (re.compile(r"\bbtp\b", re.I), "B.Tech Project (BTP)"),
    (re.compile(r"\behc\b", re.I), "Electronics Hobby Club (EHC)"),
    (re.compile(r"\bmstc\b", re.I), "Microsoft Student Technical Club (MSTC)"),
    (re.compile(r"\bcins\b", re.I), "Cyber Information and Network Security Club (CINS)"),
]

_PROGRAMME_DETECTORS: List[Tuple[str, re.Pattern[str]]] = [
    ("B.Tech ICT", re.compile(r"\bb\.?\s*tech\.?\s*(?:\(?\s*ict\s*\)?|in\s+ict)\b", re.I)),
    ("B.Tech MnC", re.compile(r"\bmnc\b|mathematics\s+and\s+computing", re.I)),
    ("B.Tech EVD", re.compile(r"\bevd\b|vlsi", re.I)),
    ("B.Tech CS&AI", re.compile(r"\bcs\s*&\s*ai\b|computer\s+science\s+and\s+ai", re.I)),
    ("B.Tech Honours", re.compile(r"\bict[\s-]*cs\b|\bhonours\b", re.I)),
    ("B.Tech", re.compile(r"\bb\.?\s*tech\.?\s+(?:program(?:me)?s|merit|merit-cum-means|hest|scholarship)\b", re.I)),
    ("BS-MS IT", re.compile(r"\bbs[\s-]*ms\b.*\bit\b|\bbsms\b.*\bit\b", re.I)),
    ("BS-MS AI", re.compile(r"\bbs[\s-]*ms\b.*\bai\b|\bbsms\b.*\bai\b", re.I)),
    ("M.Sc. IT", re.compile(r"\bm\.?\s*sc\.?\s*\(?\s*(?:it|information\s+technology)\s*\)?", re.I)),
    ("M.Sc. DS", re.compile(r"\bm\.?\s*sc\.?\s*\(?\s*(?:ds|data\s+science)\s*\)?|msc\s+data\s+science", re.I)),
    ("M.Sc. AA", re.compile(r"\bm\.?\s*sc\.?\s*\(?\s*(?:aa|agriculture\s+analytics)\s*\)?", re.I)),
    ("M.Tech ICT", re.compile(r"\bm\.?\s*tech\.?\b", re.I)),
    ("M.Des CD", re.compile(r"\bm\.?\s*des\.?\b.*\bcd\b|communication\s+design", re.I)),
    ("M.Des IUxD", re.compile(r"\biuxd\b|user\s+experience", re.I)),
    ("M.Des", re.compile(r"\bm\.?\s*des\.?\b", re.I)),
    ("PhD", re.compile(r"\bph\.?\s*d\.?\b|doctoral", re.I)),
]


def normalize_query_aliases(query: str) -> str:
    """Fix typos and append canonical alias expansions only for abbreviations present in the query."""
    if not query:
        return query
    cleaned = correct_query_typos(query)
    q_low = cleaned.lower()
    additions: List[str] = []
    for pat, expansion in ALIAS_MAP:
        if pat.search(cleaned):
            missing = [tok for tok in expansion.split() if tok.lower().strip("()") not in q_low]
            if missing:
                additions.append(expansion)
    if not additions:
        return cleaned
    return f"{cleaned} ({' '.join(additions)})"


def extract_query_entities(query: str) -> Dict[str, Optional[str]]:
    """Extract programme, level, admission_category, and academic_year from a user query."""
    q = correct_query_typos(query or "")
    programme: Optional[str] = None
    for name, pat in _PROGRAMME_DETECTORS:
        if pat.search(q):
            programme = name
            break

    level: Optional[str] = None
    if re.search(r"\b(?:ug|undergrad(?:uate)?|bachelors?(?:'s)?|b\.?\s*tech|bs[\s-]*ms)\b", q, re.I):
        level = "UG"
    elif re.search(
        r"\b(?:pg|post[\s-]*graduate|masters?(?:'s)?(?:\s+degree)?|m\.?\s*sc|m\.?\s*tech|m\.?\s*des|ms)\b",
        q,
        re.I,
    ) and not re.search(r"\bbs[\s-]*ms\b", q, re.I):
        level = "PG"
    elif re.search(r"\b(?:ph\.?\s*d|doctoral)\b", q, re.I):
        level = "PhD"
    elif programme:
        if programme.startswith("B.") or programme.startswith("BS-MS"):
            level = "UG"
        elif programme.startswith("M."):
            level = "PG"
        elif programme == "PhD":
            level = "PhD"

    admission_category: Optional[str] = None
    if re.search(r"\b(?:nri|foreign|dafs)\b", q, re.I):
        admission_category = "NRI-Foreign-DAFS"
    elif re.search(r"\b(?:gujarat|acpc)\b", q, re.I):
        admission_category = "Gujarat-ACPC"
    elif re.search(r"\ball\s+india\b|\bjee\b", q, re.I):
        admission_category = "All India"

    m_year = re.search(r"\b(20\d{2}(?:[-–]\d{2,4})?)\b", q)
    academic_year = m_year.group(1) if m_year else None

    return {
        "programme": programme,
        "level": level,
        "admission_category": admission_category,
        "academic_year": academic_year,
    }
