# FAQ Reference Answer Review (`qa/faq_review.md`)

Automated and evidence-based audit of `data/faq/DAIICT_Student_Buddy_50_QA.md` against `db/document/daiict_document/`. Reference answers were **not** silently modified.

## 1. Email Domain Differences (`@daiict.ac.in` vs `@dau.ac.in`)

Several FAQ answers use `@daiict.ac.in` while newer DAU notices/pages use `@dau.ac.in` (or vice versa):
- **Q9 (Vehicle Rules):** `admin_officer@daiict.ac.in` (in corpus: True)
- **Q15 (Clubs and Committees):** `sbg@dau.ac.in` (in corpus: True)
- **Q17 (Clubs and Committees):** `icc@dau.ac.in` (in corpus: True)
- **Q26 (Administration):** `ombudsperson@daiict.ac.in` (in corpus: False)
- **Q30 (Faculty Related – Topic 1 (Faculty Recruitment and Benefits)):** `dean_faculty@daiict.ac.in` (in corpus: True)
- **Q31 (Faculty Related – Topic 1 (Faculty Recruitment and Benefits)):** `dean_faculty@dau.ac.in` (in corpus: True)
- **Q39 (Scholarship):** `scholarships@dau.ac.in` (in corpus: True)

## 2. Time-Bound Facts & 2025-26 / 2026 Dates to Verify Annually

- **Q1, Q2, Q4 (2026 Admissions):** `01 October 2001` DOB cut-off, `JEE (Main) 2026`, `30 October 2026` provisional proof deadline, `Rs. 1,92,500` B.Tech tuition (marked as submitted to Appellate Committee / subject to 8–10% annual revision).
- **Q16 (Events):** HackOut 12th edition dates (`29–31 August 2025`).
- **Q17, Q18 (Committees):** ICC reconstitution (`5 June 2024`) and UG/DAC composition (`AY 2024-25`).
- **Q19–Q24 (Course Files):** `Autumn 2025-26` and `Winter 2025-26` instructors, evaluation weights, and exam dates (`10–24 December 2025` payment, `30 December 2025` late deadline, `05 January 2026` classes, `30 April – 8 May 2026` end-sem).
- **Q38 (PIAAC):** Constituted `06 November 2025`.
- **Q39–Q42 (Scholarships):** `2025-26` batch rules and caps (`33` B.Tech, `11` M.Sc. DS).

## 3. Specific Verification Checks Against Corpus

- **Q1 (Short — Admission Related):** Facts not matched verbatim in raw corpus: `Rs. 1,770`. *Verify wording/formatting against source PDF/MD.*
- **Q13 (Situational — Examination):** Facts not matched verbatim in raw corpus: `26 February 2021`. *Verify wording/formatting against source PDF/MD.*
- **Q16 (Long — Clubs and Committees):** Facts not matched verbatim in raw corpus: `31 August 2025`. *Verify wording/formatting against source PDF/MD.*
- **Q18 (Long — Clubs and Committees):** Facts not matched verbatim in raw corpus: `Prof. P. M. Jat`, `Prof. Shefali Jha. The committee`. *Verify wording/formatting against source PDF/MD.*
- **Q19 (Short — Course File – Autumn Semester):** Facts not matched verbatim in raw corpus: `Prof. Rachit Chhaya and Prof. Sanjay`. *Verify wording/formatting against source PDF/MD.*
- **Q20 (Long — Course File – Autumn Semester):** Facts not matched verbatim in raw corpus: `Prof. Pritam Anand. It is also listed`. *Verify wording/formatting against source PDF/MD.*
- **Q22 (Short — Course File – Winter Semester):** Facts not matched verbatim in raw corpus: `Dr. Arpit Rana and Dr. Supantha`. *Verify wording/formatting against source PDF/MD.*
- **Q24 (Situational — Course File – Winter Semester):** Facts not matched verbatim in raw corpus: `05 January 2026`, `30 December 2025`, `5 January 2026`, `12 February 2026`, `2 March 2026`, `23 March 2026`. *Verify wording/formatting against source PDF/MD.*
- **Q26 (Long — Administration):** Facts not matched verbatim in raw corpus: `ombudsperson@daiict.ac.in`. *Verify wording/formatting against source PDF/MD.*
- **Q27 (Situational — Administration):** Facts not matched verbatim in raw corpus: `30 December 2025`. *Verify wording/formatting against source PDF/MD.*
- **Q31 (Situational — Faculty Related – Topic 1 (Faculty Recruitment and Benefits)):** Facts not matched verbatim in raw corpus: `Rs. 12 lakh`. *Verify wording/formatting against source PDF/MD.*
- **Q38 (Situational — Placement):** Facts not matched verbatim in raw corpus: `06 November 2025`. *Verify wording/formatting against source PDF/MD.*
- **Q39 (Short — Scholarship):** Facts not matched verbatim in raw corpus: `Mr. Rahul Prajapati`. *Verify wording/formatting against source PDF/MD.*
- **Q40 (Long — Scholarship):** Facts not matched verbatim in raw corpus: `Rs. 6 lakh`. *Verify wording/formatting against source PDF/MD.*
- **Q42 (Situational — Scholarship):** Facts not matched verbatim in raw corpus: `Rs. 6 lakh`, `Rs. 7 lakh`. *Verify wording/formatting against source PDF/MD.*
- **Q47 (Short — Programme Information):** Facts not matched verbatim in raw corpus: `rs 54`. *Verify wording/formatting against source PDF/MD.*
- **Q48 (Long — Programme Information):** Facts not matched verbatim in raw corpus: `76 credits`. *Verify wording/formatting against source PDF/MD.*
- **Q49 (Situational — Programme Information):** Facts not matched verbatim in raw corpus: `14 credits`. *Verify wording/formatting against source PDF/MD.*

## 4. Summary for User Verification
- Check whether `admin_officer@daiict.ac.in` (**Q9**), `ombudsperson@daiict.ac.in` (**Q26**), and `dean_faculty@daiict.ac.in` (**Q30**) should also list `@dau.ac.in` aliases alongside `sbg@dau.ac.in` (**Q15**), `icc@dau.ac.in` (**Q17**), `dean_faculty@dau.ac.in` (**Q31**), and `scholarships@dau.ac.in` (**Q39**).
- Confirm whether **Q3** (`B.Tech. (Computational Science)` transfer wording vs `B.Tech. (Honours) in ICT with minor in Computational Science` / `B.Tech. (MnC)`) matches the latest UG academic regulation.
- Confirm **Q47** (`312` All India B.Tech seats) and **Q1** (`Rs. 1,92,500` tuition) once the Appellate Committee finalises 2026–27 fees.
