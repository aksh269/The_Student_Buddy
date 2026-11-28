from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

# Standard DA-IICT / DAU 10-point relative grading scale
GRADE_POINTS: Dict[str, float] = {
    "AA": 10.0,
    "A+": 10.0,
    "AB": 9.0,
    "A": 9.0,
    "BB": 8.0,
    "B+": 8.0,
    "BC": 7.0,
    "B": 7.0,
    "CC": 6.0,
    "C+": 6.0,
    "CD": 5.0,
    "C": 5.0,
    "DD": 4.0,
    "D": 4.0,
    "F": 0.0,
    "FF": 0.0,
}


def grade_to_point(grade: str | float | int) -> float:
    if isinstance(grade, (int, float)):
        return float(grade)
    g = str(grade).strip().upper()
    if g in GRADE_POINTS:
        return GRADE_POINTS[g]
    try:
        return float(g)
    except ValueError as exc:
        raise ValueError(f"Unrecognized grade '{grade}'. Use AA, AB, BB, BC, CC, CD, DD, F or 0-10.") from exc


def calculate_spi_cpi(
    courses: List[Tuple[float, str | float]],
    current_cpi: Optional[float] = None,
    completed_credits: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Calculate semester SPI and projected cumulative CPI on the 10-point scale.
    Each course entry is (credits, grade).
    """
    if not courses:
        raise ValueError("At least one course with credits and grade is required.")

    sem_credits = 0.0
    sem_weighted_points = 0.0
    breakdown: List[Dict[str, Any]] = []

    for idx, (credits, grade) in enumerate(courses, start=1):
        cr = float(credits)
        pt = grade_to_point(grade)
        sem_credits += cr
        sem_weighted_points += cr * pt
        breakdown.append({
            "course": f"Course {idx}",
            "credits": cr,
            "grade": str(grade).upper(),
            "grade_point": pt,
        })

    if sem_credits <= 0:
        raise ValueError("Total semester credits must be greater than zero.")

    spi = round(sem_weighted_points / sem_credits, 2)
    projected_cpi = spi
    if current_cpi is not None and completed_credits is not None and completed_credits > 0:
        total_points = (float(current_cpi) * float(completed_credits)) + sem_weighted_points
        projected_cpi = round(total_points / (float(completed_credits) + sem_credits), 2)

    policy_alerts: List[str] = []
    if spi >= 8.50:
        policy_alerts.append(
            f"SPI {spi:.2f} meets the >= 8.50/10.00 threshold required to maintain the BS-MS Institute Fellowship."
        )
    else:
        policy_alerts.append(
            f"Note: SPI {spi:.2f} is below the 8.50/10.00 threshold for fellowship continuation (if applicable)."
        )

    if projected_cpi < 4.5:
        policy_alerts.append("Warning: CPI below 4.5 may trigger academic warning/probation rules.")

    return {
        "spi": spi,
        "semester_credits": sem_credits,
        "projected_cpi": projected_cpi,
        "breakdown": breakdown,
        "policy_alerts": policy_alerts,
    }


def parse_grade_simulation_query(query: str) -> Dict[str, Any]:
    """
    Parse natural-language grade simulator queries such as:
    - 'Calculate SPI for 4 credits AA, 3 credits AB, 4.5 credits BB'
    - 'My current CPI is 7.8 over 60 credits. If I get AA (4), AB (3), BB (3) what will my CPI be?'
    """
    q = query or ""
    # Extract current CPI & completed credits
    cpi_match = re.search(r"(?:current\s+)?cpi\s*(?:is|of|=|:)?\s*(\d+(?:\.\d+)?)", q, re.IGNORECASE)
    comp_credits_match = re.search(
        r"(?:over|with|after|completed)\s+(\d+(?:\.\d+)?)\s*credits?", q, re.IGNORECASE
    )

    courses: List[Tuple[float, str]] = []

    # Pattern 1: "4 credits AA" or "4.5 cr AB"
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:credits?|cr|c)\s*(?:of|in|with|:|=|-)?\s*\b(AA|AB|BB|BC|CC|CD|DD|FF|F|A\+|B\+|C\+|A|B|C|D)\b", q, re.IGNORECASE):
        courses.append((float(m.group(1)), m.group(2).upper()))

    # Pattern 2: "AA (4)" or "AA in 4 credits"
    if not courses:
        for m in re.finditer(r"\b(AA|AB|BB|BC|CC|CD|DD|FF|F|A\+|B\+|C\+|A|B|C|D)\b\s*(?:\(|in|for|:|-)?\s*(\d+(?:\.\d+)?)\s*(?:credits?|cr|\))", q, re.IGNORECASE):
            courses.append((float(m.group(2)), m.group(1).upper()))

    # Pattern 3: bare grade list like "AA, AB, BB, BC" -> assume 3 credits each
    if not courses:
        bare_grades = re.findall(r"\b(AA|AB|BB|BC|CC|CD|DD|FF)\b", q, re.IGNORECASE)
        for g in bare_grades:
            courses.append((3.0, g.upper()))

    return {
        "courses": courses,
        "current_cpi": float(cpi_match.group(1)) if cpi_match else None,
        "completed_credits": float(comp_credits_match.group(1)) if comp_credits_match else None,
    }
