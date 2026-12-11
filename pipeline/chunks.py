"""Chunking: turn the log file into incident chunks.

A chunk is the piece of text that later becomes ONE vector in the vector database.
We chunk by incident: all errors that come close together are one problem, so they form one chunk.
  - one line per chunk would be too small: 280 near-identical error vectors
  - the whole file as one chunk would be too big: 3 different problems blurred into one vector

Run from the project root:
    python -m pipeline.chunks
"""

import re
from datetime import datetime, timedelta

MAX_LINES = 20         # keep at most 20 distinct lines per text
MAX_LINE_CHARS = 300   # cut each line to 300 characters
GAP_MINUTES = 3        # errors more than 3 minutes apart belong to different incidents
CONTEXT_MINUTES = 1    # also take the logs 1 minute before and after an incident (cause and recovery lines)


def distinct_lines(records: list[dict]) -> list[str]:
    ##Keep one line per distinct message (numbers ignored), with how often it repeated.
    first = {}   # pattern -> first record with that pattern
    counts = {}  # pattern -> how many records have that pattern
    for record in records:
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
    return lines


def to_time(record: dict) -> datetime:
    ##The record's time as a datetime, so we can subtract times and add minutes.
    return datetime.strptime(record["timestamp"][11:19], "%H:%M:%S")


def make_incident_chunks(records: list[dict]) -> list[dict]:
    ##Group the ERROR records into incidents and return one chunk (a dict) per incident.
    ##records: all log records in time order, each with an "id" (see load_records in graph.py).

    # 1. Split the errors into groups: a gap of more than GAP_MINUTES starts a new group.
    groups = []
    for record in records:
        if record["level"] != "ERROR":
            continue
        if groups and to_time(record) - to_time(groups[-1][-1]) <= timedelta(minutes=GAP_MINUTES):
            groups[-1].append(record)  # close to the previous error: same incident
        else:
            groups.append([record])    # first error, or a long gap: new incident

    # 2. Turn each group into a chunk.
    chunks = []
    margin = timedelta(minutes=CONTEXT_MINUTES)
    for errors in groups:
        first, last = errors[0], errors[-1]
        # All records (any level) from 1 minute before the first error to 1 minute after the last one
        context = [r for r in records if to_time(first) - margin <= to_time(r) <= to_time(last) + margin]

        start, end = first["timestamp"][11:19], last["timestamp"][11:19]
        date = first["timestamp"][:10]
        # The date keeps ids unique: 09:20 today and 09:20 tomorrow are different incidents
        chunk_id = f"{first['service']}-{date}-{start[:2]}{start[3:5]}"  # e.g. payment-service-2026-11-03-0920
        header = f"Incident {chunk_id}: {start}-{end}, {len(errors)} errors"
        text = "\n".join([header] + distinct_lines(context))

        chunks.append({
            "id": chunk_id,
            "start": start,
            "end": end,
            "error_count": len(errors),
            "first_log_id": first["id"],
            "last_log_id": last["id"],
            "text": text,                     # this is what gets embedded in the next step
            "chars": len(text),
            "approx_tokens": len(text) // 4,  # rule of thumb: 1 token is about 4 characters of English
        })
    return chunks


if __name__ == "__main__":
    from pipeline.graph import load_records  # imported here: graph.py imports this file too

    records = load_records("00:00:00", "24:00:00")
    chunks = make_incident_chunks(records)
    print(f"{len(records)} log records -> {len(chunks)} incident chunks\n")
    for chunk in chunks:
        print(f"--- {chunk['id']}  ({chunk['error_count']} errors, {chunk['chars']} chars, ~{chunk['approx_tokens']} tokens)")
        print(chunk["text"])
        print()
