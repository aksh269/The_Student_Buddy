# Conflicting, Duplicate, & Outdated Documents

## 1. Resolution Rule (Enforced in Retrieval & Generation)
1. **Newest Effective Date Wins:** When multiple documents cover the same policy, fee structure, or leadership role across different years (`academic_year` / `effective_from`), prefer the document with the **latest effective date**.
2. **Never Mix Years in One Answer:** State the exact academic year / batch / effective date the answer applies to.
3. **Canonical Version Preference:** For duplicate families (`_v2.md` vs base `.md` vs `_tab.md` vs `_pdf.md`), mark one `canonical: true` and `supersedes` on older variants, and deduplicate before reranking.

---

## 2. Known Duplicate Families (from `data_audit/inventory.csv`)
| Family | Canonical File (`canonical: true`) | Non-Canonical / Duplicate Files (`canonical: false`) |
| :--- | :--- | :--- |
| Hostel Rules | `student_services/rules/hostel_rules_and_regulations_v2.md` | `student_services/rules/hostel_rules_and_regulations.md`, `student_services/daiict_ac_in_sites_default_files_other_files_hostel_rules_and_regulations_pdf.md` |
| Dean (Students) | `student_services/dean_students_v2.md` | `student_services/dean_students.md`, `student_services/dean_students_tab.md` |
| Student Leave Policy | `student_services/rules/student_leave_policy.md` | `Academic Rules-Guidelines/Student Leave Policy insem and end sem exam AY2021-22.md`, `student_services/daiict_ac_in_sites_default_files_other_files_student_leave_policy_wef_ay2021_22_.md` |
| Grievance Redressal | `student_services/committees/grievance_redressal_cell_v2.md` | `student_services/committees/grievance_redressal_cell.md` |
| Location & Contact | `student_services/contact/location_contact_v2.md` | `student_services/contact/location_contact.md` |
| Examination Rules | `student_services/rules/examination_rules.md` | `Academic Rules-Guidelines/Examinations Related/Examination Rules for Students.md` |
| Vehicle Rules | `student_services/rules/vehicle_rules_for_students.md` | `Academic Rules-Guidelines/DA-IICT_Vehicle Rules for Student.md`, `administration/daiict_ac_in_sites_default_files_other_files_da_iict_vehicle_rules_for_students_.md` |
| Placement Stats | `placements/placement_statistics_2025_26_v2.md` | `placements/daiict_ac_in_sites_default_files_other_files_placement_brochure_2025_26_pdf.md` |
| M.Tech ICT Academic Req | `Academic/academic requirement/Ar_M Tech_(ICT)_Program_wef 2022-23.md` | `Academic/academic requirement/Ar_M Tech_(ICT)_Program_wef 2022-23 (1).md` |

---

## 3. Outdated / Year-Specific Documents
- **Fee Structures & Notices**: `Academic/Registration and Fees Payment Notice Winter 2025-26.md` and 2026 Admissions pages (`Admissions/Admissions/*/All_India.md`, `Gujarat.md`, `NRI_Foreign.md`, `Admissions.md`) supersede 2021–2024 fee notices.
- **Leadership / Director**: `placements/placement_statistics_2025_26_v2.md` & `administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md` (`Prof. Tathagata Bandyopadhyay`, Director General) supersede `website/daiict_ac_in_director.md` (`Dr. G. Venkatesh`).
- **Summer Research Internship**: `Academic/UG Internships/Guidlines/Introduction for Summer Research Internship 2005.md` and `Summer Research Internship 2005_Methodology.md` are from **2005** and must not be cited as 2026 stipend/project policy.
- **Academic Requirements (`Ar_*.md`)**: Batch-specific (`wef 2021-22`, `wef 2022-23`, `wef 2023-24`, `wef 2024-25`) — must match the user's programme & batch year.
