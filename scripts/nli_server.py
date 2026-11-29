"""Run the NLI model on this computer's CPU, behind the HTTP format `HttpNLI` speaks (Hugging Face
text-classification): POST `{"inputs": {"text": premise, "text_pair": hypothesis}}`, get a score per label.

For local runs and testing; where it runs for the deployed demo is not chosen yet. The model downloads from
Hugging Face on first start (no key). Start it, then set NLI_URL=http://127.0.0.1:8765 in .env:

    uv run --with transformers --with torch python scripts/nli_server.py
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from transformers import pipeline

MODEL = "cross-encoder/nli-deberta-v3-small"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765

classify = pipeline("text-classification", model=MODEL, top_k=None, device=-1)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 (http.server's name)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            pair = body["inputs"]
            scores = classify({"text": pair["text"], "text_pair": pair["text_pair"]}, truncation=True)
            out, status = json.dumps(scores).encode(), 200
        except (KeyError, TypeError, ValueError) as exc:
            out, status = json.dumps({"error": str(exc)}).encode(), 400
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 (http.server's name)
        pass


if __name__ == "__main__":
    print(f"NLI model {MODEL} ready on http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
