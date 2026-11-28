from __future__ import annotations


# Template used to inject user query and retrieved context into the model.
USER_PROMPT_TEMPLATE = """Context:
{context}

Question:
{query}

Instructions: Use only facts explicitly stated in the Context above. Match names strictly to their exact roles (do not substitute assistants or adjacent names). Answer every part of the question cleanly, normalize [at]/[dot] emails to standard @/. format, and note if any requested part is missing.

Answer:
"""

CONCISE_USER_PROMPT_TEMPLATE = """Evidence (grouped and ranked with sources):
{context}

Question:
{query}

Instructions: Answer directly on the first line. Use short bullets for lists/ways/types and one short section per sub-question. Answer every part supported by the evidence, and state in one short sentence any sub-part missing from the evidence.

Answer:
"""

