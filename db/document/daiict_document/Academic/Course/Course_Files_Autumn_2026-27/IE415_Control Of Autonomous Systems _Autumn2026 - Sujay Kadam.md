---
doc_type: "course"
programme: "B.Tech ICT"
level: "UG"
admission_category: "ALL"
academic_year: "2026-27"
effective_from: "2026-27"
canonical: "true"
supersedes: ""
---

|Course Title|**Control of Autonomous Systems**|
|---|---|
|Course Code|**IE415**<br>Credit Structure<br>3-0-2-4 (L-T-P-C)|
|Course Format|3 Lectures and 1 Lab per week|
|Category|Elective/Core<br>Semester<br>Autumn Semester (AY 2026-27)|
|Program|B.Tech (ICT) — Elective, B.Tech (ICT with Minor in RAS) — Core|
|Prerequisites|Basic Linear Algebra, Signals & Systems, Programming|
|Course|**Course Objective**|
|Objectives/<br>Brief Course<br>Description|• To understand the different ways of system representations such as transfer function<br>representation and state space representations and to assess the system dynamic response.<br>• To assess the system performance using time domain analysis and methods for improving<br>it.<br>• To assess the system performance using frequency domain analysis and techniques for<br>improving the performance.<br>• To design various controllers and compensators to improve system performance.<br>• To find models of dynamical systems, such as robots and quadrotors, and analyze their<br>stability.<br>• To study Path Planning algorithms that describe the motion of a robot between two points<br>and produces commands so that the robot has safe and optimal motion.<br>• To design state estimation techniques such as Kalman and Bayes filters<br>**Course Overview**|
||Autonomous systems are machines that can perform tasks and operate in an environment<br>independently without human intervention and control. The autonomous systems, such as<br>unmanned aerial vehicles (UAV), autonomous cars, wheel, and legged robots, etc., can<br>potentially replace humans from dull, dangerous, and dirty tasks. Therefore, the development<br>and control of autonomous systems is a rapidly-growing field and highly applied in the<br>industries.<br>The course intends to develop an understanding of dynamics of robot manipulators, mobile<br>robots, and drones (quadrotors, AGVs, AUVs), controls for robotic systems for motion-<br>planning, collision avoidance, trajectory optimization, grasping and manipulating objects.<br>The course will include simulations related to dynamics, trajectory generation, motion<br>planning, and control of autonomous systems, such as robots, manipulators and drones. This<br>course will introduce the fundamental and  algorithmic principles behind the dynamics and<br>control of autonomous systems.<br>The course will also allow students to get hands-on experience through project-based<br>assignments with the wheeled robot andquadrotor.|
|Evaluation/<br>Grading Policy|• Multiple (Surprise) Quizzes — 10%<br>• Multiple Assignments including group or mini-project assignments — 5%<br>• Lab (Assignments, Tasks) — 10%<br>• Two In-Semester exams — 30% (15% each)<br>• One End-Semester Examination — 30%<br>• Project(Groupor Individual)— 15%|



|Course|• **Illah R. Nourbaksh and Roland Siegwart,**Introduction to Autonomous Mobile Robots.|
|---|---|
|Materials/<br>References|• Steven M. LaValle, Planning Algorithms, Cambridge University Press,<br>2006.<br>• **Timothy D. Barfoot,**State Estimation for Robotics, Cambridge University<br>Press,2017<br>• **Hassan Khalil,**Nonlinear Systems, Third Edition, Pearson<br>• **Peter Corke,**Robotics, Vision and Control, Fundamental Algorithms, 2nd<br>Ed., Springer, 2017.<br>• **B. Siciliano, L. Sciavicco, L. Villani, and G. Oriolo, Robotics**- Modelling, Planning and<br>Control, 1st Ed., Springer, 2009.<br>• **Katsuhiko Ogata,**Modern Control Engineering, Prentice Hall of India Pvt.<br>Ltd., 3rd edition, 1998._[Reference Book]_<br>• **I. J. Nagrath and M. Gopal,**Control Systems Engineering, New Age International (P)<br>Limited, Publishers, 5th edition, 2009. [_Reference Book]_<br>**• Relevant documents and researchpapers shared from time to time**|
|Detailed<br>Course Content|APPENDIX - I|



# **Course Outcome** : 

- CO1. Improve the system performance by selecting a suitable controller and/or a compensator for a specific application 

- CO2. Find model of the dynamical systems, such as a robots and quadrotors, and analyse their stability. 

- CO3. Study and implement Path Planning algorithms that describe the motion of a robot between two points and generate trajectories such that the robots have safe and optimal motion. 

- CO4. Design state estimation techniques such as Kalman and Bayes filters. 

- CO5. Understand and apply localization, mapping, and SLAM techniques for autonomous systems operating in known or unknown environments. 

# **Program Outcomes (refer Appendix – II)** 

|**P1**|**P2**|**P3**|**P4**|**P5**|**P6**|**P7**|**P8**|**P9**|**P10**|**P11**|**P12**|
|---|---|---|---|---|---|---|---|---|---|---|---|
|**X**|**X**|**X**|**X**|**X**|**X**||**X**|**X**|**X**||**X**|



**APPENDIX- I: Detailed Course Content (Session-wise/ Module-wise) — Representative/Tentative** 

|**Module**|**Week**|**Title & Description**|**No.  of**<br>**Lectures**|
|---|---|---|---|
|Introduction|1|**_Introduction to autonomous systems, control, and robotics_**<br>**Course overview and motivation:**<br>The first module will introduce the autonomous systems and their<br>functions, operations, and application areas. It will also introduce<br>control systems, a stream of engineering that studies how to control and<br>analyse any engineering system.<br>• Course introduction, Autonomous systems and Autonomous robots<br>— Details, Scope, Ethics, Applications|2|
|System<br>Dynamics|2-5|**_Transfer Function and state-space models, stability, MIMO,_**<br>**_modeling of robots/quadrotors/AUVs_**<br>The behaviour of any engineering system can be understood using its<br>dynamics. The process of obtaining the dynamics of a system is called<br>modelling. In this module, we will learn how to represent the<br>dynamical systems, such as robots and quadrotors with mathematical<br>models, and analyse their stability.<br>Specific topics include -<br>• Transfer Functions (continuous and discrete-time<br>• systems)<br>• State Space representation (continuous and discrete-<br>• time systems)<br>• Nonlinear systems and their representation,<br>• Equilibrium points and other relevant system<br>• properties<br>• Multi-input, multi-output systems<br>• Models of dynamical systems – quadrotors, AUVs|12|
|Feedback<br>Control|6-9|**_PID, time/frequency analysis, state-feedback, LQR, tracking,_**<br>**_compensators, inversion_**<br>Feedback control continuously monitors the performance of the<br>controlled system and taking corrective actions if there is a deviation<br>between desired and performed tasks. In this module, firstly, we will<br>learn about how feedback control affects the dynamics, i.e. behavior, of<br>a system. Then, some well-known control techniques like Proportional-<br>Derivative-Integral (PID) control and Linear quadratic (LQ) control<br>will be studied.<br>Specific topics include -<br>• Time Domain Specifications<br>• Frequency Domain Specifications<br>• PID Control<br>• State-feedback based control, LQR<br>• Set-point tracking<br>• Inversion-based Control|12|



|Motion<br>Planning|10-11|**_Motion and path planning_**<br>Motion planning, also known as Path Planning, is an<br>algorithm that describes the motion of a robot between two<br>points and produces commands such that the robots have<br>safe and optimal motion. In this module, techniques, and<br>algorithms, such as Discrete planning, Optimal planning,<br>and planning with dynamic constraints.<br>Specific topics include:<br>• Djikstra’s Algorithm, A* algorithm and related<br>• related algorithms<br>• Application to autonomous systems like mobile<br>• robots, quadrotors|5|
|---|---|---|---|
|State<br>Estimation|12-13|**_Kalman and Bayes filters, state uncertainty and estimation_**<br>**_for control and planning_**<br>A robot’s control and motion planning are possible when its current<br>state, i.e. position, speed and orientation, are known. Often these states<br>of a robot are not available and require estimation. This module will<br>teach state estimation techniques such as Kalman and Bayes filters.|6|
|Localization<br>& Mapping|14-15|**_SLAM, mapping unknown environments, localization in robots and_**<br>**_quadrotors_**<br>An autonomous system often has to work in an unknown environment.<br>SLAM is the computational technique of constructing or updating a<br>map of an unknown environment while simultaneously keeping track<br>of its location within it. This module will teach about Localization,<br>Mapping, Simultaneous localization and mapping (SLAM) and their<br>practical application in mobile robots and quadrotors.|5|



# **Appendix – II : Program Outcomes (PO)** 

Engineering Graduates will be able to: 

1. **Engineering knowledge:** Apply the knowledge of mathematics, science, engineering fundamentals, and an engineering specialization to  the  solution  of  complex  engineering problems. 

2. **Problem analysis:** Identify, formulate, review research literature, and analyze complex engineering problems reaching substantiated conclusions using first principles of mathematics, natural sciences, and engineering sciences. 

3. **Design/development of solutions:** Design solutions for complex engineering problems and design system components or processes that meet the specified needs with appropriate consideration for the public health and safety, and the cultural, societal, and environmental considerations. 

4. **Conduct investigations of complex problems:** Use research-based knowledge and research methods including design of experiments, analysis and interpretation of data, and synthesis of the information to provide valid conclusions. 

5. **Modern tool usage:** Create, select, and apply appropriate techniques, resources, and modern engineering and IT tools including prediction and modeling to complex engineering activities with an understanding of the limitations. 

6. **The engineer and society:** Apply reasoning informed by the contextual knowledge to assess societal, health, safety, legal and cultural issues and the consequent responsibilities relevant to the professional engineering practice. 

7. **Environment and sustainability:** Understand the impact of the professional engineering solutions in societal and environmental contexts, and demonstrate the knowledge of, and need for sustainable development. 

8. **Ethics:** Apply ethical principles and commit to professional ethics and responsibilities and norms of the engineering practice. 

9. **Individual and team work:** Function effectively as an individual, and as a member or leader in diverse teams, and in multidisciplinary settings. 

10. **Communication:** Communicate effectively on complex engineering activities with the engineering community and with society at large, such as, being able to comprehend and write effective reports and design documentation, make effective presentations, and give and receive clear instructions. 

11. **Project management and finance:** Demonstrate knowledge and understanding of the engineering and management principles and apply these to one’s own work, as a member and leader in a team, to manage projects and in multidisciplinary environments. 

12. **Life-long learning:** Recognize the need for, and have the preparation and ability to engage in independent and life-long learning in the broadest context of technological change. 

