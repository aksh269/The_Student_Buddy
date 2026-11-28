"""
Production-ready ingestion pipeline template.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import chromadb
import docx
import pdfplumber
import pypdf  # <--- robust PDF fallback
import requests
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import RecursiveCharacterTextSplitter
from tqdm import tqdm

# ---------------- CONFIG ----------------

EMBED_MODEL = "BAAI/bge-m3"
VLLM_URL = "http://localhost:8000/v1/chat/completions"

MODEL_NAME = "llama-rag"

SUPPORTED = {".pdf", ".docx", ".md", ".txt"}

splitter = RecursiveCharacterTextSplitter(
    chunk_size=400,
    chunk_overlap=80,
)

embedder = SentenceTransformer(
    EMBED_MODEL,
    device="cuda"
)

client = chromadb.PersistentClient(path="./db/chroma_db")
collection = client.get_or_create_collection(
    "documents_collection",
    metadata={"hnsw:space": "cosine"}  # explicit cosine space
)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def extract(path: Path):
    try:
        if path.suffix.lower() == ".pdf":
            txt = []

            # ATTEMPT 1: pdfplumber (good for standard layouts, but strict)
            try:
                with pdfplumber.open(path) as pdf:
                    for p in pdf.pages:
                        t = p.extract_text()
                        if t:
                            txt.append(t)
            except Exception:
                pass  # fall through to Attempt 2

            # ATTEMPT 2: pypdf (forgiving of corrupted/malformed PDFs)
            if not txt:
                with open(path, "rb") as f:
                    reader = pypdf.PdfReader(f)
                    for page in reader.pages:
                        t = page.extract_text()
                        if t:
                            txt.append(t)

            return "\n".join(txt)

        if path.suffix.lower() == ".docx":
            d = docx.Document(path)
            return "\n".join(x.text for x in d.paragraphs if x.text.strip())

        return path.read_text(encoding="utf8", errors="ignore")

    except Exception as e:
        print(f"\n⚠️ Skipping {path.name}: Failed to extract ({e})")
        return ""


def metadata(text, filename):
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

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": "You are a metadata extractor. Return JSON only, strictly matching the requested format."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0
    }

    try:
        r = requests.post(VLLM_URL, json=payload, timeout=120)

        if r.status_code != 200:
            print(f"\nServer Error for {filename}: HTTP {r.status_code} - {r.text}")
            raise ValueError(f"HTTP {r.status_code}")

        data = r.json()["choices"][0]["message"]["content"].strip()

        if data.startswith("```json"):
            data = data[7:]
        elif data.startswith("```"):
            data = data[3:]
        if data.endswith("```"):
            data = data[:-3]

        return json.loads(data.strip())

    except Exception as e:
        print(f"\n Metadata extraction failed for {filename}: {e}")
        return {
            "title": filename,
            "document_type": "Unknown",
            "summary": text[:300] + "...",
            "keywords": []
        }


def append_log(folder, meta, file, chunks):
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


def ingest(folder):
    folder = Path(folder)
    files = [
        x for x in folder.rglob("*")
        if x.is_file() and x.suffix.lower() in SUPPORTED
    ]

    print(f"Found {len(files)} files")

    for file in tqdm(files):
        text = extract(file)

        if not text.strip():
            continue

        meta = metadata(text, file.name)
        chunks = splitter.split_text(text)

        append_log(folder, meta, file, len(chunks))

        # compute hash ONCE per file, not per chunk
        file_hash = sha(file)

        docs = []
        ids = []
        metas = []

        for i, c in enumerate(chunks):
            # embed the RAW chunk only — no title/summary/keywords stuffing.
            # Enriched text was diluting the embedding with repeated
            # boilerplate and mismatching it against natural-language
            # queries at retrieval time.
            docs.append(c)

            metas.append({
                "file": file.name,
                "path": str(file),
                "chunk": i,
                "hash": file_hash,
                "title": meta.get("title", file.name),
                "document_type": meta.get("document_type", "Unknown"),
                "summary": meta.get("summary", ""),
                "keywords": ", ".join(meta.get("keywords", [])),
            })

            ids.append(f'{file_hash}_{i}')

        if not docs:
            continue

        emb = embedder.encode(
            docs,
            batch_size=8,  # restore reasonable batch size; drop to 1 only if you hit OOM
            normalize_embeddings=True,
            convert_to_numpy=True
        )

        # upsert instead of add: reruns on the same folder now
        # actually refresh embeddings/metadata instead of silently no-op'ing
        # on IDs that already exist.
        collection.upsert(
            ids=ids,
            documents=docs,
            embeddings=emb.tolist(),
            metadatas=metas
        )

    print("Finished")


if __name__ == "__main__":
    ingest("document/daiict_document")