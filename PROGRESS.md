# LogSense AI: Progress Notes

Learning project: an AI incident intelligence platform (logs → incidents → similar past incidents → LLM root cause → dashboard).
Stack, constraints and working style are in the original brief; key points are repeated below.

Last session: 2026-12-07. **Resume at step 7 (finish checks), then step 8.**

## Done

| Step | Files | Notes |
|---|---|---|
| 1. `.gitignore` | `.gitignore` | Ignores `.venv/`, `__pycache__/`, `.env`, `data/exports/`, `data/llm_cache/` |
| 2. Requirements | `requirements.txt` | `langchain-anthropic`, `langgraph`, `python-dotenv`, `boto3`. The full `langchain` package was removed: we only need `langchain-core`, which comes with the others. |
| 3. Virtual environment | `.venv/` (not committed), `requirements.lock.txt` | Python 3.14.6. Lock file lists the exact versions that worked. |
| 4. Settings template | `.env.example` | **`.env` not created yet.** API key still to add. |
| 5. Log generator | `sample_service/generate_logs.py` → `data/logs/payment-service-2026-11-03.jsonl` | 912 lines, 280 errors, 3 planted failures: DB pool exhausted (09:20), gateway timeout (09:55), bad deploy v2.4.0 KeyError (10:30). Seed 42, so output is the same every run. |
| 6. Past incidents | `data/incidents/past_incidents.json` | 14 resolved incidents (INC-101 to INC-114): close matches, misleading matches (same symptom, different cause) and unrelated ones. Used for retrieval. |
| 7. Claude wrapper (code written) | `pipeline/llm.py` | `ask_claude(system, prompt)`: Haiku 5.5, `max_tokens=1024`, effort `low`, 12,000-character prompt limit, disk cache in `data/llm_cache/` keyed by SHA-256 of the request. |

## Next

1. **Finish step 7**
   - Create `.env`: `Copy-Item .env.example .env`, then `code .env` and paste your key. Optionally set a $5 spend limit in the Claude Console.
   - Import check: `python -c "import pipeline.llm; print('import OK')"`
   - Smoke test (first API call, under $0.0002): `python -m pipeline.llm`. Run it twice; the second run should say `(from cache: 0 tokens used)`.
2. **Step 8:** `pipeline/graph.py`, a LangGraph pipeline with `prepare` and `analyze` nodes. `prepare` enforces at most 20 log lines, each cut to 300 characters.
3. **Step 9:** grouping errors into incidents, then retrieval, then the evaluation script.
   - Decision pending: Anthropic has no embeddings API. Choose a local `sentence-transformers` model or keyword search (TF-IDF) for retrieval. Then choose SQLite or pgvector.
   - The correct answers for today's 3 failures go in `evals/`, **not** in `past_incidents.json`, so the evaluation stays fair.
4. Later: FastAPI backend, React dashboard, CloudWatch through boto3 (dedicated read-only IAM user, one log group).

## Resume checklist

Work so far is on the branch `steps-1-to-7` (not yet merged into `master`).

```powershell
cd D:\logSenseAi\logSenseAi
git switch steps-1-to-7
.\.venv\Scripts\Activate.ps1
```

To merge into `master` later, open a pull request on GitHub from `steps-1-to-7`.

Then tell Claude: *"Read PROGRESS.md and continue from step 7. Same teaching style as before."*

## Working style (from the brief)

- One step at a time: say the file path and purpose, create the file, explain it line by line, explain new Python concepts.
- Give the PowerShell command and the expected output after each step, and note when it differs from Linux. Wait for confirmation.
- Estimate tokens before any API call. Use Claude only where a step needs it.
- Small fixes over rewrites. Commit or push only when asked.

## Python concepts covered so far

Imports, modules, constants, lists, tuples, dictionaries, tuple unpacking, functions, type hints, f-strings, `str.format`, loops and `range`, `lambda`, `with` blocks, `pathlib`, `json.dumps` / `json.load`, generator expressions, `if __name__ == "__main__"`, environment variables and `python-dotenv`, decorators (`@lru_cache`), hashing (SHA-256), `dict.get` with a default.
