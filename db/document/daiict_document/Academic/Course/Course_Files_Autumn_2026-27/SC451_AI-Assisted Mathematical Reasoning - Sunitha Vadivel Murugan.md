---
doc_type: "course"
programme: "B.Tech MnC"
level: "UG"
admission_category: "ALL"
academic_year: "2026-27"
effective_from: "2026-27"
canonical: "true"
supersedes: ""
---

**SC451: AI-Assisted Mathematical Reasoning** _Using AI creatively without giving up mathematical rigour_ 

**Semester:** Autumn 2026-27 **Course Code:** SC451 **Course Title:** AI-Assisted Mathematical Reasoning **Category:** Mathematics and Computing Elective / Science Elective **Credits:** 3-0-2 — 4 credits **Format:** Integrated lecture-lab course **Device Requirement:** Students must bring their own laptop/suitable computing device **Course Instructor:** Sunitha Vadivel Murugan 

# **1. Course Overview** 

_Can AI help us discover, test, and verify mathematics?_ 

Modern AI tools can suggest conjectures, produce proof sketches, search for patterns, and help translate informal mathematical ideas into formal statements. But they can also make mistakes.  They may hallucinate lemmas, miss assumptions, produce circular arguments, or generate convincing-looking proofs that are mathematically invalid.  This course explores how to use AI critically, responsibly, and mathematically. 

The course is organised around the workflow: 

**Conjecture → Formalise → Verify → Critique → Refine** 

Students will learn how to move from examples and patterns to conjectures, from informal reasoning to formal statements, and from AI-generated suggestions to verified mathematical arguments.  The course uses _Lean 4_ with _mathlib4_ as a formal verification environment.  AI tools will be used as assistants for exploration, conjecture generation, proof sketching, formalisation, premise search, and proof repair but not as unquestioned authorities. 

# **2. A Very Important Note:** **_<u>This Is Not a Generic AI Course</u>_** 

Students should not take this course merely because AI is currently popular. This is **not** a course on generic AI usage, prompt shortcuts, chatbot tricks, 

Page 1 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

AI trends, mathematics for AI or automatic answer generation.  The course does not treat AI as a substitute for mathematical thinking.  In fact, a major aim of the course is to show why AI-generated mathematical output must be questioned, checked, repaired, or rejected. 

Students who take this course should be prepared to: 

- think carefully about mathematical statements; 

- work through examples and counterexamples; 

- read and write precise definitions; 

- engage with formal proof; 

- debug failed reasoning; 

- learn the basics of Lean 4; 

- document AI prompts and outputs honestly; 

- identify hallucinations and invalid proof steps; 

- accept that an AI-generated answer may be fluent but wrong. 

If you are looking for a course where AI does the work for you, this is not the right course. 

If you are interested in learning how to use AI as a serious mathematical assistant while maintaining proof, correctness, and intellectual responsibility, then this course may be a good fit. 

# **3. Why Does This Course Matter?** 

AI is changing the way people search, write, compute, and reason. However, mathematics still demands correctness.  A mathematical claim is not true because an AI model states it confidently.  A proof is not valid because it sounds convincing.  A Lean-like proof is not correct unless it actually compiles and verifies.  This course asks a timely question: _How can we use AI creatively without giving up mathematical rigour?_ The course will help students understand both the power and the limitations of AI in mathematical work. 

# **4. Course Theme** 

The central theme of the course is: _AI can assist mathematical reasoning, but it cannot replace verification._ Students will learn to use AI for generating examples, conjectures, proof ideas, counterexamples, formal 

Page 2 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

statements, and possible premises. They will also learn to test these outputs through mathematical critique and, where appropriate, Lean-based verification. 

# **5. What Will You Learn?** 

By the end of the course, students should be able to: 

- use computational exploration to discover patterns in small mathematical structures; 

- generate and refine conjectures using examples, search, heuristics, and AI tools; 

- use prompting techniques for mathematical reasoning; 

- compare and critique AI-generated mathematical outputs; 

- translate informal mathematical statements into precise formal statements; 

- write and check small proofs in Lean 4; 

- search for useful definitions, lemmas, and theorems in formal libraries; 

- identify fabricated lemmas and invalid reasoning in AI-generated mathematical output; 

- repair or reject AI-generated proof attempts; 

- understand the difference between AI-generated proof suggestions and formally verified proofs; 

- complete a small end-to-end mathematical reasoning workflow using computation, AI assistance, and formal verification. 

# **6. Topics Covered** 

The course will cover the following broad themes: 

# **Mathematical Reasoning, AI Assistance, and Formal Verification** 

Mathematical reasoning as a process of conjecturing, proving, refuting, and refining. The role of computational tools and AI in mathematical exploration. The difference between informal proof, AI-generated proof suggestions, and formally verified proof. 

# **Functional Programming and Lean Readiness** 

Imperative versus functional programming. Expressions, recursion, immutability, inductive definitions, pattern matching, and type-based thinking. Introduction to the Lean 4 environment. 

Page 3 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

# **Computational Exploration and Conjecture Generation** 

Representing finite mathematical structures. Search over state spaces. Examples from impartial games, graph theory, elementary number theory, and finite discrete structures. Use of computational evidence for conjecture formation. 

# **AI-Assisted Informal Mathematical Reasoning** 

Prompting techniques for mathematical reasoning. Generating conjectures, proof sketches, counterexamples, alternative formulations, missing hypotheses, and examples. Comparing AI-generated responses. Iterative prompting, critique, and refinement. 

# **Foundations of Formalisation in Lean 4** 

Basic logic, propositions, definitions, theorem statements, inductive types, rewriting, simplification, induction, case analysis, and reading structured Lean proofs. 

# **AI-Assisted Formalisation, Premise Selection, and Proof Repair** 

Translating informal statements into Lean-compatible formal statements. AI-assisted theorem statement drafting. Searching _mathlib4_ for definitions, lemmas, and theorems. Detecting invalid or fabricated lemma suggestions. Repairing failed proof attempts. 

# **Case Studies** 

Small case studies from combinatorial games, graph theory, elementary number theory, and finite discrete structures. 

# **Hallucination, Reliability, and Trust** 

Deterministic proof checking versus probabilistic proof generation. Hallucinated proofs, missing assumptions, false conjectures, invalid induction, circular reasoning, and non-existent lemmas. Responsible use of AI in mathematical work. 

# **7. Integrated Laboratory and In-Class Practice** 

Although the course has a laboratory component in its credit structure, the hands-on activities may not always be conducted as stand-alone laboratory sessions.  The course will follow an integrated lecture-lab format.  Students should therefore treat every scheduled course session as an active working session.  The practical component of the course may include: 

- computational exploration of small mathematical structures; 

- generation and critique of conjectures; 

Page 4 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

- prompting AI tools for proof sketches, counterexamples, and formal statements; 

- translation of informal arguments into Lean-style statements; 

- Lean 4 proof checking and proof repair; 

- premise search and lemma discovery using mathlib4; 

- detection of hallucinated lemmas, invalid proof steps, and missing assumptions; 

- reflection on what AI could assist with and what required human reasoning or formal verification. 

Since these activities may occur during regular lecture hours as well as designated practice sessions, students must bring their own laptop or suitable computing device to every class unless explicitly instructed otherwise. 

Missing a session may mean missing both the conceptual explanation and the associated hands-on activity. Such activities may not always be repeatable through notes, slides, or make-up assignments. 

# **8. Tools You Will Use** 

The course may use the following tools: 

# <u>Core Tools</u> 

- _Python_ for computational exploration; 

- _Lean 4_ for formal proof verification; 

- _mathlib4_ as a formal mathematics library; 

- _VS Code_ with the Lean extension; 

- Python libraries such as _NetworkX_ , _NumPy_ , _doctest_ , and _pytest_ , as required. 

<u>AI-Assisted Tools</u> 

Depending on availability, institutional policy, and tool stability, the course may use or demonstrate: 

- LLM-based assistants for mathematical conjecture generation and proof sketching; 

- AI tools for informal-to-formal translation; 

- Lean-related AI tools such as _Lean Copilot_ , _LeanDojo_ , or similar systems; 

- AI-supported search for relevant lemmas, definitions, or premises. 

Page 5 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

# **9. Bring Your Own Device** 

Students are required to bring their own laptop or suitable computing device to class.  The device should be capable of running or accessing: 

- Python; 

- VS Code; 

- Lean 4 with the Lean extension; 

- mathlib4; 

- browser-based AI/LLM tools; 

- other browser-based or local tools required for course activities. 

Students should ensure that their device is charged and ready for use during class. A charger should be brought whenever possible.  The instructor will provide guidance for installing or accessing the required software. However, students are responsible for maintaining a working setup for regular course participation. 

# **10. Who Should Take This Course?** 

This course is suitable for students who are interested in: 

- mathematical reasoning and proof; 

- AI for reasoning and discovery; 

- formal verification; 

- theorem proving; 

- computational exploration of mathematical structures; 

- responsible and critical use of AI; 

- understanding both the power and limitations of AI in mathematics. 

This course is especially suitable for students who enjoy asking: 

- Is this claim actually true? 

- Can I find a counterexample? 

- Can this informal argument be made precise? 

- What exactly is the missing assumption? 

- Can this proof be checked by a formal system? 

- Where did the AI go wrong? 

- How can human reasoning, computation, AI, and proof assistants work together? 

In short, this course is for students who always wear a Mathematical, Algorithmic, and Computational Thinking hat. 

Page 6 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

# **11. Who Should Think Carefully Before Taking This Course?** 

Students should think carefully before registering if they are primarily looking for: 

- an easy elective; 

- a course where AI tools generate most of the answers; 

- a course focused mainly on popular AI applications; 

- a course with minimal mathematics; 

- a course without programming or tool setup; 

- a course without formal proof; 

- a course where attendance and participation are optional; 

- a course where vague explanations are sufficient. 

This course will require sustained engagement.  Students will be expected to work with definitions, examples, counterexamples, prompts, proof sketches, Lean code, failed attempts, corrections, and reflective documentation. 

# **12. Expected Background** 

# <u>Required Background</u> 

Students are expected to have completed or be comfortable with materials from: 

- Data Structures and Algorithms; 

- Discrete Mathematics; 

- Mathematical, Algorithmic, and Computational Thinking. 

# <u>Helpful but Not Mandatory</u> 

The following background will be useful but is not mandatory: 

- Functional Programming; 

- Introduction to Machine Learning; 

- Logic / Mathematical Foundations. 

A short bridge module on functional programming and Lean readiness will be included. 

# **14. Attendance and Participation Policy** 

This course is designed as a hands-on, discussion-based, and tool-supported course.  Many activities will involve live demonstrations, guided Lean 4 exercises, AI-assisted prompting, proof repair, hallucination detection, and 

Page 7 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

in-class critique of mathematical reasoning.  These activities cannot be fully replicated through notes, slides, or recordings.  Regular attendance is therefore essential. 

Students are expected to maintain <u>at least 80% attendance across all scheduled course sessions.  Attendance will be recorded regularly.  Students</u> who fall short of the attendance requirement may face one or more of the following consequences, subject to applicable academic norms and the instructor’s discretion: 

- loss of marks in participation, lab, or in-class activity components; 

- ineligibility to submit selected make-up work; 

- requirement to complete additional compensatory assignments; 

- non-consideration for borderline grade improvement; 

- restriction from participating in the final viva/demonstration component, where permitted by institute rules. 

Absence from class may result in missing guided activities that cannot be fully repeated.  Students with genuine medical, academic, or officially approved reasons for absence should inform the instructor as early as possible and provide appropriate documentation. Such cases will be considered sympathetically, but students are responsible for catching up with missed work. 

# <u>Merely being physically present without participating in the activity may not be treated as meaningful participation.</u> 

# **15. Responsible Use of AI** 

AI tools may be used in this course for: 

- conjecture generation; 

- proof sketching; 

- counterexample search; 

- informal-to-formal translation; 

- premise search; 

- proof repair; 

- comparison of mathematical explanations. 

However, AI-generated outputs must not be treated as final answers. Students are expected to critically examine, correct, verify, or reject AIgenerated suggestions. Submitting AI-generated mathematical arguments, 

Page 8 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

Lean code, or written explanations without acknowledgement and reflection will be treated as inappropriate academic practice. 

For relevant assignments and projects, students must maintain a brief AI- <u>use / prompt log recording:</u> 

- the prompt or query used; 

- the AI-generated response; 

- what was accepted, modified, rejected, or corrected; 

- whether the claim or proof was verified in Lean 4; 

- what mathematical issue, error, or misleading suggestion was identified. 

# **16. Collaboration and Group Work** 

Some laboratory activities may be done individually or in pairs, as announced by the instructor.  The capstone project may be individual or group-based depending on class size and topic complexity.  Even in group work, each student must be able to explain: 

- the mathematical problem; 

- the conjectures considered; 

- the prompts used; 

- the AI outputs obtained; 

- the errors or incorrect AI output identified; 

- the formalisation attempted; 

- the Lean verification status; 

- the final conclusions. 

Individual viva, demonstration, or reflection may be used to assess each student’s contribution. 

# **17. Make-up Work** 

Because many sessions involve live demonstrations, guided Lean exercises, AI-assisted exploration, and in-class critique, missed activities may not always be repeatable.  Make-up work will not be automatic.  It may be permitted only for genuine medical, official, or exceptional reasons, with appropriate documentation and subject to the instructor’s discretion. Students should not assume that missing a session can always be compensated by submitting an assignment later. 

Page 9 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

# **18. Evaluation Components** 

The course evaluation will emphasise both mathematical understanding and responsible use of AI-assisted tools.  Students will be assessed not merely on producing answers, but on their ability to reason, verify, critique, and refine mathematical arguments. 

Assignments will often involve computational exploration, Lean 4 exercises, AI-assisted conjecture generation, informal-to-formal translation, premise search, proof repair, and invalid proof step detection.  The prompting and critique component will assess how well students use AI tools for mathematical reasoning, compare AI-generated outputs, identify errors, and refine prompts and arguments. 

The capstone project will require students to complete the full workflow: Conjecture → Formalise → Verify → Critique → Refine.  Students will be expected to document both successful and failed attempts, including cases where AI-generated suggestions were incomplete, misleading, or incorrect. 

|**Component**|**Weightage**<br>(tentative)|
|---|---|
|Classparticipation and  assignments|25%|
|Prompting,critique,and AI-output analysis exercises|15%|
|Mid-semester examination|20%|
|Capstoneproject|25%|
|End-semester examination / viva / demonstration|15%|



# **19. Capstone Project** 

In the capstone project, students will choose a small mathematical problem and carry out the complete workflow: 

1. explore examples computationally; 

2. generate conjectures, possibly with AI assistance; 

3. critique and refine the conjectures; 

4. formulate precise mathematical statements; 

5. attempt formal verification in Lean 4; 

6. identify failed, incomplete, or hallucinated AI suggestions; 

7. present what was verified, what failed, and what was learned. 

Page 10 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

Possible domains include: 

- combinatorial games; 

- graph theory; 

- elementary number theory; 

- finite discrete structures; 

- simple inductive mathematical systems. 

The final submission should include: 

- problem description; 

- computational exploration; 

- AI-use / prompt log; 

- informal proof attempts; 

- formalisation attempts; 

- Lean verification status; 

- hallucination or error analysis; 

- final reflection. 

# **20. What Does Success in This Course Look Like?** 

Success in this course does not mean that every proof attempt works immediately.  In fact, students should expect failed prompts, wrong conjectures, incomplete formalisation attempts, Lean errors, and AIgenerated nonsense.  These are not distractions from the course; they are part of the course.  A successful student will be able to say: 

- “This AI-generated proof looks plausible, but here is the missing assumption.” 

- “This lemma name appears to be fabricated.” 

- “This conjecture is false; here is a counterexample.” 

- “This informal argument needs induction.” 

- “This Lean proof failed because the statement was not precise enough.” 

- “The AI helped generate a useful idea, but the final reasoning had to be corrected.” 

- “This statement has now been formally verified.” 

The aim is not blind trust in AI.  The aim is disciplined and rigorous mathematical reasoning in the presence of AI. 

Page 11 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

# **21. Final Words** 

This course sits at the intersection of mathematics, computing, AI, and formal proof.  It is a course for students who are curious about the future of mathematical reasoning, but who also understand that correctness matters. 

_AI may suggest. Humans must reason. Formal systems can verify._ 

**Take this course if you are ready to question, test, formalise, verify, and refine.** 

Page 12 of 12 

Course Flyer SC451, VS, Autumn 2026-27 

