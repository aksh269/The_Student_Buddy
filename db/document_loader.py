import hashlib
import json
import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import chromadb
import docx
import pdfplumber
import pypdf
import requests
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import RecursiveCharacterTextSplitter
from tqdm import tqdm

# ---------------- CONFIGURATION ----------------

# Embedding model optimized for dense retrieval in RAG systems
EMBED_MODEL = os.getenv("RAG_EMBED_MODEL", "BAAI/bge-m3")
# The endpoint where the local vLLM server is running
VLLM_URL = "http://localhost:8000/v1/chat/completions"
VLLM_API_KEY = os.getenv("RAG_OPENAI_API_KEY", "")
# The specific LLM loaded in the vLLM server responsible for generating metadata
MODEL_NAME = os.getenv("RAG_OPENAI_MODEL", "").strip()
SERVED_MODEL_NAME = ""
# Only process these file types to avoid crashing on binaries, images, etc.
SUPPORTED = {".pdf", ".docx", ".md", ".txt"}
EMBED_DEVICE = os.getenv("RAG_EMBED_DEVICE")
if not EMBED_DEVICE:
    try:
        import torch

        EMBED_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:  # pragma: no cover
        EMBED_DEVICE = "cpu"
EMBED_BATCH_SIZE = int(os.getenv("RAG_EMBED_BATCH_SIZE", "8"))
CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "1200"))
CHUNK_OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "180"))

# ---------------- INITIALIZATION ----------------

# Splitter: Breaks large documents into smaller chunks for the vector database.
# Using 1000 characters ensures enough context is preserved for complex academic/administrative rules.
# The 150-character overlap prevents cutting sentences or concepts in half across chunks.
splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", "; ", " ", ""],
)

# Embedder: Converts text chunks into mathematical vectors on the GPU (CUDA).
embedder = SentenceTransformer(
    EMBED_MODEL,
    device=EMBED_DEVICE
)

# ChromaDB: Initializes the persistent local vector database connection.
client = chromadb.PersistentClient(path="./db/chroma_db")
collection = client.get_or_create_collection("documents_collection")


# ---------------- UTILITY FUNCTIONS ----------------

def sha(path):
    """
    Generates a SHA-256 hash of the file contents.
    This is useful for detecting if a file has been modified since the last ingestion.
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1024 * 1024) # Read in 1MB chunks to save RAM on large files
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def extract(path: Path):
    """
    Extracts raw text from various document formats securely.
    Includes a fallback mechanism specifically for malformed PDFs.
    """
    try:
        # Handle PDFs using a two-step approach
        if path.suffix.lower() == ".pdf":
            txt = []
            # ATTEMPT 1: pdfplumber (Excellent for standard layouts and tables, but strict)
            try:
                with pdfplumber.open(path) as pdf:
                    for p in pdf.pages:
                        t = p.extract_text()
                        if t:
                            txt.append(t)
            except Exception:
                pass # Silently catch the error and trigger Attempt 2
                
            # ATTEMPT 2: Fallback to pypdf (Highly forgiving of corrupted/malformed PDFs)
            if not txt:
                with open(path, "rb") as f:
                    reader = pypdf.PdfReader(f)
                    for page in reader.pages:
                        t = page.extract_text()
                        if t:
                            txt.append(t)
                            
            return "\n".join(txt)

        # Handle Word documents (.docx)
        if path.suffix.lower() == ".docx":
            d = docx.Document(path)
            parts = [x.text for x in d.paragraphs if x.text.strip()]
            for table in d.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    if any(cells):
                        parts.append(" | ".join(cells))
            return "\n".join(parts)

        # Handle plain text / markdown files
        return path.read_text(encoding="utf8", errors="ignore")
        
    except Exception as e:
        # Use tqdm.write instead of print to avoid corrupting the progress bar in the terminal
        tqdm.write(f"⚠️ Skipping {path.name}: Failed to extract ({e})") 
        return ""


def normalize_text(text):
    """Normalize layout noise without adding descriptions or metadata."""
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text = re.sub(r"(?<=[A-Za-z])-\n(?=[a-z])", "", text)
    lines = []
    for line in text.split("\n"):
        lines.append(re.sub(r"[ \t]+", " ", line).strip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+\S|(?:\*{0,2}\s*)?\d+(?:\.\d+){0,4}[.)]?\s+[A-Z][^.!?]{2,}\s*\*{0,2})"
)


def split_document(text, doc_title: str = ""):
    """Split by structure-aware markdown headers + table preservation (or legacy splitter when RAG_STRUCTURE_CHUNKING=0)."""
    if os.getenv("RAG_STRUCTURE_CHUNKING", "1").strip().lower() not in {"0", "false", "no"}:
        from app.services.chunking import chunk_markdown_with_breadcrumbs

        pairs = chunk_markdown_with_breadcrumbs(
            text=text,
            doc_title=doc_title,
            max_chars=CHUNK_SIZE,
            overlap_chars=CHUNK_OVERLAP,
        )
        return [c for c, _ in pairs if c.strip()]

    normalized = normalize_text(text)
    if not normalized:
        return []

    sections = []
    current = []
    for line in normalized.split("\n"):
        if current and _HEADING_RE.match(line):
            sections.append("\n".join(current).strip())
            current = []
        current.append(line)
    if current:
        sections.append("\n".join(current).strip())

    chunks = []
    for section in sections:
        if len(section) <= CHUNK_SIZE:
            chunks.append(section)
            continue
        heading = section.split("\n", 1)[0]
        for part in splitter.split_text(section):
            if part != heading and not part.startswith(heading):
                part = f"{heading}\n{part}"
            chunks.append(part)
    return [chunk.strip() for chunk in chunks if chunk.strip()]


def resolve_model_name():
    """Use an explicit override or discover the model served by vLLM."""
    global SERVED_MODEL_NAME
    # Always inspect vLLM so a stale environment value cannot target a stopped model.
    headers = {}
    if VLLM_API_KEY:
        headers["Authorization"] = f"Bearer {VLLM_API_KEY}"
    response = requests.get(
        VLLM_URL.replace("/chat/completions", "/models"),
        headers=headers,
        timeout=10,
    )
    response.raise_for_status()
    models = response.json().get("data") or []
    model_ids = [str(model["id"]) for model in models if model.get("id")]
    if not model_ids:
        raise RuntimeError("vLLM returned no served models from /v1/models")
    if MODEL_NAME and MODEL_NAME in model_ids:
        SERVED_MODEL_NAME = MODEL_NAME
    else:
        if MODEL_NAME:
            tqdm.write(
                f"Configured model {MODEL_NAME!r} is not served; "
                f"using {model_ids[0]!r} from vLLM."
            )
        SERVED_MODEL_NAME = model_ids[0]
    return SERVED_MODEL_NAME


def metadata(text, filename):
    """
    Sends the first 4000 characters of a document to the local LLM to extract structured metadata.
    This metadata helps the RAG system filter by document type or keyword later.
    """
    prompt = f"""Return ONLY a valid JSON object. Do not include any Markdown formatting like ```json.
{{
"title": "",
"document_type": "",
"summary": "",
"keywords": []
}}

File Name: {filename}
Document:
{text[:4000]}
"""
    try:
        if os.getenv("RAG_SKIP_LLM_METADATA", "").strip().lower() in {"1", "true", "yes"}:
            raise RuntimeError("RAG_SKIP_LLM_METADATA enabled")

        payload = {
            "model": resolve_model_name(),
            "messages": [
                {"role": "system", "content": "You are a metadata extractor. Return JSON only, strictly matching the requested format."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0 # Temperature 0 ensures the most deterministic, factual output
        }

        # Send request to the local vLLM server
        headers = {"Authorization": f"Bearer {VLLM_API_KEY}"} if VLLM_API_KEY else {}
        r = requests.post(VLLM_URL, json=payload, headers=headers, timeout=120)
        
        if r.status_code != 200:
            tqdm.write(f"Server Error for {filename}: HTTP {r.status_code} - {r.text}")
            raise ValueError(f"HTTP {r.status_code}")

        data = r.json()["choices"][0]["message"]["content"].strip()
        
        # Robust regex extraction: Finds the JSON object even if the LLM hallucinated conversational text around it
        json_match = re.search(r'\{.*\}', data, re.DOTALL)
        if json_match:
            data = json_match.group(0)
            
        parsed = json.loads(data)
        keywords = parsed.get("keywords", [])
        if isinstance(keywords, str):
            keywords = [keywords]
        if not isinstance(keywords, list):
            keywords = []
        return {
            "title": str(parsed.get("title") or filename).strip(),
            "document_type": str(parsed.get("document_type") or "Unknown").strip(),
            "summary": str(parsed.get("summary") or "").strip(),
            "keywords": [str(keyword).strip() for keyword in keywords if str(keyword).strip()],
        }
        
    except Exception as e:
        # Fallback dictionary if the LLM fails, ensuring the pipeline does not crash
        tqdm.write(f"Metadata extraction failed for {filename}: {e}")
        return {
            "title": filename,
            "document_type": "Unknown",
            "summary": text[:300] + "...",
            "keywords": []
        }


def append_log(folder, meta, file, chunks):
    """
    Maintains a running JSONL log of all processed files and their generated metadata.
    Useful for auditing what the LLM generated without querying the database.
    """
    log = Path(folder) / "metadata_log.jsonl"
    with open(log, "a", encoding="utf8") as f:
        f.write(json.dumps({
            "time": datetime.now().isoformat(),
            "file": file.name,
            "path": str(file),
            "title": meta.get("title", file.name),
            "document_type": meta.get("document_type", "Unknown"),
            "summary": meta.get("summary", ""),
            "keywords": meta.get("keywords", []),
            "chunks": chunks
        }) + "\n")


# ---------------- MAIN PIPELINE ----------------

def ingest(folder):
    """
    Orchestrates the entire ingestion process: Find files -> Extract Text -> Get Metadata -> Chunk -> Embed -> Save.
    """
    folder = Path(folder)
    
    # Recursively find all supported files in the target directory
    files = [
        x for x in folder.rglob("*")
        if x.is_file() and x.suffix.lower() in SUPPORTED
    ]

    print(f"Found {len(files)} files")

    # Loop through files with a visual progress bar
    for file in tqdm(files):
        text = normalize_text(extract(file))

        # Skip completely empty files
        if not text.strip():
            continue

        # Get LLM-generated metadata
        meta = metadata(text, file.name)
        
        # Split normalized text while preserving headings and section boundaries.
        chunks = split_document(text)
        
        # Log the operation
        append_log(folder, meta, file, len(chunks))

        docs = []
        ids = []
        metas = []

        # Hash the file to track version changes
        file_hash = sha(file)

        # Prepare lists for ChromaDB insertion
        relative_path = file.relative_to(folder).as_posix()
        for i, c in enumerate(chunks):
            # Keep the document text completely pure (no injected metadata)
            docs.append(c)

            # Store all LLM-generated metadata purely in ChromaDB's metadata dictionary
            metas.append({
                "source_file": file.name,
                "source_path": relative_path,
                "chunk_index": i,
                "content_hash": file_hash,
                "document_title": meta.get("title", file.name),
                "document_type": meta.get("document_type", "Unknown"),
                "section": c.split("\n", 1)[0][:240],
                "summary": meta.get("summary", ""),
                # ChromaDB requires metadata values to be strings, ints, or floats (no lists).
                # This joins the LLM's keyword list into a single comma-separated string.
                "keywords": ", ".join(meta.get("keywords", [])),
            })

            # Create a unique ID based on the filename and chunk index.
            # Using filename ensures that if you modify and re-ingest the document, 
            # it overwrites the old chunks rather than duplicating them.
            ids.append(f"{relative_path}_{i}")

        if not docs:
            continue

        # Convert text chunks to dense vectors using the GPU
        # batch_size=8 processes chunks in parallel, drastically speeding up CUDA execution
        emb = embedder.encode(
            docs,
            batch_size=EMBED_BATCH_SIZE,
            normalize_embeddings=True,
            convert_to_numpy=True
        )

        # Upsert inserts new documents or updates existing ones if the ID already exists.
        # This prevents DuplicateID crashes when re-running the script on the same folder.
        collection.upsert(
            ids=ids,
            documents=docs,
            embeddings=emb.tolist(),
            metadatas=metas
        )

    print("Finished")


# Execution entry point
if __name__ == "__main__":
    # Resolve the source directory from this file, not the shell's current
    # working directory.
    source_folder = Path(__file__).resolve().parent / "document" / "daiict_document"
    ingest(source_folder)