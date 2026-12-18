# Can PDF chat find the right policy?

The [synthetic handbook](handbook.json) has 24 pages, one passage per page. Each of 12 identifier lookups and 12 paraphrases has one gold page and an answer span. Three ambiguous questions and three with missing information should get a clarification or abstention. All inputs are fictional.

| Metric | Dense | Dense + keywords |
| --- | ---: | ---: |
| Recall@5, answerable | 17/24 (70.8%) | 22/24 (91.7%) |
| Identifier hits@5 | 6/12 | 12/12 |
| Paraphrase hits@5 | 11/12 | 10/12 |
| Correct first page | 8/24 | 16/24 |
| Correct abstentions | 0/6 | 0/6 |
| False abstentions | 0/24 | 0/24 |
| p95 retrieval, single CPU run | 175.18 ms | 339.34 ms |

For NX-710, dense search returned pages 6, 21, 4, 22 and 14. Matching the full identifier put page 1 first, where the East depot's six-day holding period is stated. But keyword weighting pushed the correct page out of the top five for “Which day can I collect a new badge?” The verb “collect” also occurs in receipt policies. Both methods missed the detour question on page 6. [All rankings](results.json)

## Reproduce from the backend directory

Use Python 3.12 and a clean virtual environment. Download the pinned public MiniLM files once. Queries and passages stay local.

```sh
python -m pip install -r evaluation/requirements.txt
model_dir=$(mktemp -d)
base=https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41
curl -fLsS "$base/tokenizer.json" -o "$model_dir/tokenizer.json"
curl -fLsS "$base/onnx/model.onnx" -o "$model_dir/model.onnx"
python -m unittest test_retrieval -v
python evaluate.py "$model_dir" > run.json
```

## Interpretation

The harness uses MiniLM's ONNX export with mean pooling and unit normalization. It shares the app's FAISS L2 index and search helper. The dense score is cosine similarity. The experimental variant adds 0.15 times the sum of log(N / document frequency) for unique shared terms, keeping hyphenated codes intact. It scores every page, which is practical for this small fixture.

Recall@5 counts the fraction of answerable questions whose gold page appears in the first five. First-page accuracy measures retrieval only. Generated citations and answer quality require a separate end-to-end evaluation. The harness bypasses PDF parsing, chunk splitting and generation.

A provisional top-score cutoff of 0.4 failed to reject any unsupported requests. Keyword bonuses change the score scale, so calibrate each method separately on held-out data before using a cutoff in chat. The app keeps dense retrieval. Timing covers one query encoding and search per question, including keyword scoring where applicable, after indexing. Machine load and fixed run order can affect these 30 observations.
