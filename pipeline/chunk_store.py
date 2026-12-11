"""Store incident chunks in the vector database (Qdrant).

Qdrant is a separate server running in Docker. See the saved chunks in the browser:
    http://localhost:6333/dashboard#/collections

(Past incidents are still in Chroma: see incident_store.py.)

Run from the project root (Ollama and Qdrant must be running):
    python -m pipeline.chunk_store
"""

import uuid

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from pipeline.llm import embed

COLLECTION = "log_chunks"
client = QdrantClient(url="http://localhost:6333")


def point_id(chunk_id: str) -> str:
    ##Qdrant ids must be a number or a UUID, so turn our text id into a UUID.
    ##The same text always gives the same UUID, so saving a chunk again updates it.
    return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))


def store_chunks(chunks: list[dict]) -> int:
    ##Embed each chunk's text and save it. Return how many chunks the collection now holds.
    vectors = embed([chunk["text"] for chunk in chunks])  # one vector per chunk

    # First time only: create the collection. Qdrant needs to know how long the vectors are.
    if vectors and not client.collection_exists(COLLECTION):
        client.create_collection(
            COLLECTION,
            vectors_config=VectorParams(size=len(vectors[0]), distance=Distance.COSINE),
        )

    points = []
    for chunk, vector in zip(chunks, vectors):
        # payload = everything we want to see or get back with the vector (here: the whole chunk)
        points.append(PointStruct(id=point_id(chunk["id"]), vector=vector, payload=chunk))
    if points:
        client.upsert(COLLECTION, points=points)  # upsert = update if the id exists, else insert

    if not client.collection_exists(COLLECTION):
        return 0
    return client.count(COLLECTION).count


def search_chunks(question: str, k: int = 3) -> list[dict]:
    ##Return the k saved chunks closest in meaning to the question, best match first.
    if not client.collection_exists(COLLECTION):
        return []  # nothing saved yet
    vector = embed([question])[0]  # must be the same model that embedded the chunks
    found = client.query_points(COLLECTION, query=vector, limit=k).points
    return [{**point.payload, "similarity": round(point.score, 2)} for point in found]


if __name__ == "__main__":
    from pipeline.chunks import make_incident_chunks
    from pipeline.graph import load_records

    chunks = make_incident_chunks(load_records("00:00:00", "24:00:00"))
    total = store_chunks(chunks)
    print(f"Stored {len(chunks)} chunks. Collection now holds {total}.")
    print("See them at http://localhost:6333/dashboard#/collections")
