# LogSense AI: Progress Notes

Learning project: an AI incident intelligence platform (logs → incidents → similar past incidents → LLM root cause → dashboard).
Stack, constraints and working style are in the original brief; key points are repeated below.

Last session: 2026-12-08 (moved from Windows to macOS). **Step 8 done. Resume at step 9 (group errors into incidents; then the retrieval decision).**

## Done

| Step | Files | Notes |
|---|---|---|
| 1. `.gitignore` | `.gitignore` | Ignores `.venv/`, `__pycache__/`, `.env`, `data/exports/`, `data/llm_cache/` |
| 2. Requirements | `requirements.txt` | `langchain-anthropic`, `langchain-ollama`, `langgraph`, `python-dotenv`, `boto3`. The full `langchain` package is not needed: `langchain-core` comes with the others. |
| 3. Virtual environment | `.venv/` (not committed), `requirements.lock.txt` | Mac: Python 3.13.13 (Windows used 3.14.6). Lock file lists the exact versions that worked. |
| 4. Settings | `.env.example`, `.env` (not committed) | Only `ANTHROPIC_API_KEY`, unused while on Ollama. |
| 5. Log generator | `sample_service/generate_logs.py` → `data/logs/payment-service-2026-11-03.jsonl` | 912 lines, 280 errors, 3 planted failures: DB pool exhausted (09:20), gateway timeout (09:55), bad deploy v2.4.0 KeyError (10:30). Seed 42, so output is the same every run. |
| 6. Past incidents | `data/incidents/past_incidents.json` | 14 resolved incidents (INC-101 to INC-114): close matches, misleading matches (same symptom, different cause) and unrelated ones. Used for retrieval. |
| 7. LLM wrapper | `pipeline/llm.py` | Simplified on request to **Ollama only**: `ask_llm(system, prompt) -> str`, `ChatOllama(model="llama3.1", temperature=0, num_predict=1024)`, 12,000-character prompt limit. The Claude switch and the disk cache were removed (git history has them). `langchain-anthropic` is still in requirements for a possible later comparison. |
| 8. Graph | `pipeline/graph.py` | Simplified on request. `State` (records → lines → answer), `prepare` (first 20 records as `HH:MM:SS LEVEL component: message`, max 300 chars), `analyze` (one `ask_llm` call), `build_graph`, `load_records(start, end)`. `python -m pipeline.graph` on 09:19–09:22: with temperature 0, llama3.1 says "pool exhausted" and names the settlement job (started 09:20:00, 18 connections) as the thing to investigate, though not firmly as the cause; 20 of 40 records were dropped. |

## Next

1. **Step 9:** group errors into incidents, then retrieval, then the evaluation script.
   - Improve line selection: keep distinct messages instead of the first 20, so repeated errors do not crowd out the clue.
   - Retrieval is over **past incidents**, not raw logs (logs are searched by time window).
   - Decision pending: Anthropic has no embeddings API. Choose a local `sentence-transformers` model or keyword search (TF-IDF). Then SQLite or pgvector. Leaning: sentence-transformers + SQLite.
   - Add a `severity` field (critical / high / low) to the analysis; locally, print the alert email a critical incident *would* send.
   - The correct answers for the 3 failures go in `evals/`, **not** in `past_incidents.json`, so the evaluation stays fair. Optionally compare llama3.1 with Claude.
2. Later: FastAPI backend, React dashboard, CloudWatch through boto3 (dedicated read-only IAM user, one log group).
3. **Alerts on AWS** (after CloudWatch; local first, then AWS):
   - Stage 1, no code: CloudWatch Logs metric filter `{ ($.level = "ERROR") || ($.level = "CRITICAL") }` → alarm on a threshold (e.g. ≥ 10 in 5 min) → SNS topic → email. Needs more permissions than the read-only user.
   - Stage 2: alarm → SNS → Lambda that reads the logs for that window, runs `graph.py` (one LLM call per incident), and emails the root cause only when severity is critical.

## Resume checklist (macOS)

```bash
cd /Users/sanjeevkumar/Documents/ragProject/awsProject/logSenseAi
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
ollama list                        # llama3.1 should be listed; the Ollama app must be running
python -m pipeline.llm             # smoke test (one sentence from llama3.1)
```

Fresh machine: `python3 -m venv .venv`, activate, `pip install -r requirements.lock.txt`, `ollama pull llama3.1`.
VS Code: ⌘ + Shift + P → **Python: Select Interpreter** → `./.venv/bin/python`.

Then tell Claude: *"Read PROGRESS.md and continue from where we left. Same teaching style as before."*

## Working style (from the brief)

- Keep code simple and readable (plain loops, few functions, few state keys); the user asked for this.
- One step at a time, split into small parts: say the file path and purpose, write the part, explain it line by line, explain new Python concepts.
- Give the terminal command and the expected output after each part (Mac commands now; note Windows differences). Wait for confirmation.
- Estimate tokens before any paid API call. Use an LLM only where a step needs it; the project runs on local Ollama (free).
- Small fixes over rewrites. Commit or push only when asked.

## Python concepts covered so far

Imports, modules, constants, lists, tuples, dictionaries, tuple unpacking, functions, type hints (incl. generics like `list[dict]`), f-strings (incl. `!r`), `str.format`, loops and `range`, `lambda`, `with` blocks, `pathlib` (incl. the `/` operator), `json.dumps` / `json.loads`, generator expressions, list comprehensions, string and list slicing, `if __name__ == "__main__"`, `python -m` and absolute imports, environment variables, `os.getenv` and `python-dotenv`, decorators (`@lru_cache`, singleton), keyword arguments, hashing (SHA-256), `str` vs `bytes`, method chaining, `dict.get` with a default, `x or {}`, `raise` / `ValueError`, early return, `TypedDict`, inheritance (`BaseChatModel`).
