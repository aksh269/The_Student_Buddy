from __future__ import annotations

import os
from typing import List

import torch
import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel
from sentence_transformers import CrossEncoder

MODEL_NAME = os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
DEVICE = os.getenv("RERANKER_DEVICE", "cuda" if torch.cuda.is_available() else "cpu")

app = FastAPI(title="StudentBuddy Remote Reranker", version="1.0.0")
_MODEL: CrossEncoder | None = None


def get_model() -> CrossEncoder:
    global _MODEL
    if _MODEL is None:
        _MODEL = CrossEncoder(MODEL_NAME, device=DEVICE)
    return _MODEL


class RerankRequest(BaseModel):
    query: str
    passages: List[str]


class RerankResponse(BaseModel):
    scores: List[float]
    model: str
    device: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": MODEL_NAME, "device": DEVICE}


@app.post("/rerank", response_model=RerankResponse)
def rerank(payload: RerankRequest) -> RerankResponse:
    if not payload.passages:
        return RerankResponse(scores=[], model=MODEL_NAME, device=DEVICE)
    model = get_model()
    pairs = [(payload.query, p) for p in payload.passages]
    scores = [float(s) for s in model.predict(pairs)]
    return RerankResponse(scores=scores, model=MODEL_NAME, device=DEVICE)


if __name__ == "__main__":
    uvicorn.run("scripts.reranker_server:app", host="0.0.0.0", port=int(os.getenv("PORT", "8002")))
