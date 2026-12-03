#!/usr/bin/env bash
set -euo pipefail

# Run on Lightning AI GPU studio to serve BAAI/bge-reranker-v2-m3 on port 8002
# and expose it via a second Cloudflare quick tunnel.

pip install -q fastapi uvicorn sentence-transformers torch

nohup python -m uvicorn scripts.reranker_server:app --host 0.0.0.0 --port 8002 > reranker_server.log 2>&1 &
echo "Waiting for reranker server on :8002..."
sleep 5
curl -s http://127.0.0.1:8002/health
echo ""

echo "Starting Cloudflare tunnel for port 8002 (copy the https://*.trycloudflare.com URL into .env as RERANKER_URL):"
cloudflared tunnel --url http://127.0.0.1:8002
