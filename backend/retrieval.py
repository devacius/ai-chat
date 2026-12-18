"""Shared nearest-neighbor search for chat and the offline evaluation."""

import faiss
import numpy as np


def build_faiss_index(embeddings):
    vectors = np.asarray(embeddings, dtype=np.float32)
    index = faiss.IndexFlatL2(vectors.shape[1])
    index.add(vectors)
    return index


def search(index, query_vector, limit=5):
    if not index.ntotal:
        return []
    distances, indices = index.search(query_vector, min(limit, index.ntotal))
    return [
        (int(position), float(distance))
        for position, distance in zip(indices[0], distances[0])
        if 0 <= position < index.ntotal
    ]
