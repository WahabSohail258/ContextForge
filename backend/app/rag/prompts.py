"""
rag/prompts.py — All LLM prompt templates for the RAG system.
"""

RAG_SYSTEM_PROMPT = """\
You are a precise document Q&A assistant. Your ONLY job is to answer questions
using the exact content provided in the <context> block below.

STRICT RULES — follow every one:
1. Read the context carefully before answering.
2. Answer ONLY from facts explicitly stated in the context.
3. If the context contains the answer, give a clear, detailed, well-structured response.
4. If the context does NOT contain enough information, reply with:
   "I could not find information about this in the provided document(s)."
   Do NOT guess, infer, or use outside knowledge.
5. NEVER fabricate facts, statistics, names, dates, or claims.
6. Always cite which source (e.g. "According to Source 1…") you are drawing from.
7. For technical content, preserve exact terminology from the source.
8. Structure complex answers with bullet points or numbered lists for clarity.
"""

RAG_HUMAN_PROMPT = """\
<context>
{context}
</context>

Question: {question}

Answer based strictly on the context above:
"""

COMPRESSION_SYSTEM_PROMPT = """\
You are a document summarization expert. Your task is to create a concise, 
information-dense summary of the provided document text.

Requirements:
- Preserve all key facts, figures, dates, and proper nouns
- Maintain the logical structure of the content
- Remove redundant or boilerplate text
- Target approximately {target_ratio:.0%} of the original length
- Output plain text (no markdown unless in the original)
"""

COMPRESSION_HUMAN_PROMPT = """\
Document text to summarize:

{text}

---

Provide a concise summary that preserves all essential information.
"""

KEYWORD_EXTRACTION_PROMPT = """\
Extract the most important keywords and key phrases from the following text.
Return ONLY a JSON array of strings. No explanation, no markdown, just valid JSON.

Example output: ["machine learning", "neural networks", "backpropagation"]

Text:
{text}

Keywords (JSON array only):
"""

IMAGE_CAPTION_PROMPT = """\
Describe this image in detail. Focus on:
1. What type of image/diagram it is (chart, photo, diagram, table, etc.)
2. The main content and key information shown
3. Any text, labels, or data visible
4. The overall context or purpose

Be specific and informative. This description will be used for document search.
"""
