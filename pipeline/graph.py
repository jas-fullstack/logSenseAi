import json
import re
from datetime import datetime, timedelta
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from pipeline.incident_store import find_similar
from pipeline.llm import ask_llm

LOG_FILE = "data/logs/payment-service-2026-11-03.jsonl"
MAX_LINES = 20         # send at most 20 log lines to the LLM
MAX_LINE_CHARS = 300   # cut each line to 300 characters
MINUTES_BEFORE = 10    # a review looks at the logs from 10 minutes before the chosen log...
MINUTES_AFTER = 1      # ...until 1 minute after it

SYSTEM_PROMPT = (
    "You are an SRE assistant. Find the most likely root cause of an incident from its logs. "
    "Only use what the logs show. Past incidents are hints: use one only if the logs support the same cause."
)


class State(TypedDict):
    """The data that moves through the graph."""

    records: list[dict]  # input: log records from the file
    lines: list[str]     # made by prepare
    similar: list[dict]  # made by retrieve: similar past incidents
    answer: str          # made by analyze


def prepare(state: State) -> dict:
    ##Node 1: keep one line per distinct message (numbers ignored), with how often it repeated.
    first = {}   # pattern -> first record with that pattern
    counts = {}  # pattern -> how many records have that pattern
    for record in state["records"]:
        # "Timeout ... waited=5000ms" and "Timeout ... waited=5012ms" become the same pattern
        pattern = (record["level"], record["component"], re.sub(r"\d+", "#", record["message"]))
        if pattern not in first:
            first[pattern] = record
            counts[pattern] = 0
        counts[pattern] += 1

    lines = []
    for pattern, record in list(first.items())[:MAX_LINES]:
        time = record["timestamp"][11:19]
        line = f"{time} {record['level']} {record['component']}: {record['message']}"[:MAX_LINE_CHARS]
        if counts[pattern] > 1:
            line += f"  (x{counts[pattern]})"
        lines.append(line)
    return {"lines": lines}


def retrieve(state: State) -> dict:
    ##Node 2: find past incidents whose symptoms look like these logs (vector search in Chroma).
    ##Search with the ERROR lines only: past incidents store symptoms (errors), and routine
    ##INFO/WARN lines (e.g. fraud score warnings) would pull in unrelated incidents.
    errors = [line for line in state["lines"] if " ERROR " in line]
    query = "\n".join(errors or state["lines"])  # no errors in the window: use all lines
    return {"similar": find_similar(query, k=3)}


def analyze(state: State) -> dict:
    ##Node 3: send the lines and the similar past incidents to the LLM and keep its answer.
    logs = "\n".join(state["lines"])
    past = "\n".join(
        f"- {i['id']} {i['title']}. Root cause: {i['root_cause']} Fix: {i['fix']}" for i in state["similar"]
    )
    prompt = (
        f"Logs (one line per distinct message, xN = how often it repeated):\n{logs}\n\n"
        f"Similar past incidents (they may or may not have the same cause):\n{past}\n\n"
        "Answer in under 150 words with four parts: Root cause, Evidence, Fix, "
        "Similar incident (the id of the past incident with the same cause, or 'none')."
    )
    return {"answer": ask_llm(SYSTEM_PROMPT, prompt)}


def build_graph():
    ##Connect the nodes: START -> prepare -> retrieve -> analyze -> END.
    graph = StateGraph(State)
    graph.add_node("prepare", prepare)
    graph.add_node("retrieve", retrieve)
    graph.add_node("analyze", analyze)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "retrieve")
    graph.add_edge("retrieve", "analyze")
    graph.add_edge("analyze", END)
    return graph.compile()


def load_records(start: str, end: str) -> list[dict]:
    ##Read the log records between two times, e.g. "09:19:00" and "09:22:00".
    ##Each record gets an "id": its line number in the file (1 = first line), so it can be found again.
    records = []
    with open(LOG_FILE, encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            record = json.loads(line)
            time = record["timestamp"][11:19]
            if start <= time < end:
                record["id"] = number
                records.append(record)
    return records


def get_record(log_id: int) -> dict | None:
    ##Return the record with this id (line number), or None if there is no such line.
    with open(LOG_FILE, encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            if number == log_id:
                record = json.loads(line)
                record["id"] = number
                return record
    return None


def shift(time: str, minutes: int) -> str:
    ##Move an "HH:MM:SS" time by some minutes, e.g. shift("09:20:00", -10) -> "09:10:00".
    moved = datetime.strptime(time, "%H:%M:%S") + timedelta(minutes=minutes)
    return moved.strftime("%H:%M:%S")


def review_log(log_id: int) -> dict | None:
    ##Analyze the logs around one log record. Return None if the id does not exist.
    record = get_record(log_id)
    if record is None:
        return None
    time = record["timestamp"][11:19]
    records = load_records(shift(time, -MINUTES_BEFORE), shift(time, MINUTES_AFTER))
    result = build_graph().invoke({"records": records})
    return {"log": record, "lines": result["lines"], "similar": result["similar"], "answer": result["answer"]}


if __name__ == "__main__":
    review = review_log(103)  # the first database timeout, at 09:20:08
    print("Reviewing:", review["log"]["message"])

    print(f"\nSent {len(review['lines'])} distinct lines:")
    for line in review["lines"]:
        print("   ", line)

    print("\nSimilar past incidents:")
    for incident in review["similar"]:
        print(f"    {incident['id']} ({incident['similarity']}) {incident['title']}")

    print("\n--- Answer ---")
    print(review["answer"])
