"""Step 8: the analysis pipeline as a LangGraph graph.

    START -> prepare -> analyze -> END

prepare: turns raw log records into at most 20 short lines (no API call).
analyze: asks Claude for the likely root cause (one API call, cached).

Run a demo on the 09:20 failure from the project root:
    python -m pipeline.graph
"""

import json
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from pipeline.llm import ask_claude

MAX_LINES = 20         # never send more than 20 log lines to Claude
MAX_LINE_CHARS = 300   # cut each line to 300 characters
LOG_FILE = Path("data/logs/payment-service-2026-11-03.jsonl")


class PipelineState(TypedDict):
    """The data passed from node to node. Each node returns only the keys it sets."""

    records: list[dict]   # input: raw log records (dicts from the .jsonl file)
    lines: list[str]      # set by prepare: short, trimmed lines for the prompt
    omitted: int          # set by prepare: how many records did not fit
    analysis: str         # set by analyze: Claude's answer
    input_tokens: int     # set by analyze
    output_tokens: int    # set by analyze
    cached: bool          # set by analyze: True when no API call was made


def format_record(record: dict) -> str:
    """One record -> 'HH:MM:SS LEVEL component: message', cut to MAX_LINE_CHARS."""
    time = record.get("timestamp", "")[11:19]   # "2026-11-03T09:20:08.083Z" -> "09:20:08"
    level = record.get("level", "?")
    component = record.get("component", "?")
    message = record.get("message", "")
    line = f"{time} {level} {component}: {message}"
    return line[:MAX_LINE_CHARS]


def prepare(state: PipelineState) -> dict:
    """Node 1: keep the first MAX_LINES records as short lines. No API call."""
    records = state["records"]
    kept = records[:MAX_LINES]
    return {
        "lines": [format_record(record) for record in kept],
        "omitted": len(records) - len(kept),
    }


SYSTEM_PROMPT = (
    "You are an SRE assistant. You read application logs from one incident "
    "and explain the most likely root cause. Base every claim on the log lines given, "
    "and say so if they are not enough to decide."
)

PROMPT_TEMPLATE = """Logs from one incident ({count} lines{omitted_note}):

{lines}

Answer in under 120 words, in exactly three parts:
Root cause: ...
Evidence: the log lines that show it
Next step: one action to confirm or fix it"""


def build_prompt(state: PipelineState) -> str:
    """Put the prepared lines into the prompt template."""
    omitted = state["omitted"]
    omitted_note = f", {omitted} more not shown" if omitted else ""
    return PROMPT_TEMPLATE.format(
        count=len(state["lines"]),
        omitted_note=omitted_note,
        lines="\n".join(state["lines"]),
    )


def analyze(state: PipelineState) -> dict:
    """Node 2: ask the LLM for the root cause (one call, cached)."""
    answer = ask_claude(SYSTEM_PROMPT, build_prompt(state))
    return {
        "analysis": answer["text"],
        "input_tokens": answer["input_tokens"],
        "output_tokens": answer["output_tokens"],
        "cached": answer["cached"],
    }


def build_graph():
    """Wire the nodes together: START -> prepare -> analyze -> END."""
    graph = StateGraph(PipelineState)
    graph.add_node("prepare", prepare)
    graph.add_node("analyze", analyze)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "analyze")
    graph.add_edge("analyze", END)
    return graph.compile()


def load_records(path: Path, start: str, end: str) -> list[dict]:
    """Read the log records whose time (HH:MM:SS) is from start up to, not including, end."""
    records = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            record = json.loads(line)
            time = record["timestamp"][11:19]
            if start <= time < end:
                records.append(record)
    return records


if __name__ == "__main__":
    # Demo: the 09:20 failure (DB pool exhausted). Window starts a minute early to show normal traffic.
    records = load_records(LOG_FILE, "09:19:00", "09:22:00")
    print(f"Loaded {len(records)} records from {LOG_FILE}")

    result = build_graph().invoke({"records": records})

    print(f"Sent {len(result['lines'])} lines to the model ({result['omitted']} omitted):")
    for line in result["lines"]:
        print("   ", line)
    print("\n--- Analysis ---")
    print(result["analysis"])
    if result["cached"]:
        print("\n(from cache: 0 tokens used)")
    else:
        print(f"\n({result['input_tokens']} input + {result['output_tokens']} output tokens)")
