"""Vector database of resolved incidents (Chroma), used to find similar past incidents.

Each entry has two parts:
  document  - the text we search by: title + symptoms (what the logs looked like)
  metadata  - what we get back: title, root cause, fix, tags

Fill it from data/incidents/past_incidents.json (run from the project root):
    python -m pipeline.incident_store
"""

import json

import chromadb

from pipeline.llm import embed

DB_DIR = "data/chroma"  # Chroma saves its files in this folder
INCIDENTS_FILE = "data/incidents/past_incidents.json"

client = chromadb.PersistentClient(path=DB_DIR)
collection = client.get_or_create_collection(
    name="incidents",
    embedding_function=None,  # we make the vectors ourselves, with embed() from llm.py
    metadata={"hnsw:space": "cosine"},  # compare vectors by angle (cosine distance)
)


def incident_text(title: str, symptoms: list[str]) -> str:
    ##The text we embed: what the problem looked like, not how it was fixed.
    return title + ". " + ". ".join(symptoms)


def add_incident(incident: dict) -> None:
    ##Store one resolved incident. Storing the same id again updates it (no duplicate).
    text = incident_text(incident["title"], incident["symptoms"])
    collection.upsert(
        ids=[incident["id"]],
        documents=[text],
        embeddings=embed([text]),
        metadatas=[{
            "title": incident["title"],
            "root_cause": incident["root_cause"],
            "fix": incident["fix"],
            "tags": ", ".join(incident["tags"]),  # metadata values must be plain text or numbers
        }],
    )


def find_similar(text: str, k: int = 3) -> list[dict]:
    ##Return the k stored incidents whose symptoms are closest in meaning to text.
    result = collection.query(
        query_embeddings=embed([text]),
        n_results=k,
        include=["metadatas", "distances"],
    )
    similar = []
    # Results are lists of lists (one inner list per query); we sent one query, so use [0].
    for incident_id, metadata, distance in zip(result["ids"][0], result["metadatas"][0], result["distances"][0]):
        similar.append({
            "id": incident_id,
            "title": metadata["title"],
            "root_cause": metadata["root_cause"],
            "fix": metadata["fix"],
            "similarity": round(1 - distance, 2),  # cosine distance 0 = same meaning, so 1 - distance = similarity
        })
    return similar


def load_past_incidents() -> int:
    ##Store every incident from past_incidents.json. Return how many were stored.
    with open(INCIDENTS_FILE, encoding="utf-8") as f:
        incidents = json.load(f)
    for incident in incidents:
        add_incident(incident)
    return len(incidents)


if __name__ == "__main__":
    print(f"Stored {load_past_incidents()} incidents. Collection now holds {collection.count()}.")

    first = collection.get(ids=["INC-101"], include=["documents", "metadatas", "embeddings"])
    print("\nINC-101 as stored:")
    print("  document:  ", first["documents"][0])
    print("  root_cause:", first["metadatas"][0]["root_cause"])
    print("  vector:    ", len(first["embeddings"][0]), "numbers, starting", [round(float(x), 3) for x in first["embeddings"][0][:3]])
