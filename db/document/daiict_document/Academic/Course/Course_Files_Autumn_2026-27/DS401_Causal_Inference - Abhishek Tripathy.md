---
doc_type: "course"
programme: "B.Tech ICT; B.Tech MnC; M.Sc. DS"
level: "UG; PG"
admission_category: "ALL"
academic_year: "2026-27"
effective_from: "2026-27"
canonical: "true"
supersedes: ""
---



|1. Course Title|**Causal Inference**<br>**Instructor: Abhishek Tripathy (FB1-1205, abhishek_tripathy@dau.ac.in)**|
|---|---|
|2. Credit Structure|Lecture hours per week: 3<br>Tutorial hours per week: 0<br>Practical hours per week: 1<br>Total Credits: 4|
|3. Course Code|DS401|
|4. Program/Semester|Autumn|
|5. Category|Technical elective for BTech ICT, Mathematics and Computing (3<sup>rd</sup>Sem),<br>MSc Data Science students (3<sup>rd</sup>Sem)|
|6. Prerequisite courses<br>(if any)|Exposure to the basics of Probability and Statistics is highly recommended|
|7. Foundation for||
|8. Abstract Content|We live in a world that is full of data, ranging from economic statistics of<br>firms to items in the national budget; and from biomedical experiments to<br>even the text from newspaper articles. Pick out any two variables from any<br>dataset and there is a correlation between them – however strong or weak.<br>However, we need advanced tools to infer if one variable_causes_the other. In<br>this course, we aim to learn precisely such tools which help us answer a basic<br>question: Does X_cause_Y? The implications of finding an answer are wide-<br>ranging. Policymakers and think-tanks are increasingly turning to<br>professionals and researchers who are trained in methods of statistical analysis<br>and causal inference for evaluating existing policies and/or designing new<br>policies.<br>This course will expose the student to the basics of the vast and still-evolving<br>field of causal inference. We will begin with a discussion on regressions and|



|||methods of inference of coefficients along with hands-on exercises. Then we<br>will learn about the foundational theories of causal inference: the theory of<br>potential outcomes and Directed Acyclic Graphs (DAGs), both of which sit at<br>the heart of theoretical work that has seen people win Nobel prizes in<br>economics. We will then move on to an introduction to various tools for<br>inferring causality from experimental and non-experimental data: Randomized<br>Controlled<br>Trials,<br>Instrumental<br>variables,<br>Matching,<br>Differences-in-<br>differences, Regression Discontinuity designs, and Synthetic control methods.<br>The final module of the course will focus exclusively on the rapidly evolving<br>sub-field of Causal machine learning.<br>_[Note: We will not be proving theorems in this course. The idea is to gather an_<br>_intuitive understanding of what each technique does and the various types of_<br>_applications of the technique with basic statistics/algebra. If someone is interested in_<br>_exploring advanced techniques or concepts, the instructor will provide adequate_<br>_support.]_|
|---|---|---|
|9. Suggested<br>book(s)|Text|Main text:<br>1. Huntington-Klein, Nick.**The Effect: An Introduction to Research**<br>**Design and Causality**. Chapman and Hall/CRC, 2021._(The e-version_<br>_of this book is available for free at: https://theeffectbook.net/)_<br>Reference texts:<br>R1. Cunningham, Scott.**Causal Inference: The Mixtape**. Yale<br>University Press, 2021._(The e-version of this book is available for free at:_<br>_https://mixtape.scunning.com/)_<br>R2. Pearl, J. and McKenzie, D.,**The Book of Why: The New Science of**<br>**Cause and Effect**, Penguin, 2018<br>R3. Imbens, Guido and Rubin, Donald B.,**Causal Inference for**<br>**Statistics, Social and Biomedical Sciences**, Cambridge University Press<br>R4. Hernan M. A., Robins James M.,**Causal Inference. What if?**,<br>Chapman and Hall/CRC, 2025_(The e-book is available for free at_<br>_https://www.hsph.harvard.edu/miguel-hernan/ causal-inference-book/)_<br>_[Notes: R1 is most comparable to the main textbook although the treatment of the_<br>_subject in R1 is oriented towards developing an advanced understanding of concepts._<br>_The student can clarify their understanding of concepts from the main text with R1_<br>_fairly seamlessly. R2 is recommendedfor casual reading for anybody interested in the_|



||_topic and is highly recommended for developing an intuitive understanding of the_<br>_topic – devoid of mathematical notations. R3 and R4 provide a rigorous technical_<br>_exposure to the subject and may be referred to only for clarifying concepts at an_<br>_advanced level.]_|
|---|---|
|10. Brief Description of<br>the Lab/ Tutorial<br>Component (if<br>applicable)|Lab sessions will involve students working on case studies and/or datasets<br>such that they gain practical exposure to the applications of causal inference<br>techniques using R. Students proficient in Python are free to use the same<br>although the instructor will be able to provide assistance with R.|
||Students are encouraged to construct their own datasets through web scraping,<br>in line with personal interests. Various publicly available datasets can also be<br>used with appropriate citations. It is useful to have a working dataset in order<br>to apply newly-learned techniques.|



# **Program Outcomes** (Mark it X if applicable) 

On successful completion of the course, the student will have developed the ability to think about realworld problems using the framework of causality. Students coming out of this course will be able to break down complex problems based on sound economic logic and will also be able to arrange data for analyzing the problem and finding a solution. Students will be able to offer potential solutions based on the usage of one or more of the causal inference techniques learned from this course. In doing so, they would be in a strong position to provide end-to-end advice on finding solutions to some of the pressing problems facing organizations, governments and the society in general. 

|**P1**|**P2**|**P3**|**P4**|**P5**|**P6**|**P7**|**P8**|**P9**|**P10**|**P11**|**P12**|
|---|---|---|---|---|---|---|---|---|---|---|---|
||X||X|X|X|||||||



|||**Detailed Course Contents**||
|---|---|---|---|
|**Topic Name**|**Conte**|**nt**|**No. of lectures**|
|||**Module 1: Foundations [13 lectures]**||
|Regression overview|**Introd**<br>**techni**<br><br><br><br><br>|**uction to Linear and non-linear regression**<br>**ques including**<br>Data types (panel, cross-sections)<br>OLS, Logistic, Probabilistic regressions along with<br>the inference of coefficients<br>Hypothesis testing (t-tests, F-tests)<br>Interpretation of interacted terms<br>Tests of equality of coefficients and linear<br>combinations of coefficients|6|
|Potential outcomes<br>model|**Theor**<br><br><br>|**y of potential outcomes**<br>Identification<br>Various types of identification<br>Treatment effects such as Average Treatment Effect,<br>Conditional Average Treatment Effect, Local<br>Average Treatment Effect, Average Treatment Effect<br>on the Treated etc.|4|
|Causal diagrams|**Direct**<br><br><br>|**ed Acyclic Graphs**<br>Confounders<br>Back-door criterion<br>Front-door criterion|3|
|**Mod**|**ule 2: C**|**ausal inference with experimental data [5 lectures]**||
|Causal inference with<br>Experimental data|**Rando**<br><br><br><br><br>|**mized Controlled Trials (RCTs)**<br>Experimental design<br>Randomization<br>Balance tests<br>Regressions and inference<br>External validity|3|
|Causal inference with<br>Experimental data|**Specia**<br><br>|**l types of RCTs**<br>Stratified RCTs<br>Pairwise randomized experiments|2|



|**Modul**|**e 3: Cau**|**sal inference with non-experimental data [15 lecture**|**s]**|
|---|---|---|---|
|Causal inference with<br>non-experimental data|**Instru**<br><br><br><br>|**mental variable designs**<br>Research design<br>Assumptions<br>Two-stage least squares<br>Diagnostics|4|
|Causal inference with<br>non-experimental data|**Match**<br><br>|**ing designs**<br>Propensity score matching<br>Coarsened exact matching|2|
|Causal inference with<br>non-experimental data|**Differ**<br><br><br><br>|**ences-in-Differences designs**<br>Research design<br>Assumptions and diagnostics<br>Inference of coefficients<br>Introduction to staggered Differences-in-differences|5|
|Causal inference with<br>non-experimental data|**Regre**<br><br><br>|**ssion Discontinuity designs (RDD)**<br>Research design<br>Assumptions<br>Sharp RDD and Fuzzy RDD|4|
|**Mo**|**dule 4: C**|**ausal inference and Machine learning [5 lectures]**||
|Causal inference with<br>non-experimental data|**Causa**<br><br><br><br>|**l Machine learning**<br>Doubly de-biased ML<br>Random and Causal forests<br>Doubly robust estimation<br>LASSO and IV-LASSO|5|
|Comments|Some<br>an aid|classes will involve the usage of cases or open policy iss<br>to think about the application of specific techniques.|ues/problems as|



# **Tentative Evaluation Policy** 

1. Quizzes (5 instances) – 10% 2. Group project – 40% 

3. In-semester examination – 20% 

4. End-semester examination – 30% 

**_Group Project_** _: The class will be divided into an appropriate number of groups, who will work on the group project together, but with individual accountability. Students are especially encouraged to be creative in their choice of the project topic, spanning economics, public policy, or any other field of interest as long as they can justify the importance of the idea from an academic perspective (by referring to literature). The idea is to demonstrate the ability to apply at least two of the causal inference techniques that are covered in the course to the problem at hand. Marks will be awarded for demonstrating a) clarity on the topic (5%), ability to break down the problem using solid logic that is based on findings from the academic literature (5%), justified application of causal inference techniques (15%) and quality of answers to questions during the group presentation (15%). Students need not submit a project report separately. However, they must prepare a detailed project presentation. The instructor will arrange for a preliminary presentation where student groups will introduce their chosen topic based on which some clarifications may be suggested. After the preliminary presentation is approved, the group is free to start working on the topic, with the possibility of getting maximum one in-person consultation with the instructor at a mutually agreeable time._ 

**_Note on the usage of AI:_** _Students are discouraged from using available LLMs for the purpose of the course project or anywhere in the classroom. Detection of AI-generated content in any evaluative component will result in strict penalties including but not limited to a failing grade for the course._ 

