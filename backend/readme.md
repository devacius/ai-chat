Steps to run backend - 
1. Create venv and activate that using 

```python3 -m venv venv
source venv/bin/activate
```
2. Install dependencies from requirement.txt using 
pip install -r requirements.txt

3. Start local server using 
uvicorn main:app --reload

## PDF sessions

The Angular client attaches a random 256-bit session token to uploads and questions
in the `X-Document-Session` header. It keeps this token in sessionStorage. For API
clients without that header, keep the HTTP-only cookie returned by the upload.
A document ID alone returns 404. The same session can reuse its ID after an API
restart. The browser still needs its original local File object to open a PDF link.

Set `AI_CHAT_DB` to a private path on a persistent local volume before starting
the server. The default is `backend/.data/documents.sqlite3`. Workers must share
the same file. Replacing an ephemeral deployment filesystem discards its contents.

SQLite stores extracted text, page numbers, float32 vectors and a digest of the
session token. FAISS reconstructs its flat index from those vectors on each
question. Access expires 24 hours after upload. A subsequent successful upload
removes expired rows. Treat the database and backups as sensitive. Uploads from
the previous in-memory version must be uploaded again.

## Answer evaluation

Use Python 3.12, the backend dependencies and the [evaluation dependencies and
MiniLM files](evaluation/README.md). Run from the backend directory. The harness
creates a synthetic PDF, runs it through the upload and chat endpoints using a
temporary database, then reports the gold page, answer span and abstentions.

```sh
python -m unittest discover -s . -v
python evaluate_answers.py "$model_dir" --together > hosted-results.json
```

The hosted run sends synthetic passages and questions to Together using
`TOGETHER_API_KEY` and `TOGETHER_MODEL`. To run locally with the quantized
Qwen2.5 0.5B Instruct model, install `llama-cpp-python==0.3.16` and run

```sh
curl -fLsS 'https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf' -o "$model_dir/qwen.gguf"
python evaluate_answers.py "$model_dir" --gguf "$model_dir/qwen.gguf" > local-results.json
```

The strict answer score requires the labeled span and all citations on the gold
page. A matching citation page alone does not establish answer relevance.

### Local evaluation results

[All 30 responses](evaluation/local-answers.json) were generated with Qwen2.5
0.5B Instruct Q4_K_M using llama-cpp-python 0.3.16 at temperature zero and the
pinned MiniLM encoder. The synthetic PDF went through the API with a temporary
SQLite database. Together was not evaluated.

| Measure | Result |
| --- | ---: |
| Answerable questions with the expected span and page | 9/24 |
| Individual citations on the gold page, including unsupported queries as misses | 11/20 |
| Ambiguous or absent questions declined | 3/6 |
| Answerable questions declined | 11/24 |

NX-170 correctly cited the driver's signed statement on page 3. The detour
question returned a fuel receipt rule on page 19 instead of the authorization
policy on page 6. A verbatim quote can still be irrelevant. Abstentions include
both explicit refusals and outputs rejected by the quote validator.
