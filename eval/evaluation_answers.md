# StudentBuddy Evaluation Answers

- **Dataset:** `dataset.csv` (32 questions)
- **Model:** `Qwen/Qwen3-14B-AWQ`
- **Generated:** 2026-11-28 15:25:48

---

## Q01 (`short_factual`)

**Question:** who is the director of the college

- **Agent:** `rag` | **Latency:** `10526.5 ms`
- **Top Sources:** `faculty/daiict_ac_in_sites_default_files_other_files_faculty_handbook_pdf.md`, `administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md`, `faculty/staff_list.md`, `administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md`, `student_services/rules/UGC-Regulations-for-Curbing-Ragging.md`

**Answer:**

Director General: Dr. Tathagata Bandyopadhyay  
Email: director_general@dau.ac.in  
Phone: 079-68261572, 079-68261700  

Director - School of Technology: Dr. G. Venkatesh  
Email: director_sot@dau.ac.in  
Phone: 079-68261565, 079-68261700  

The specific title "Director of the college" is not explicitly mentioned in the evidence.

---

## Q02 (`short_factual`)

**Question:** give the name of dean ap

- **Rewritten Query:** give the name of dean ap (Dean (Academic Programs) Dean AP)
- **Agent:** `rag` | **Latency:** `5653.4 ms`
- **Top Sources:** `faculty/boards_of_studies_v2.md`, `faculty/daiict_ac_in_sites_default_files_other_files_faculty_handbook_pdf.md`, `website/daiict_ac_in_dean_academic_programs.md`, `Academic/academic requirement/Ar_Ph D Program_EnggScience_wef 2024-25 as of July 2024.md`, `Academic Rules-Guidelines/Examinations Related/Guidelines of Exams Malpractices.md`

**Answer:**

Prof. Bhaskar Chaudhury  
- Email: dean_ap@dau.ac.in  
- Role: Dean (Academic Programs), Chairman of the Board of Studies  
- Additional responsibilities: Presiding over UGPC and PGPC committees, constituting synopsis committees for PhD candidates, and handling matters related to academic administration and examinations.

---

## Q03 (`short_factual`)

**Question:** what is the email of dean students

- **Agent:** `rag` | **Latency:** `2400.5 ms`
- **Top Sources:** `student_services/dean_students.md`, `student_services/dean_students.md`, `student_services/dean_students_v2.md`, `student_services/dean_students_tab.md`, `student_services/dean_students_tab.md`

**Answer:**

dean_students@dau.ac.in

---

## Q04 (`short_factual`)

**Question:** what are the prerequisites for CS301?

- **Agent:** `academic_advisor` | **Latency:** `2927.9 ms`
- **Top Sources:** `Academic/Course/Course_Files_Winter_2025_26/Course Booklet of Winter 2025-26.md`, `Academic/Course/Course_Files_Winter_2025_26/Winter_2025_26_Individual_Course_Files/CS301-High-Performance-Computing-winter26 - Bhaskar Chaudhury.md`, `Academic/Course/Course_Files_Winter_2025_26/Course Booklet of Winter 2025-26.md`, `Academic/Course/Course_Files_Autumn_2026-27/IT457_CloudComputing - kalyan sasidhar P S.md`, `Academic/academic requirement/Ar_MTech(CS&ML)_Program_wef 2021-22.md`

**Answer:**

Understanding of algorithms and data structures. Good background in C programming and Linux. Basic understanding of Computer Architecture.

---

## Q05 (`short_factual`)

**Question:** how many student clubs are there at DAU?

- **Agent:** `rag` | **Latency:** `1813.8 ms`
- **Top Sources:** `student_services/dean_students_v2.md`, `student_services/dean_students.md`, `student_services/dean_students.md`, `student_services/alumni/alumni_chapter_membership_drive.md`, `student_services/dean_students_tab.md`

**Answer:**

22 student clubs.

---

## Q06 (`short_factual`)

**Question:** what is the CTC threshold for Category I companies?

- **Agent:** `placement` | **Latency:** `2178.8 ms`
- **Top Sources:** `placements/company_categorization_rules_v2.md`, `placements/placement_switching_mechanics_v2.md`, `placements/company_categorization_rules_v2.md`, `placements/placement_statistics_2025_26_v2.md`, `placements/daiict_ac_in_sites_default_files_other_files_placement_brochure_2025_26_pdf.md`

**Answer:**

10 LPA and Above.

---

## Q07 (`short_factual`)

**Question:** who is the registrar of DAU?

- **Agent:** `rag` | **Latency:** `6036.9 ms`
- **Top Sources:** `administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md`, `faculty/staff_list.md`, `administration/daiict_ac_in_sites_default_files_other_files_dau_policy_against_sexual_harassmen.md`, `Academic/Academic_issue_resolution_Procedure-2.pdf`, `student_services/dean_students.md`

**Answer:**

Mr. Siddharth Swaminarayan is the Registrar of DAU. His email is registrar@dau.ac.in, and his phone numbers are 079-68261567 and 079-68261700. His profile can be found at https://www.dau.ac.in/executive-registrar.

---

## Q08 (`short_factual`)

**Question:** what SPI is required to continue the BS-MS Institute Fellowship?

- **Rewritten Query:** what SPI is required to continue the BS-MS Institute Fellowship? | SPI required continue BS-MS Institute Fellowship
- **Agent:** `rag` | **Latency:** `7133.1 ms`
- **Top Sources:** `scholarships DAIICT 2026/BS-MS_Institute_Fellowships.md`, `scholarships DAIICT 2026/BS-MS_Scholarships.md`, `scholarships DAIICT 2026/BS-MS_Institute_Fellowships.md`, `scholarships DAIICT 2026/B.Tech._DAFS_Merit_Scholarships.md`, `Admissions/Admissions/DUAL PROGRAMS/BS_MS_AI/Admissions.md`

**Answer:**

Students must secure an SPI of 8.50/10.00 or above in each semester to continue the BS-MS Institute Fellowship. If the SPI falls below 8.50/10.00 in any semester, the fellowship will not be granted in the subsequent semester. However, if the student achieves an SPI of 8.50/10.00 or above in a later semester, the fellowship will be reinstated from the following semester.

---

## Q09 (`long_detailed`)

**Question:** I missed my mid-semester examination because I was hospitalized with fever for four days. Can you explain the exact procedure, who I should address my application to, within how many days I must submit it, and what supporting documents are mandatory?

- **Rewritten Query:** I missed my mid-semester examination because I was hospitalized with fever for four days. Can you explain the exact procedure, who I should address my application to, within how many days I must submit it, and what supporting documents are mandatory? | I missed my mid-semester examination because I was hospitalized with fever for four days. Can you explain the exact procedure | who I should address my application to, within how many days I must submit it | what supporting documents are mandatory
- **Agent:** `rag` | **Latency:** `11404.0 ms`
- **Top Sources:** `student_services/daiict_ac_in_sites_default_files_other_files_student_leave_policy_wef_ay2021_22_.md`, `Academic Rules-Guidelines/Student Leave Policy insem and end sem exam AY2021-22.md`, `Academic Rules-Guidelines/International Students_Rules and Guidelines.md`, `programs_of_study/doctoral_program/ph_d.md`, `student_services/rules/student_leave_policy.md`

**Answer:**

- Procedure: Apply for leave by submitting a leave application proforma to the office of Dean (Academics).  
- Address application to: Office of Dean (Academics).  
- Submission deadline: Within three days from the missing examination date(s).  
- Supporting documents: A proper medical certificate issued by or duly approved by a registered medical practitioner.  
- Additional information: Upon approval, the Dean (Academics) will communicate with the concerned faculty and student.  
- Re-examination: The faculty can conduct re-examination or provide other mode of assessment only after approval of the leave application.  
- No further adjustment: If a student misses re-examination/assessment, there will not be any further adjustment.  
- Missing evidence: No specific information is provided about the format of the leave application proforma.

---

## Q10 (`long_detailed`)

**Question:** Explain in detail the offer rejection policy during campus placements including how an offer is officially considered rejected, how many rejections are allowed, and what happens if a student rejects a second offer.

- **Rewritten Query:** Explain in detail the offer rejection policy during campus placements including how an offer is officially considered rejected | how many rejections are allowed | what happens if a student rejects a second offer
- **Agent:** `rag` | **Latency:** `15285.7 ms`
- **Top Sources:** `placements/daiict_ac_in_sites_default_files_other_files_placement_brochure_2025_26_pdf.md`, `placements/offer_rejection_policy_v2.md`, `placements/placement_statistics_2025_26_v2.md`, `placements/offer_rejection_policy_v2.md`, `programs_of_study/postgraduate_programs/m_des_communication_design.md`

**Answer:**

Offer Rejection Policy During Campus Placements:
- An offer is officially considered rejected if: (1) the student informs the placement office in writing only, or (2) the student fails to accept the offer within the time period declared by the company or placement cell.
- A student is permitted to reject **one offer maximum**. This is typically allowed while exercising a valid switch option or managing parallel recruitment processes.
- If a student rejects a second offer, they will be **immediately removed from the placement drive**. This applies whether the rejection is explicit or implicit (e.g., abandoning the recruitment process midway).

What Happens If a Student Rejects a Second Offer:
- Rejecting a second offer results in the student being **permanently removed** from the placement drive.
- This applies to any explicit rejection of a Job (J) only or Internship + Job (I + J) offer from a Category I or Category II Company.
- Additionally, such actions may lead to disciplinary action by the Placement and Internship Affairs and Action Committee (PIAAC).
- If a student upgrades to a higher category company via a successful switch, the previous offer is automatically considered rejected.

---

## Q11 (`long_detailed`)

**Question:** Describe the complete eligibility rules, fellowship band, and SPI continuation criteria for the BS-MS Institute Fellowships at DAU starting from the 2026-27 batch.

- **Rewritten Query:** Describe the complete eligibility rules, fellowship band, and SPI continuation criteria for the BS-MS Institute Fellowships at DAU starting from the 2026-27 batch. | complete eligibility rules fellowship band SPI continuation criteria BS-MS Institute Fellowships at DAU starting from 2026-27 batch
- **Agent:** `rag` | **Latency:** `14712.5 ms`
- **Top Sources:** `scholarships DAIICT 2026/BS-MS_Institute_Fellowships.md`, `scholarships DAIICT 2026/BS-MS_Scholarships.md`, `scholarships DAIICT 2026/BS-MS_Institute_Fellowships.md`, `scholarships DAIICT 2026/B.Tech._Institute_Fellowships.md`, `scholarships DAIICT 2026/BS-MS_Institute_Fellowships.md`

**Answer:**

Eligibility rules: Students must be top performers in categories like National-Level Entrance Examinations (JEE Mains or CUET), DAU Entrance Test, or have Exceptional Board Performance / Recognised Olympiad Achievements. Female students ranked 1-10 in National-Level Entrance Examinations are eligible for the Girls Students Fellowship.  
Fellowship band: Full semester tuition fee for all types of fellowships.  
SPI continuation criteria: Students must secure an SPI of 8.50/10.00 or above in each semester. If the SPI falls below 8.50/10.00 in any semester, the fellowship will not be granted in the subsequent semester. However, if the student achieves an SPI of 8.50/10.00 or above in a later semester, the fellowship will be reinstated from the following semester.  
Missing: No specific details on the application process or deadlines for BS-MS Institute Fellowships.

---

## Q12 (`long_detailed`)

**Question:** Under the Dream Category Companies Policy, if a student is already placed in a Category II company and has used their switch option, can they still apply for a Dream company, and what happens to their previous offer if selected?

- **Rewritten Query:** Under the Dream Category Companies Policy, if a student is already placed in a Category II company and has used their switch option, can they still apply for a Dream company, and what happens to their previous offer if selected? | Under the Dream Category Companies Policy, if a student is already placed in a Category II company and has used their switch option, can they still apply for a Dream company | what happens to their previous offer if selected | Under the Dream Category Companies Policy, if a student is already placed in a Category II company and has used their switch option, can they still apply for a Dream company, and what happens to their previous offer if selected? All India Category JEE Main Gujarat ACPC NRI Foreign DAFS eligibility selection criteria
- **Agent:** `rag` | **Latency:** `3179.9 ms`
- **Top Sources:** `placements/placement_statistics_2025_26_v2.md`, `placements/dream_category_exceptions_v2.md`, `placements/placement_switching_mechanics_v2.md`, `placements/daiict_ac_in_sites_default_files_other_files_placement_brochure_2025_26_pdf.md`, `placements/placement_switching_mechanics_v2.md`

**Answer:**

Yes, the student can still apply for a Dream company. If selected, their previous offer is automatically rejected.

---

## Q13 (`long_detailed`)

**Question:** What are the rules for B.Tech students wanting to pursue a Minor in Robotics and Autonomous Systems, including credit requirements and eligibility criteria?

- **Rewritten Query:** What are the rules for B.Tech students wanting to pursue a Minor in Robotics and Autonomous Systems, including credit requirements and eligibility criteria? | What are the credit requirements for a Minor in Robotics and Autonomous Systems for B.Tech students? | What are the eligibility criteria for B.Tech students to pursue a Minor in Robotics and Autonomous Systems? | What are the rules for B.Tech students to apply for a Minor in Robotics and Autonomous Systems?
- **Agent:** `rag` | **Latency:** `39128.8 ms`
- **Top Sources:** `Academic/Minor_RAS_Policy_Document.md`, `programs_of_study/undergraduate_programs/b_tech_ict.md`, `programs_of_study/undergraduate_programs/b_tech_ict.md`, `programs_of_study/undergraduate_programs/b_tech_ict.md`, `Academic Rules-Guidelines/Honours-Minor Policy(Minor_Robotic and Autonomous)/Minor_Robotic and Autonomous System_Policy_Document.md`

**Answer:**

- **Eligibility Criteria**: Students must have a minimum CPI of 6.5 at the end of the 3rd semester to apply for the B.Tech. (Hons.) in ICT with a Minor in RAS. A maximum of 30 students will be allowed to enroll for the minor, and selection will be based on descending order of CPI if more than 30 applications are received.
- **Credit Requirements**: Students must complete a minimum of 15 credits (5 courses) in the RAS minor, including 3 core courses and 2 elective courses. Additionally, students must complete a Minor Mini Project (MMP) as part of the RAS minor.
- **Enrollment Rules**: Students can choose to enroll in the RAS minor at the end of the 3rd semester or in Semester 4. Once a student drops out of the minor, they cannot re-enroll. Lateral entry to the minor is not allowed.
- **Course Access**: RAS core and elective courses are open to all students under the Technical Elective (TE) category, even if they are not enrolled in the minor. However, only enrolled students can choose RAS electives from the 5th semester onwards.
- **Completion Requirements**: Students must obtain passing grades in all five designated honors courses (three core and two electives) for the minor to graduate with the B.Tech. (Hons.) in ICT with a Minor in Robotics and Autonomous Systems degree.

---

## Q14 (`long_detailed`)

**Question:** Explain the procedure for getting a duplicate student ID card if a student loses their original card, including where to apply and any charges.

- **Rewritten Query:** Explain the procedure for getting a duplicate student ID card if a student loses their original card, including where to apply and any charges. | How to apply for a duplicate student ID card | Where to apply for a duplicate student ID card | Charges for getting a duplicate student ID card
- **Agent:** `rag` | **Latency:** `12203.0 ms`
- **Top Sources:** `Announcement/Student ID Card Procedure.md`, `Announcement/Student ID Card Procedure.md`, `student_services/alumni/alumni_id_card_application.md`, `Academic Rules-Guidelines/International Students_Rules and Guidelines.md`, `Announcement/Fees-Payment/How_To_Pay_fees_Autumn_2025-26_onwards.md`

**Answer:**

Apply for a duplicate ID card in the prescribed form (available in the announcement folder) to the Registrar’s office and pay a fee of Rs. 500/- to the Accounts department of the Institute. The duplicate ID card is usually issued within 3-5 working days after receiving the application and fees.  
Charges: Rs. 500/-  
Where to apply: Registrar’s office  
Processing time: 3-5 working days

---

## Q15 (`long_detailed`)

**Question:** What is the policy and fine structure if a student misses the semester registration deadline and needs late registration or course adjustment?

- **Rewritten Query:** What is the policy for late registration for students who miss the semester registration deadline? | What are the fines or penalties for late registration or course adjustment? | What is the process for course adjustment after missing the registration deadline? | Are there any exceptions or special circumstances for late registration?
- **Agent:** `rag` | **Latency:** `20450.3 ms`
- **Top Sources:** `Academic Rules-Guidelines/Policy for Late Registration or Course Adjustment and Fixation of Fine.md`, `Academic Rules-Guidelines/Policy for Late Registration or Course Adjustment and Fixation of Fine.md`, `Academic/academic requirement/Ar_BTech(EVD)_wef_2023-24.md`, `Academic/academic requirement/Ar_MSc(DS)_wef_2024-25 as of October 2024.md`, `Academic/academic requirement/Ar_Ph D Program_EnggScience_wef 2024-25 as of July 2024.md`

**Answer:**

Policy for late registration: Students who miss the registration deadline can register during the late registration period (about one week after the registration date) by paying the specified late registration fee. In exceptional cases, the Dean (Academic Programs), on the recommendation of the Post-Graduate Committee (PGC), may allow registration beyond the late registration period, but only for thesis credits.

Fine structure for late registration or course adjustment:
- Registration within the Add/Drop Course Adjustment period: Rs. 2500/- if fees not paid, or Rs. 2500/- + applicable fine for late payment.
- Registration after Add/Drop Course Adjustment period: Rs. 5000/- if fees not paid, or Rs. 5000/- + applicable fine for late payment.
- Missed to register some course(s) after the last date of add and drop courses: Rs. 2500/-.
- Amendment in registration after the last date of add and drop courses: Rs. 5000/-.
- Drop a course after the last date of add and drop courses: Rs. 1000/- per course or Rs. 2500/-, whichever is less.

Process for course adjustment after missing the registration deadline: Not found.

---

## Q16 (`long_detailed`)

**Question:** Summarize the responsibilities and structure of the Board of Studies at DA-IICT including who chairs it and who the ex-officio members are.

- **Rewritten Query:** Summarize the responsibilities and structure of the Board of Studies at DA-IICT including who chairs it and who the ex-officio members are. | Summarize the responsibilities and structure of the Board of Studies at DA-IICT including who chairs it | who the ex-officio members are | Summarize responsibilities structure Board Studies at DA-IICT including who chairs it who ex-officio members
- **Agent:** `rag` | **Latency:** `8926.9 ms`
- **Top Sources:** `Academic Rules-Guidelines/International Students_Rules and Guidelines.md`, `faculty/daiict_ac_in_sites_default_files_other_files_faculty_handbook_pdf.md`, `student_services/alumni/alumni.md`, `faculty/boards_of_studies_v2.md`, `faculty/boards_of_studies_v2.md`

**Answer:**

The Board of Studies at DA-IICT is responsible for academic oversight and guidance related to academic programs. It is chaired by Prof. Bhaskar Chaudhury, who serves as the Dean (Academic Programs) ex-officio. The ex-officio members include Prof. P.M. Jat (Convenor, UG Programs), Dean (Academic Programs), Dean (Research), and Dean (Faculty). The board consists of 5 members in total, with specific roles and affiliations as detailed in the evidence. The exact responsibilities of the board are not specified in the evidence.

---

## Q17 (`multipart_compound`)

**Question:** who is dean ap and give the name of that person also give the name of the director

- **Rewritten Query:** who is dean ap and give the name of that person also give the name of the director (Dean (Academic Programs) Dean AP Director of the college DA-IICT DAU) | who is dean ap (Dean (Academic Programs) Dean AP) | give the name of the director (Director of the college DA-IICT DAU) | who dean ap name that person also name director Dean Academic Programs Dean AP Director college DA-IICT DAU
- **Agent:** `rag` | **Latency:** `5112.9 ms`
- **Top Sources:** `faculty/boards_of_studies_v2.md`, `administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md`, `administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md`, `faculty/daiict_ac_in_sites_default_files_other_files_faculty_handbook_pdf.md`, `student_services/dean_students_v2.md`

**Answer:**

Dean (Academic Programs) - Prof. Bhaskar Chaudhury  
Director General - Dr. Tathagata Bandyopadhyay  
Director - School of Technology - Dr. G. Venkatesh

---

## Q18 (`multipart_compound`)

**Question:** Who is the Dean (Research), who is the Dean (Faculty), and who is the Dean (Students) at DAU?

- **Rewritten Query:** Who is the Dean (Research), who is the Dean (Faculty), and who is the Dean (Students) at DAU? | Who is the Dean (Research) at DAU | who is the Dean (Faculty) at DAU | who is the Dean (Students) at DAU
- **Agent:** `rag` | **Latency:** `6941.0 ms`
- **Top Sources:** `student_services/dean_students_v2.md`, `faculty/boards_of_studies_v2.md`, `administration/daiict_ac_in_nep_2020.md`, `student_services/dean_students.md`, `student_services/dean_students.md`

**Answer:**

- **Dean (Research):** Prof. Yash Vasavada  
- **Dean (Faculty):** Prof. Maniklal Das  
- **Dean (Students):** Dr. P. S. Kalyan Sasidhar (Email: dean_students@dau.ac.in | Phone: (+91) 079-68261560 (Extn: 560))

---

## Q19 (`multipart_compound`)

**Question:** List the 8 student committees and also tell me the email of the AI Club and the Electronics Hobby Club convener.

- **Rewritten Query:** List the 8 student committees and also tell me the email of the AI Club and the Electronics Hobby Club convener. | List the 8 student committees | tell me the email of the AI Club and the Electronics Hobby Club convener | 8 student committees also email AI Club Electronics Hobby Club convener
- **Agent:** `rag` | **Latency:** `7995.7 ms`
- **Top Sources:** `student_services/dean_students_v2.md`, `student_services/dean_students_v2.md`, `student_services/dean_students.md`, `student_services/dean_students_tab.md`, `student_services/dean_students_v2.md`

**Answer:**

- **Student Committees:**
  - Academic Committee
  - Annual Festival Committee
  - Cafeteria Management Committee (CMC)
  - Cultural Committee
  - Hostel Management Committee (HMC)
  - TechSupport Committee
  - Sports Committee
  - Student Placement Cell (SPC)

- **AI Club Convener Email:** ai_club@dau.ac.in
- **Electronics Hobby Club Convener Email:** ehc@dau.ac.in

---

## Q20 (`multipart_compound`)

**Question:** What is the difference between Category I and Category II companies in placement, and what is the maximum number of offers a student can reject?

- **Rewritten Query:** What is the difference between Category I and Category II companies in placement, and what is the maximum number of offers a student can reject? | What is the difference between Category I and Category II companies in placement | what is the maximum number of offers a student can reject | difference between Category I Category II companies placement maximum number offers student reject
- **Agent:** `rag` | **Latency:** `4735.7 ms`
- **Top Sources:** `placements/placement_statistics_2025_26_v2.md`, `placements/daiict_ac_in_sites_default_files_other_files_placement_brochure_2025_26_pdf.md`, `placements/offer_rejection_policy_v2.md`, `placements/placement_statistics_2025_26_v2.md`, `placements/daiict_ac_in_sites_default_files_other_files_placement_brochure_2025_26_pdf.md`

**Answer:**

Category I companies offer final offers that cannot be switched once accepted, while Category II companies allow a switch if the next offer is at least 1.5 times the CTC of the initial offer. The maximum number of offers a student can reject is one.

---

## Q21 (`multipart_compound`)

**Question:** Who teaches CS301 High Performance Computing and what are its prerequisites, and who teaches DS601?

- **Rewritten Query:** Who teaches CS301 High Performance Computing | what are its prerequisites | who teaches DS601
- **Agent:** `rag` | **Latency:** `7447.7 ms`
- **Top Sources:** `Academic/Course/Course_Files_Winter_2025_26/Winter_2025_26_Individual_Course_Files/IT632_SoftwareEngg_Winter2026 - JayPrakash Lalchandani.md`, `Academic/Course/Course_Files_Winter_2025_26/Winter_2025_26_Individual_Course_Files/CS408_ComputationalFinance_Winter26 - Arnab Kumar Ray.md`, `Academic/Course/Course_Files_Winter_2025_26/Course Booklet of Winter 2025-26.md`, `Academic/Course/Course_Files_Winter_2025_26/Course Booklet of Winter 2025-26.md`, `Academic/Course/Course_Files_Winter_2025_26/Winter_2025_26_Individual_Course_Files/SC444_GameTheory_Winter2026 - G Venkatesh.md`

**Answer:**

- CS301 High Performance Computing: Not found in the provided evidence.
- Prerequisites for CS301 High Performance Computing: Introductory Calculus, Probability and Statistics, Introductory Computational Physics and Numerical and computational methods. Some experience with scientific computing and programming (in Python) would be beneficial.
- DS601: Taught by Prof. Bhaskar Chaudhury.

---

## Q22 (`multipart_compound`)

**Question:** What is the anti-ragging policy at DAU, and who is the Executive Assistant to Dean (AP)?

- **Rewritten Query:** What is the anti-ragging policy at DAU, and who is the Executive Assistant to Dean (AP)? (Dean (Academic Programs) Dean AP) | What is the anti-ragging policy at DAU | who is the Executive Assistant to Dean (AP) (Dean (Academic Programs) Dean AP) | anti-ragging policy at DAU who Executive Assistant Dean AP Dean Academic Programs Dean AP
- **Agent:** `rag` | **Latency:** `8245.8 ms`
- **Top Sources:** `faculty/staff_list.md`, `faculty/boards_of_studies_v2.md`, `student_services/dean_students_v2.md`, `student_services/dean_students_v2.md`, `faculty/daiict_ac_in_sites_default_files_other_files_faculty_handbook_pdf.md`

**Answer:**

Anti-ragging is strictly prohibited at DAU and is a criminal offense; consequences include disciplinary action and legal proceedings. Information is available on the Dean (Students) page at [www.daiict.ac.in/dean-students](https://www.daiict.ac.in/dean-students).

- Executive Assistant to Dean (AP): Pritesh Panchal  
  - Email: pritesh_panchal@dau.ac.in  
  - Phone: (+91) 079-68261733

---

## Q23 (`multipart_compound`)

**Question:** What are the contact details of the Registrar and who is the Director of School of Law?

- **Rewritten Query:** What are the contact details of the Registrar and who is the Director of School of Law? | What are the contact details of the Registrar | who is the Director of School of Law | contact details Registrar who Director School Law
- **Agent:** `rag` | **Latency:** `8342.9 ms`
- **Top Sources:** `administration/daiict_ac_in_sites_default_files_other_files_public_self_disclosure_2025_pdf.md`, `faculty/staff_list.md`, `faculty/daiict_ac_in_sites_default_files_other_files_faculty_handbook_pdf.md`, `faculty/staff_list.md`, `student_services/contact/location_contact_v2.md`

**Answer:**

- **Registrar**: Mr. Siddharth Swaminarayan | Email: registrar@dau.ac.in | Phone: 079-68261567, 079-68261700  
- **Director of School of Law**: Prof. (Dr.) Avinash Dadhich | Email: director_sol@dau.ac.in | Phone: 079-68261718, 079-68261700

---

## Q24 (`multipart_compound`)

**Question:** Tell me the credit structure of CS301 and also explain the Student Leave Policy for missed end-sem exams.

- **Rewritten Query:** Tell me the credit structure of CS301 | explain the Student Leave Policy for missed end-sem exams
- **Agent:** `rag` | **Latency:** `14442.3 ms`
- **Top Sources:** `student_services/daiict_ac_in_sites_default_files_other_files_student_leave_policy_wef_ay2021_22_.md`, `Academic Rules-Guidelines/Student Leave Policy insem and end sem exam AY2021-22.md`, `Academic Rules-Guidelines/Student Leave Policy insem and end sem exam AY2021-22.md`, `student_services/rules/student_leave_policy.md`, `student_services/rules/student_leave_policy.md`

**Answer:**

Credit structure of CS301 is not found in the provided evidence.

Student Leave Policy for missed end-sem exams:
- There is no concept of leave as such; students must adhere to attendance requirements.
- If a student misses academic sessions for more than three consecutive weeks, they can opt for withdrawal of a semester by submitting a written application to the Dean (Academics).
- If a student does not opt for withdrawal, they should not expect any relaxation regarding continuous evaluation marks.
- For missed in-semester or end-semester exams due to illness, accident, or death in the family, students should apply to the Dean (Academics) within three days of the missed exam date.
- The leave application must be supported by a medical certificate or adequate evidence for accidents or family deaths.
- Upon approval, the Dean (Academics) will inform the faculty and student about the necessary information.
- Re-examinations or alternative assessments can be conducted only after approval of the leave application. If a student misses re-examination, there will be no further adjustments.

---

## Q25 (`followup_coreference`)

**Question:** what is his email address and office role on the board of studies?

- **Rewritten Query:** What is Prof. Bhaskar Chaudhury's email address and office role on the board of studies? | What is Prof. Bhaskar Chaudhury's email address? | What is Prof. Bhaskar Chaudhury's office role on the board of studies? | Prof Bhaskar Chaudhury s email address office role on board studies
- **Agent:** `rag` | **Latency:** `15103.2 ms`
- **Top Sources:** `website/daiict_ac_in_dean_academic_programs.md`, `website/daiict_ac_in_dean_academic_programs.md`, `faculty/boards_of_studies_v2.md`, `faculty/regular/faculty_bhaskar_chaudhury.md`, `faculty/regular/faculty_bhaskar_chaudhury.md`

**Answer:**

Email: dean_ap@dau.ac.in, Office Role: Chairman of the Board of Studies.

---

## Q26 (`followup_coreference`)

**Question:** give the name of dean ap

- **Rewritten Query:** give the name of dean ap (Dean (Academic Programs) Dean AP)
- **Agent:** `rag` | **Latency:** `4240.0 ms`
- **Top Sources:** `faculty/boards_of_studies_v2.md`, `faculty/daiict_ac_in_sites_default_files_other_files_faculty_handbook_pdf.md`, `website/daiict_ac_in_dean_academic_programs.md`, `Academic/academic requirement/Ar_Ph D Program_EnggScience_wef 2024-25 as of July 2024.md`, `Academic Rules-Guidelines/Examinations Related/Guidelines of Exams Malpractices.md`

**Answer:**

Prof. Bhaskar Chaudhury  
- Email: dean_ap@dau.ac.in  
- Role: Dean (Academic Programs) and Chairman of the Board of Studies.

---

## Q27 (`followup_coreference`)

**Question:** what are its prerequisites and grading breakdown?

- **Rewritten Query:** What are the prerequisites and grading breakdown for CS301 High Performance Computing?
- **Agent:** `academic_advisor` | **Latency:** `10147.0 ms`
- **Top Sources:** `Academic/Course/Course_Files_Winter_2025_26/Course Booklet of Winter 2025-26.md`, `Academic/Course/Course_Files_Winter_2025_26/Winter_2025_26_Individual_Course_Files/CS301-High-Performance-Computing-winter26 - Bhaskar Chaudhury.md`, `Academic/Course/Course_Files_Winter_2025_26/Winter_2025_26_Individual_Course_Files/CS301-High-Performance-Computing-winter26 - Bhaskar Chaudhury.md`, `programs_of_study/undergraduate_programs/b_tech_honours_in_ict_with_minor_in_computational_science.md`, `programs_of_study/undergraduate_programs/b_tech_ict.md`

**Answer:**

Prerequisites: Understanding of algorithms and data structures, good background in C programming and Linux, and basic understanding of Computer Architecture.  
Grading breakdown: Mid-Sem-1 - 15%, Mid-Sem-2 - 20%, End-Sem - 30%, Lab Assignment - 30%, Lab Attendance - 5%.

---

## Q28 (`followup_coreference`)

**Question:** how much SPI do I need to keep it each semester?

- **Rewritten Query:** How much SPI do I need to keep the BS-MS Institute Fellowship each semester? | much SPI I need keep BS-MS Institute Fellowship each semester
- **Agent:** `rag` | **Latency:** `7986.9 ms`
- **Top Sources:** `scholarships DAIICT 2026/BS-MS_Institute_Fellowships.md`, `scholarships DAIICT 2026/BS-MS_Institute_Fellowships.md`, `scholarships DAIICT 2026/BS-MS_Scholarships.md`, `scholarships DAIICT 2026/BS-MS_Scholarships.md`, `scholarships DAIICT 2026/B.Tech._Institute_Fellowships.md`

**Answer:**

You need an SPI of 8.50/10.00 or above in each semester to maintain the fellowship. If your SPI falls below this, the fellowship will not be granted in the subsequent semester. However, if you achieve an SPI of 8.50/10.00 or above in a later semester, the fellowship will be reinstated from the following semester.

---

## Q29 (`followup_coreference`)

**Question:** what happens to my existing offer if I get selected in one?

- **Rewritten Query:** What happens to my existing offer if I get selected in a Dream Category company? | happens my existing offer if I selected Dream Category company
- **Agent:** `rag` | **Latency:** `3891.1 ms`
- **Top Sources:** `placements/placement_statistics_2025_26_v2.md`, `placements/dream_category_exceptions_v2.md`, `placements/dream_category_exceptions_v2.md`, `placements/daiict_ac_in_sites_default_files_other_files_placement_brochure_2025_26_pdf.md`, `placements/placement_switching_mechanics_v2.md`

**Answer:**

All previously secured offers are automatically rejected, and you exit the placement process entirely.

---

## Q30 (`followup_coreference`)

**Question:** what is his email address and specialization?

- **Rewritten Query:** What is Prof. Aditya Tatu's email address and specialization?
- **Agent:** `rag` | **Latency:** `4916.3 ms`
- **Top Sources:** `faculty/regular/faculty_aditya_tatu.md`, `faculty/regular/faculty_aditya_tatu.md`, `faculty/regular/faculty_list.md`, `Academic/Course/Course_Files_Winter_2025_26/Winter_2025_26_Individual_Course_Files/SC301 - Numerical_Linear_Algebra - Aditya Tatu.md`, `student_services/committees/ieee_student_branch_members.md`

**Answer:**

**Specialization:** Computer Vision, Image Processing, Pattern Recognition, Signal Processing

---

## Q31 (`followup_coreference`)

**Question:** who is the convener of it and what is their email?

- **Rewritten Query:** Who is the convener of the Electronics Hobby Club (EHC) and what is their email? | Who is the convener of the Electronics Hobby Club (EHC) | what is their email | Who convener Electronics Hobby Club EHC their email
- **Agent:** `rag` | **Latency:** `5630.4 ms`
- **Top Sources:** `student_services/dean_students_v2.md`, `student_services/dean_students.md`, `faculty/international_adjunct/intl_adjunct_faculty_ranjan_pal.md`, `student_services/dean_students_tab.md`, `student_services/dean_students_tab.md`

**Answer:**

The convener of the Electronics Hobby Club (EHC) is **Kaushik Prajapati**.  
The email for the EHC is **ehc@dau.ac.in**.

---

## Q32 (`followup_coreference`)

**Question:** what is his contact number and office email?

- **Rewritten Query:** What is Dr. G. Venkatesh's contact number and office email? | Dr G Venkatesh s contact number office email
- **Agent:** `rag` | **Latency:** `5633.4 ms`
- **Top Sources:** `website/daiict_ac_in_director.md`, `faculty/regular/faculty_g_venkatesh.md`, `faculty/regular/faculty_g_venkatesh.md`, `faculty/regular/faculty_list.md`, `website/daiict_ac_in_director.md`

**Answer:**

Phone: 079-68261565  
Email: venkatesh_g@dau.ac.in

---

