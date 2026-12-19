"""Exercise the upload and chat endpoints with the labeled synthetic handbook."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import fitz
import numpy as np
from fastapi.testclient import TestClient

import main
from evaluate import Encoder


class BatchEncoder:
    def __init__(self, directory):
        self.encoder = Encoder(directory)

    def encode(self, texts):
        return np.vstack([self.encoder.encode(text) for text in texts])


def local_provider(path):
    from llama_cpp import Llama
    model = Llama(model_path=str(path), n_ctx=2048, n_threads=4, verbose=False, seed=42)

    async def select(payload, system):
        result = model.create_chat_completion(messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": payload},
        ], temperature=0, max_tokens=160)
        return result["choices"][0]["message"]["content"]

    return select


def run(client, data):
    with fitz.open() as pdf:
        for page in data["pages"]:
            pdf.new_page().insert_text((36, 60), page["text"], fontsize=10)
        upload = client.post("/upload-pdf", files={"file": ("handbook.pdf", pdf.tobytes())})
    upload.raise_for_status()
    rows = []
    for case in data["questions"]:
        response = client.post("/chat", json={
            "file_id": upload.json()["file_id"], "message": case["question"]
        })
        response.raise_for_status()
        answer = response.json()
        pages = [c["page"] for c in answer["citations"]]
        gold = case["page"]
        supported = bool(gold and pages and set(pages) == {gold}
                         and case["answer"].casefold() in answer["response"].casefold())
        rows.append({"question": case["question"], "expected": gold, "pages": pages,
                     "correct_span_and_page": supported, "abstained": answer["insufficient_evidence"],
                     "response": answer["response"]})
    return rows


def summarize(rows):
    positive = [r for r in rows if r["expected"]]
    negative = [r for r in rows if not r["expected"]]
    return {
        "correct_span_and_page": sum(r["correct_span_and_page"] for r in positive),
        "answerable": len(positive),
        "citations_on_gold_page": sum(p == r["expected"] for r in rows for p in r["pages"]),
        "citations": sum(len(r["pages"]) for r in rows),
        "correct_abstentions": sum(r["abstained"] for r in negative),
        "ambiguous_or_absent": len(negative),
        "false_abstentions": sum(r["abstained"] for r in positive),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("encoder", type=Path)
    provider = parser.add_mutually_exclusive_group(required=True)
    provider.add_argument("--gguf", type=Path)
    provider.add_argument("--together", action="store_true")
    args = parser.parse_args()
    if args.together and not main.TOGETHER_API_KEY:
        parser.error("Set TOGETHER_API_KEY to run the hosted evaluation.")
    fixture = Path(__file__).parent / "evaluation" / "handbook.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    with TemporaryDirectory() as folder:
        os.environ["AI_CHAT_DB"] = str(Path(folder) / "benchmark.sqlite3")
        provider_fn = local_provider(args.gguf) if args.gguf else main.query_llm
        with patch.object(main, "get_model", return_value=BatchEncoder(args.encoder)), \
             patch.object(main, "query_llm", provider_fn), TestClient(main.app) as client:
            rows = run(client, data)
    print(json.dumps({"model": args.gguf.name if args.gguf else main.MODEL_NAME,
                      "summary": summarize(rows), "rows": rows}, indent=2))
