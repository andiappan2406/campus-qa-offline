"""
Run this ONCE before starting the server (or when documents.json changes).
Rebuilds the FAISS vector index using fastembed (lightweight ONNX, no PyTorch needed).
"""
import argparse
import json
import os
import faiss
import numpy as np
from fastembed import TextEmbedding


MODEL_NAME = "BAAI/bge-small-en-v1.5"


def ingest_documents(
    documents_path: str = "data/documents.json",
    index_path: str = "data/policy_index.faiss",
    meta_path: str = "data/policy_metadata.json",
    *,
    query_log_path: str | None = None,
    download_model: bool = False,
):
    print(f"Loading documents from {documents_path}...")
    with open(documents_path) as f:
        documents = json.load(f)

    if query_log_path:
        with open(query_log_path, encoding="utf-8") as source:
            for record in json.load(source):
                if record.get("verified") is not True:
                    continue
                documents.append({
                    "id": f"query_log:{record['id']}",
                    "source": f"Verified query log: {record['question']}",
                    "text": record["answer"],
                })
    ids = set()
    for document in documents:
        if any(not isinstance(document.get(field), str) or not document[field].strip()
               for field in ("id", "source", "text")):
            raise ValueError("Each record requires a nonempty id, source and text")
        if document["id"] in ids:
            raise ValueError(f"Duplicate record id: {document['id']}")
        ids.add(document["id"])
    if not documents:
        raise ValueError("No records to index")
    texts = [f"{document['source']} {document['text']}" for document in documents]

    print(f"Loading fastembed model ({MODEL_NAME})...")
    model = TextEmbedding(model_name=MODEL_NAME, threads=4, local_files_only=not download_model)

    print("Encoding texts...")
    embeddings_gen = model.embed(texts)
    embeddings = np.array(list(embeddings_gen), dtype=np.float32)

    # Normalize vectors so that Inner Product == Cosine Similarity
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / np.where(norms == 0, 1e-10, norms)

    dimension = embeddings.shape[1]
    # IndexFlatIP with normalized vectors = exact cosine similarity search
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)

    os.makedirs(os.path.dirname(index_path), exist_ok=True)
    print(f"Saving FAISS index to {index_path}...")
    faiss.write_index(index, index_path)

    print(f"Saving metadata to {meta_path}...")
    with open(meta_path, "w") as f:
        json.dump(documents, f, indent=2)

    print(f"Ingestion complete. Indexed {len(documents)} documents.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the local PS7 retrieval index")
    parser.add_argument("--documents", default="data/documents.json")
    parser.add_argument("--query-log", help="JSON array of verified historical question/answer records")
    parser.add_argument("--download-model", action="store_true", help="Allow fetching the public embedding model during setup")
    args = parser.parse_args()
    ingest_documents(args.documents, query_log_path=args.query_log, download_model=args.download_model)
