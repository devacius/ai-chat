"""Run from backend with python evaluate.py MODEL_DIRECTORY."""

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from retrieval import build_faiss_index, search


class Encoder:
    def __init__(self, directory):
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        self.model = ort.InferenceSession(
            str(directory / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def encode(self, text):
        tokens = self.tokenizer.encode(text)
        inputs = {
            "input_ids": np.array([tokens.ids], dtype=np.int64),
            "attention_mask": np.array([tokens.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([tokens.type_ids], dtype=np.int64),
        }
        # Each call encodes one unpadded passage.
        hidden = self.model.run(None, inputs)[0]
        vector = hidden.mean(axis=1)
        return vector / np.linalg.norm(vector)


def terms(text):
    return set(re.findall(r"\w+(?:-\w+)*", text.lower()))


def rank_matches(question, encoder, index, keywords, weights, hybrid):
    matches = search(index, encoder.encode(question), index.ntotal if hybrid else 5)
    # On unit vectors, squared L2 distance equals 2 - 2 * cosine.
    scores = {i: 1 - distance / 2 for i, distance in matches}
    if hybrid:
        query = terms(question)
        for i, words in enumerate(keywords):
            scores[i] += 0.15 * sum(weights[word] for word in sorted(words & query))
    ranked = sorted(scores, key=scores.get, reverse=True)
    return ranked[:5], scores[ranked[0]]


def evaluate(data, encoder, hybrid):
    pages = data["pages"]
    keywords = [terms(page["text"]) for page in pages]
    counts = Counter(word for words in keywords for word in words)
    weights = {word: math.log(len(pages) / count) for word, count in counts.items()}
    vectors = np.vstack([encoder.encode(page["text"]) for page in pages])
    index = build_faiss_index(vectors)
    rows = []
    timings = []
    for case in data["questions"]:
        start = perf_counter()
        indices, score = rank_matches(case["question"], encoder, index, keywords, weights, hybrid)
        timings.append((perf_counter() - start) * 1000)
        rows.append({
            "question": case["question"],
            "gold": case["page"],
            "retrieved": [pages[i]["page"] for i in indices],
            "abstain": score < 0.4,
        })

    positive = [row for row in rows if row["gold"] is not None]
    negative = [row for row in rows if row["gold"] is None]
    summary = {
        "hits_at_5": sum(row["gold"] in row["retrieved"] for row in positive),
        "correct_top_page": sum(row["gold"] == row["retrieved"][0] for row in positive),
        "correct_abstentions": sum(row["abstain"] for row in negative),
        "false_abstentions": sum(row["abstain"] for row in positive),
        "p95_ms": round(float(np.percentile(timings, 95)), 2),
    }
    return {"summary": summary, "rows": rows}


if __name__ == "__main__":
    dataset = Path(__file__).parent / "evaluation" / "handbook.json"
    data = json.loads(dataset.read_text(encoding="utf-8"))
    encoder = Encoder(Path(sys.argv[1]))
    results = {mode: evaluate(data, encoder, mode == "hybrid") for mode in ("dense", "hybrid")}
    print(json.dumps(results, indent=2))
