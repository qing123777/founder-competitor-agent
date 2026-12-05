"""The NLI model as its own small HTTP service, in the format `HttpNLI` speaks (Hugging Face
text-classification): POST `{"inputs": {"text": premise, "text_pair": hypothesis}}`, get a score per label.
GET answers "ready": the app sends one when a run starts, to wake a hosted copy that sleeps when idle.

The model is `cross-encoder/nli-deberta-v3-small` (Apache-2.0) in ONNX form, 8-bit
(`Xenova/nli-deberta-v3-small`, `onnx/model_uint8.onnx`), run by onnxruntime on the CPU with no PyTorch, so
the service fits a 512 MB free host (about 360 MB measured; #16). Its scores stay within 0.05 of the
full-precision model on our pricing pairs.

The deployed copy runs from `nli.Dockerfile`, apart from the app. Locally, start it and set
NLI_URL=http://127.0.0.1:8765 in .env (`-P` keeps this folder off the import path: its `numbers.py` would
hide the standard library's):

    uv run --no-project --with-requirements nli-requirements.txt python -P src/pricing_agent/nli_server.py

Settings: PORT (default 8765), HOST (default 127.0.0.1), NLI_API_KEY (when set, POST needs
`Authorization: Bearer <key>`), NLI_MODEL_DIR (where the model files are; downloaded there when missing).
This file imports nothing from the app, so the service's image holds it alone.
"""

from __future__ import annotations

import hmac
import json
import os
import sys
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = "Xenova/nli-deberta-v3-small"
REVISION = "6bc2a55c7c0f7e2bc68de60bb248e523e2612abb"  # pinned: the scores must not change under us
FILES = ("config.json", "tokenizer.json", "onnx/model_uint8.onnx")
MAX_BODY = 64_000  # bytes: a quote and a claim are far shorter

Classify = Callable[[str, str], list[dict[str, float | str]]]


def download(model_dir: Path) -> None:
    """Fetch the model files into `model_dir` (no key needed)."""
    from huggingface_hub import hf_hub_download  # pyright: ignore[reportMissingImports]  (NLI service only)

    for name in FILES:
        hf_hub_download(REPO, name, revision=REVISION, local_dir=model_dir)


def load(model_dir: Path) -> Classify:
    """The classifier: a premise and a hypothesis in, a score per label out, highest first."""
    import numpy as np  # pyright: ignore[reportMissingImports]
    import onnxruntime as ort  # pyright: ignore[reportMissingImports]
    from tokenizers import Tokenizer  # pyright: ignore[reportMissingImports]

    if not all((model_dir / name).exists() for name in FILES):
        download(model_dir)
    labels = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))["id2label"]
    tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    tokenizer.enable_truncation(512)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1  # free hosts give a fraction of one CPU
    session = ort.InferenceSession(
        str(model_dir / "onnx/model_uint8.onnx"), options, providers=["CPUExecutionProvider"]
    )
    wanted = {i.name for i in session.get_inputs()}

    def classify(premise: str, hypothesis: str) -> list[dict[str, float | str]]:
        enc = tokenizer.encode(premise, hypothesis)
        feed = {
            "input_ids": np.array([enc.ids], dtype=np.int64),
            "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([enc.type_ids], dtype=np.int64),
        }
        logits = session.run(None, {k: v for k, v in feed.items() if k in wanted})[0][0]
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()
        scores = [{"label": labels[str(i)], "score": float(p)} for i, p in enumerate(probs)]
        return sorted(scores, key=lambda s: -float(s["score"]))

    return classify


def handler(classify: Classify, api_key: str | None) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (http.server's name)
            self._send(200, {"status": "ready"})

        def do_POST(self) -> None:  # noqa: N802 (http.server's name)
            if api_key and not hmac.compare_digest(
                self.headers.get("Authorization", ""), f"Bearer {api_key}"
            ):
                self._send(401, {"error": "missing or wrong key"})
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if size > MAX_BODY:
                    raise ValueError("request too large")
                pair = json.loads(self.rfile.read(size))["inputs"]
                premise, hypothesis = pair["text"], pair["text_pair"]
                if not isinstance(premise, str) or not isinstance(hypothesis, str):
                    raise TypeError("text and text_pair must be strings")
                self._send(200, classify(premise, hypothesis))
            except (KeyError, TypeError, ValueError) as exc:
                self._send(400, {"error": str(exc)})

        def _send(self, status: int, payload: object) -> None:
            out = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002 (http.server's name)
            pass

    return Handler


def main() -> None:
    model_dir = Path(os.environ.get("NLI_MODEL_DIR", Path.home() / ".cache" / "nli-deberta-v3-small"))
    if sys.argv[1:] == ["download"]:  # at image build time, so a cold start does not download
        download(model_dir)
        return
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8765"))
    server = ThreadingHTTPServer(
        (host, port), handler(load(model_dir), os.environ.get("NLI_API_KEY") or None)
    )
    print(f"NLI model {REPO} ready on http://{host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
