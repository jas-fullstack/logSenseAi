# LogSense AI

LogSense AI is an AI incident-analysis tool for service logs. It reads application logs, finds the errors, compares them with past incidents, and asks an LLM for the most likely root cause and a next step.

> **Status:** early development (learning project). The data, the LLM layer and a first analysis pipeline work (steps 1–8). There is no API or UI yet.

## How it works

```
Logs (.jsonl file now, AWS CloudWatch later)
   │  1. load the records for a time window
   ▼
prepare   – shorten records to "HH:MM:SS LEVEL component: message", keep at most 20 lines of 300 chars
   │
   ▼
analyze   – one LLM call: root cause, evidence, next step
   │
   ▼
Answer  (planned: + similar past incidents, severity, alerts, dashboard)
```

Planned for step 9: group errors into incidents, then a **retrieve** node between `prepare` and `analyze` that finds similar **past incidents** (RAG over incident history, not over raw logs).

### Design decisions

- **One place talks to the LLM:** [`pipeline/llm.py`](pipeline/llm.py). Every call goes through `ask_llm()`, so the limits apply everywhere and the model can be swapped in one file.
- **Local model:** a free `llama3.1` model running on your machine through [Ollama](https://ollama.com). No API key, no cost. `temperature=0`, so the same prompt gives the same answer.
- **Limits:** at most 20 log lines of 300 characters each, a 12,000-character prompt limit and 1,024 output tokens per answer.
- **Deterministic test data:** the sample logs are generated with a fixed random seed, so every developer gets the same file.

## Project structure

| Path | What it does |
|---|---|
| [`sample_service/generate_logs.py`](sample_service/generate_logs.py) | Generates 2 hours of fake JSON Lines logs for a `payment-service`, with 3 planted failures (see below). Standard library only. |
| `data/logs/payment-service-2026-11-03.jsonl` | Generated logs: 912 lines, 280 errors. One JSON object per line: `timestamp`, `level`, `service`, `component`, `request_id`, `message`. |
| `data/incidents/past_incidents.json` | 14 resolved incidents (INC-101 to INC-114), each with symptoms, root cause, fix and tags. Includes close matches, misleading matches (same symptom, different cause) and unrelated ones, to test retrieval. |
| [`pipeline/llm.py`](pipeline/llm.py) | LLM wrapper. `ask_llm(system, prompt)` sends the prompt to llama3.1 in Ollama and returns the answer text. |
| [`pipeline/graph.py`](pipeline/graph.py) | LangGraph pipeline `START → prepare → analyze → END`. `State` (records → lines → answer), `prepare` (first 20 records as short lines), `analyze` (one LLM call), `build_graph`, `load_records` (read a time window from the log file). `python -m pipeline.graph` runs it on the 09:20 failure. |
| `requirements.txt` | Direct dependencies: `langchain-anthropic`, `langchain-ollama`, `langgraph`, `python-dotenv`, `boto3`. |
| `requirements.lock.txt` | Exact versions known to work. Install from this one. |
| `.env.example` | Settings template. Copy it to `.env` (git-ignored). Not needed while the project runs on Ollama. |
| [`PROGRESS.md`](PROGRESS.md) | Detailed session notes: what was done in each step, open decisions, resume checklist. |

### Planted failures in the sample logs

| Time (UTC) | Failure | Hidden cause visible in the logs |
|---|---|---|
| 09:20–09:28 | DB connection pool exhausted, `503 database unavailable` | `Started settlement report job (opens 18 db connections)` |
| 09:55–10:01 | Card gateway timeouts and retries | `Card gateway latency p95=2800ms` |
| 10:30–10:40 | `KeyError: 'currency'`, `500 internal error` | `Deployed payment-service release v2.4.0` (fixed by rollback to v2.3.9) |

The correct answers will live in `evals/` (planned), **not** in `past_incidents.json`, so retrieval can't simply look them up.

## Setup

Requirements: Python 3.13+ (3.14 also tested) and [Ollama](https://ollama.com), which must be running.

```bash
git clone https://github.com/jas-fullstack/logSenseAi.git
cd logSenseAi

python3 -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.lock.txt

ollama pull llama3.1                   # download the model once (4.9 GB)
```

## Running

Run every command from the project root, with `python -m` (the modules use absolute imports such as `from pipeline.llm import ...`).

```bash
python sample_service/generate_logs.py   # (re)generate the sample logs; same output every time
python -m pipeline.llm                   # LLM smoke test: prints one sentence from llama3.1
python -m pipeline.graph                 # run the pipeline on the 09:20 failure
```

Quick checks of the pipeline that make no LLM call:

```bash
python -c "from pipeline.graph import build_graph; print(build_graph().get_graph().draw_mermaid())"
```

## Roadmap

| Step | Status | What |
|---|---|---|
| 1–6 | ✅ Done | Repo setup, requirements, settings, log generator, past incidents |
| 7 | ✅ Done | LLM wrapper `ask_llm()` for local llama3.1 (Ollama) |
| 8 | ✅ Done | LangGraph pipeline `prepare → analyze`; demo `python -m pipeline.graph` on the 09:20 failure (llama3.1 finds pool exhaustion and points to the settlement job as the thing to check) |
| 9 | Planned | Group errors into incidents; retrieve similar past incidents (embeddings with `sentence-transformers` or TF-IDF; storage in SQLite or pgvector, decision pending); add a `severity` field; evaluation script in `evals/` (optionally compare llama3.1 with Claude) |
| 10+ | Planned | FastAPI backend, React dashboard |
| AWS | Planned | Read logs from CloudWatch with boto3 (read-only IAM user, one log group) |
| Alerts | Planned | Stage 1: CloudWatch metric filter on `ERROR`/`CRITICAL` → alarm → SNS email. Stage 2: alarm → Lambda runs this pipeline and emails the root cause only for critical incidents |

## Contributing notes

- Keep all LLM calls in `pipeline/llm.py`. Don't create model clients elsewhere.
- Never commit `.env` or API keys.
- Keep pipeline nodes as plain functions `(state) -> dict of updated keys`, so they can be tested without LangGraph or an LLM.
