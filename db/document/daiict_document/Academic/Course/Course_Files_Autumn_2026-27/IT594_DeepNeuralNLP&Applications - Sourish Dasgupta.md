---
doc_type: "course"
programme: "M.Sc. DS; M.Tech ICT"
level: "PG"
admission_category: "ALL"
academic_year: "2026-27"
effective_from: "2026-27"
canonical: "true"
supersedes: ""
---

IT594: Deep Neural NLP & Applications 

# **IT594: Deep Neural NLP & Applications** 

|**Instructor**|Sourish Dasgupta|
|---|---|
|**Prerequisites**|Programming in Python; basic linear algebra and probability. Prior<br>exposure to machine learning is helpful but not mandatory.|
|**Slot**|M.Tech. III / M.Sc. Data Science III / B.Tech. VII Semester|
|**Category**|Technical Elective / ML Specialization Elective|
|**Course Credits (L-T-P-Cr)**|3-0-2-4|
|**Lectures**|Yes (offline)|
|**Lab and Practical**|Yes - project studio, guided implementation, and system evaluation|
|**TA Contact Information**|TBD|



## **Course Description** 

This course is designed for students who intend to work as NLP research engineers, applied scientists, or researchers. It develops a rigorous understanding of how language is represented, modelled, learned, generated, grounded, and evaluated - from classical NLP formalisms to contextual neural representations, Transformers, pretrained language models, retrieval- and tool-augmented systems, and reliability-aware deployment. The course is organized as a cumulative representational journey: each new mechanism is introduced only after the limitations of the preceding approach become clear. 

The course combines mathematical and linguistic foundations with implementation, experimentation, and critical evaluation. Students will build an end-to-end NLP system through staged project milestones and will be expected to justify design choices, diagnose failure modes, and make evidence-bounded claims. 

## **Course Structure** 

- Lectures: Conceptual and mathematical foundations, classical-to-neural continuity, architecture, learning objectives, and model limitations. 

- Practical sessions: Guided implementation using Python and contemporary open-source NLP and deep-learning libraries. 

- ● Project spine: A semester-long group project developed through representation, modelling, adaptation, grounding, and evaluation milestones. 

- Scientific practice: Reproducible baselines, ablations, error analysis, uncertainty reporting, and responsible deployment considerations. 

- **Recommended References and Implementation Environment** 

- Daniel Jurafsky and James H. Martin, Speech and Language Processing. 

- Jacob Eisenstein, Introduction to Natural Language Processing. 

- Yoav Goldberg, Neural Network Methods for Natural Language Processing, and A Primer on Neural Network Models for NLP. 

- Lewis Tunstall, Leandro von Werra, and Thomas Wolf, Natural Language Processing with Transformers. 

- Selected research papers and technical documentation announced module-wise. 

**Implementation environment:** Python, PyTorch, Hugging Face Transformers/Datasets, spaCy, scikit-learn, and supporting evaluation and retrieval libraries. The exact software stack may evolve; conceptual competence is primary. 

## **Course Outcomes** 

- Explain the representational progression from strings, grammars, and formal semantics to sparse, dense, and contextual neural representations. 

- Derive and interpret the principal mathematical operations underlying text representations, recurrent models, attention, Transformers, and adaptation methods. 

1 

IT594: Deep Neural NLP & Applications 

- Select and justify tokenization, representation, architecture, training, retrieval, decoding, and evaluation choices for a specified NLP problem. 

- Implement and compare classical, neural, Transformer-based, and retrieval- or tool-augmented baselines. 

- Diagnose failures arising from data, representation, optimization, retrieval, generation, evaluation, and distribution shift. 

- Design evaluation protocols covering task performance, uncertainty, factuality, robustness, and relevant fairness, privacy, and deployment risks. 

- Deliver and defend an end-to-end NLP system through reproducible experiments and evidence-bounded conclusions. 

## **NAAC Compliant Course Outcome** 

After successful completion of the course, the student will have the ability to - 

- Complete an end-to-end real-life industry-level NLP project ( **P1, P2, P3, P4, P5** ) 

- Thorough understanding of the fundamentals of key paradigms of classical NLP - their pros and cons ( **P1, P2, P3, P4, P5, P12** ) 

- Thorough understanding of how the foundational concepts of classical NLP apply to modern deep learning-based NLP ( **P1, P2, P3, P4, P5** ) 

- Design and implement industry-standard NLP systems ( **P1, P2, P3, P4, P5, P9** ) 

- Thorough understanding of industry-standard NLP libraries ( **P1, P2, P3, P4, P5** ) 

|P1|P2|P3|P4|P5|P6|P7|P8|P9|P10|P11|P12|
|---|---|---|---|---|---|---|---|---|---|---|---|
|X|X|X|X|X||||X|||X|



## **Evaluation Scheme** 

|**Component**||**Weight**|
|---|---|---|
|Mid-semester Examination|25%||
|End-semester Examination|35%||
|Project Milestone 1: Representation and Baselines|5%||
|Project Milestone 2: Neural / Transformer Model|5%||
|Project Milestone 3: Adaptation, Grounding, or Controlled<br>Generation|5%||
|Project Milestone 4: Evaluation and Failure-Analysis Report|5%||
|Final Demonstration and Individual Defence|10%||



**Project policy:** Group size will be at most four students. Individual understanding will be assessed through milestone reviews (which include lab assignment performance) and the final defence. 

## **Grading Policy** 

**For Credit:** AA: >=85%; AB: >=75%; BB: >=65%; BC: >=55%; CC: >=45%; CD: >=35%; DD: >=25%; F: <25%. **For Audit:** Pass: >=25%. 

2 

IT594: Deep Neural NLP & Applications 

## **Course Plan** 

**Core lectures: 40.** Two additional contact sessions are reserved for project design/review and final demonstrations, giving 42 scheduled sessions in total. 

|**Module**|**Topics and progression**|**Lectures**|
|---|---|---|
|**Module 0: Classical NLP and the**<br>**Representational Problem**|**Central question:**How did NLP represent<br>language before vector-space learning, and<br>why did vectors become necessary?<br>●<br>Language as a machine-representable<br>object; preservation, forgetting, and task<br>dependence.<br>●<br>Exact strings, regular expressions,<br>finite-state recognizers and transducers;<br>practical limits of surface patterns.<br>●<br>Phrase-structure grammars, CFGs,<br>constituency and dependency syntax,<br>parsing, hierarchy, recursion, and<br>ambiguity.<br>●<br>Fregean compositionality;<br>Montague-style formal semantics;<br>predicates, roles, quantifiers, scope, and<br>lambda-calculus composition.<br>●<br>Pragmatics, uncertainty, probabilistic NLP,<br>and the transition from explicit symbolic<br>structures to learned vector<br>representations.|**5**|
|**Module 1: Linguistic Units in Vector Worlds**|**Central question:**What does it mean to place<br>linguistic units in a vector space?<br>●<br>Raw text, Unicode, normalization,<br>tokenization, words, morphemes,<br>characters, and subword units.<br>●<br>BPE, WordPiece, unigram tokenization,<br>vocabulary-size trade-offs, multilingual<br>and social consequences.<br>●<br>One-hot vectors, standard basis, lexical<br>“word-ness,” binary/count vectors,<br>n-grams, and document-term matrices.<br>●<br>TF-IDF, length normalization, lexical<br>weighting, and interpretable sparse<br>baselines.<br>●<br>Norms, Euclidean and Manhattan<br>distance, dot product, cosine, Jaccard,<br>edit distance, Mahalanobis distance, and<br>when each is inappropriate.<br>●<br>Linear maps, strict change of basis versus<br>learned representation maps, row and<br>column interpretations, rank, and learned<br>geometry.<br>●<br>Null space, row space, column space, left<br>null space, invariance, erased distinctions,<br>and unreachable directions.<br>●<br>Distributional context matrices,<br>PMI/PPMI, SVD, CBOW, skip-gram,<br>negative sampling, GloVe, static|**8**|



3 

|**Module**|**Topics and progression**|IT594: Deep Neural NLP & Applications<br>**Lectures**|
|---|---|---|
||embeddings, polysemy, anisotropy, and<br>the need for contextual representations.||
|**Module 2: Neural Computation over Language**<br>**Sequences**|**Central question:**How can a neural model<br>compute a representation from a<br>variable-length sequence?<br>●<br>Affine maps, nonlinear activations, hidden<br>layers, softmax, cross-entropy, and<br>backpropagation as learned feature<br>construction.<br>●<br>Fixed context windows, feed-forward<br>neural language models, one-dimensional<br>convolution, pooling, and local pattern<br>detectors.<br>●<br>Recurrent neural networks, state as<br>accumulated memory, unfolding through<br>time, bidirectionality, and<br>backpropagation through time.<br>●<br>Vanishing/exploding gradients, distant<br>dependencies, state bottlenecks, LSTM<br>and GRU gating as controlled information<br>flow.<br>●<br>Encoder-decoder sequence models,<br>teacher forcing, sequence likelihood,<br>exposure bias, and the fixed-vector<br>bottleneck.|**5**|
|**Module 3: Attention and Transformers**|**Central question:**Why attention, and how<br>does a Transformer compute contextual<br>representations?<br>●<br>Alignment in sequence-to-sequence<br>models and attention as direct access to<br>relevant source states.<br>●<br>Queries, keys, and values; additive and<br>dot-product attention; comparison,<br>normalization, and weighted mixing.<br>●<br>Scaled dot-product attention, masking,<br>and the limits of interpreting attention<br>weights as causal explanations.<br>●<br>Self-attention, contextualization,<br>multi-head attention, and multiple<br>learned relational views.<br>●<br>Position information: absolute, sinusoidal,<br>relative, and rotary encodings at an<br>introductory level.<br>●<br>Transformer blocks: residual connections,<br>layer normalization, feed-forward<br>sublayers, and repeated representation<br>refinement.<br>●<br>Encoder-only, decoder-only, and<br>encoder-decoder architectures;<br>computational complexity, long-context<br>limitations, and efficient-attention ideas.|**7**|



4 

|**Module**|**Topics and progression**|IT594: Deep Neural NLP & Applications<br>**Lectures**|
|---|---|---|
|**Module 4: Language Modelling, Pretraining,**<br>**and Adaptation**|**Central question:**How does a Transformer<br>acquire general language capabilities and<br>become useful for a task?<br>●<br>Autoregressive factorization; causal,<br>masked, denoising, and span-corruption<br>objectives; objective-architecture<br>interaction.<br>●<br>What pretraining can learn: linguistic<br>regularities, corpus-reflected knowledge,<br>memorization, bias, duplication, and<br>contamination.<br>●<br>Prompting, demonstrations, in-context<br>learning, prompt sensitivity, supervised<br>fine-tuning, and decoding choices.<br>●<br>Parameter-efficient adaptation: adapters,<br>prompt/prefix tuning, LoRA, low-rank<br>updates, and their interpretive limits.<br>●<br>Preference alignment: reward models,<br>RLHF, direct preference optimization,<br>specification limits, reward hacking, and<br>overoptimization.|**5**|
|**Module 5: Retrieval, Grounding, Tools, and**<br>**Controlled Generation**|**Central question:**When should a model<br>consult external evidence, computation, or<br>formal constraints?<br>●<br>Sparse and dense retrieval, bi-encoders,<br>cross-encoders, reranking, hybrid<br>retrieval, and retrieval evaluation.<br>●<br>Retrieval-augmented generation:<br>chunking, indexing, retrieval, context<br>construction, evidence use, citation, and<br>failure decomposition.<br>●<br>Tool and function calling: schema-based<br>actions, calculators, search, databases,<br>code execution, result integration, and<br>verification.<br>●<br>Regex-, schema-, and<br>grammar-constrained generation;<br>syntactic validity versus semantic<br>correctness; basic agent loops, memory,<br>permissions, and error compounding.|**4**|
|**Module 6: Core NLP Tasks as Modelling**<br>**Problems**|**Central question:**How do task definitions<br>determine representation, output structure,<br>loss, and evaluation?<br>●<br>Classification and multilabel prediction;<br>sequence labelling, NER, span extraction,<br>relation and event extraction.<br>●<br>Dependency parsing, semantic parsing,<br>natural-language inference, question<br>answering, and retrieval-versus-reading<br>formulations.<br>●<br>Conditional generation: translation,<br>summarization, simplification, dialogue,<br>and task-conditioned norms of|**3**|



5 

|**Module**|**Topics and progression**|IT594: Deep Neural NLP & Applications<br>**Lectures**|
|---|---|---|
||preservation, deletion, abstraction, and<br>generation.||
|**Module 7: Evaluation, Reliability, and**<br>**Responsible NLP**|**Central question:**What evidence is sufficient<br>to claim that an NLP system works and can be<br>trusted?<br>●<br>Evaluation design:<br>train/development/test separation,<br>leakage, distribution shift, uncertainty,<br>confidence intervals, ablations, and error<br>analysis.<br>●<br>Metrics as operational definitions; human<br>evaluation; LLM-as-judge; calibration,<br>abstention, risk-coverage, hallucination,<br>factuality, and robustness.<br>●<br>Bias, fairness, privacy, memorization, data<br>governance, model/data documentation,<br>monitoring, human oversight, appeal,<br>incident response, and when not to<br>automate.|**3**|



## **Semester-long Project Spine** 

||**Stage**|**Required project evidence**|
|---|---|---|
|After Module 0||Define the task, users, linguistic units, task norm, desired distinctions,<br>and failure taxonomy.|
|After Module 1||Build sparse and dense representation baselines; justify tokenization and<br>similarity choices.|
|After Module 2||Build a neural sequence baseline and diagnose information-flow<br>limitations.|
|After Module 3||Implement or adapt a Transformer model; compare architecture and<br>efficiency trade-offs.|
|After Module 4||Prompt, fine-tune, or parameter-efficiently adapt a pretrained model;<br>analyse decoding and behaviour.|
|After Module 5||Add retrieval, tools, or output constraints only where the task justifies<br>them.|
|After Module 6||Specify task-conditioned success criteria and compare suitable<br>baselines.|
|After Module 7||Conduct reliability, uncertainty, robustness, fairness/privacy, and<br>deployment analysis.|



## **Pedagogical Principle** 

**Each module follows the same progression:** What is the object or mechanism? Why is it needed? Why does the preceding intuitive solution fail? What remains unresolved? 

The course therefore treats modern NLP not as a catalogue of models, but as a connected sequence of representational and computational choices whose benefits and limitations must be interpreted, implemented, and evaluated. 

6 

