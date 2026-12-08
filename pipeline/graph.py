"""Step 8: a small LangGraph pipeline.

    START -> prepare -> analyze -> END

Run from the project root:
    python -m pipeline.graph
"""

import json
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from pipeline.llm import ask_llm

LOG_FILE = "data/logs/payment-service-2026-11-03.jsonl"
MAX_LINES = 20         # send at most 20 log lines to the LLM
MAX_LINE_CHARS = 300   # cut each line to 300 characters

SYSTEM_PROMPT = "You are an SRE assistant. Find the most likely root cause of an incident from its logs. Only use what the logs show."


class State(TypedDict):
    """The data that moves through the graph."""

    records: list[dict]  # input: log records from the file
    lines: list[str]     # made by prepare
    answer: str          # made by analyze


def prepare(state: State) -> dict:
    """Node 1: turn the first 20 records into short text lines."""
    lines = []
    for record in state["records"][:MAX_LINES]:
        time = record["timestamp"][11:19]  # "2026-11-03T09:20:08.083Z" -> "09:20:08"
        line = f"{time} {record['level']} {record['component']}: {record['message']}"
        lines.append(line[:MAX_LINE_CHARS])
    return {"lines": lines}


def analyze(state: State) -> dict:
    """Node 2: send the lines to the LLM and keep its answer."""
    logs = "\n".join(state["lines"])
    prompt = f"Logs:\n{logs}\n\nAnswer in under 120 words with three parts: Root cause, Evidence, Next step."
    answer = ask_llm(SYSTEM_PROMPT, prompt)
    return {"answer": answer}


def build_graph():
    """Connect the nodes: START -> prepare -> analyze -> END."""
    graph = StateGraph(State)
    graph.add_node("prepare", prepare)
    graph.add_node("analyze", analyze)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "analyze")
    graph.add_edge("analyze", END)
    return graph.compile()


def load_records(start: str, end: str) -> list[dict]:
    """Read the log records between two times, e.g. "09:19:00" and "09:22:00"."""
    records = []
    with open(LOG_FILE, encoding="utf-8") as f:
        for line in f:
            record = json.loads(line)
            time = record["timestamp"][11:19]
            if start <= time < end:
                records.append(record)
    return records


if __name__ == "__main__":
    records = load_records("09:19:00", "09:22:00")  # the database failure at 09:20
    result = build_graph().invoke({"records": records})

    print(f"Sent {len(result['lines'])} of {len(records)} lines:")
    for line in result["lines"]:
        print("   ", line)

    print("\n--- Answer ---")
    print(result["answer"])
