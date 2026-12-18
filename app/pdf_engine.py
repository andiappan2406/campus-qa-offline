"""
AMYPO PDF-as-Database Knowledge Engine.
Enables uploading official institutional PDFs (handbooks, syllabi, exam schedules, policy circulars)
to function as dynamic vector databases that the Q&A system references and cites with exact page numbers.
"""

import io
import json
import os
import re
import time
from typing import Any, Dict, List, Optional
import pypdf

_BASE_DATA = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
PDF_STORAGE_DIR = os.path.join(_BASE_DATA, "uploaded_pdfs")
PDF_REGISTRY_PATH = os.path.join(_BASE_DATA, "pdf_registry.json")


def sanitize_filename(filename: str) -> str:
    """Removes special characters to create a safe filesystem name."""
    clean = re.sub(r"[^\w\.-]", "_", filename)
    return clean[:120]


def slugify(text: str) -> str:
    """Converts filename to a concise alphanumeric slug for unique IDs."""
    slug = re.sub(r"[^\w]+", "_", text.lower()).strip("_")
    return slug[:50] or f"doc_{int(time.time())}"


def split_text_into_chunks(text: str, max_chars: int = 650, overlap: int = 100) -> List[str]:
    """
    Sentence-aware recursive text chunker that preserves semantic boundaries.
    """
    clean_text = re.sub(r"\s+", " ", text).strip()
    if not clean_text:
        return []

    if len(clean_text) <= max_chars:
        return [clean_text]

    # Split into sentences or punctuation boundaries
    sentences = re.split(r"(?<=[.!?])\s+", clean_text)
    chunks: List[str] = []
    current_chunk: List[str] = []
    current_len = 0

    for sentence in sentences:
        s_len = len(sentence)
        if current_len + s_len > max_chars and current_chunk:
            chunks.append(" ".join(current_chunk))
            # Keep tail for overlap
            overlap_sentences: List[str] = []
            overlap_len = 0
            for prev_s in reversed(current_chunk):
                if overlap_len + len(prev_s) <= overlap:
                    overlap_sentences.insert(0, prev_s)
                    overlap_len += len(prev_s)
                else:
                    break
            current_chunk = overlap_sentences
            current_len = overlap_len

        current_chunk.append(sentence)
        current_len += s_len

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    return [c for c in chunks if len(c.strip()) >= 25]


def iter_pdf_sections(page_text: str, prior_heading: str | None = None):
    """Yield heading/body pairs and carry the current heading across pages."""
    heading = prior_heading
    body = []
    for raw_line in page_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # Explicit numbering and short uppercase labels are common in handbooks.
        # Leave ordinary unnumbered title-case prose in the body.
        numbered = re.fullmatch(r"\d+(?:\.\d+)*(?:[.)])?\s+([A-Za-z].{2,75})", line)
        upper_label = line.isupper() and 2 <= len(line.split()) <= 10 and len(line) <= 80
        if (numbered or upper_label) and not line.endswith((".", "?", "!", ";", "%")):
            if body:
                yield heading, " ".join(body)
            heading = numbered[1] if numbered else line
            body = []
        else:
            body.append(line)
    yield heading, " ".join(body)


class PdfDatabaseEngine:
    """
    Production-grade PDF Knowledge Base engine.
    Parses, chunks, registers, and syncs PDF documents into the live hybrid retrieval index.
    """

    def __init__(
        self,
        storage_dir: str = PDF_STORAGE_DIR,
        registry_path: str = PDF_REGISTRY_PATH,
        *,
        section_aware: bool = False,
    ):
        self.storage_dir = storage_dir
        self.registry_path = registry_path
        self.section_aware = section_aware
        os.makedirs(self.storage_dir, exist_ok=True)
        self._ensure_registry()

    def _ensure_registry(self) -> None:
        if not os.path.exists(self.registry_path):
            with open(self.registry_path, "w") as f:
                json.dump([], f, indent=2)

    def _load_registry(self) -> List[Dict[str, Any]]:
        try:
            with open(self.registry_path, "r") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_registry(self, registry: List[Dict[str, Any]]) -> None:
        with open(self.registry_path, "w") as f:
            json.dump(registry, f, indent=2)

    def ingest_pdf(
        self,
        file_bytes: bytes,
        filename: str,
        retriever: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Parses PDF bytes, extracts text per page, chunks, indexes into FAISS retriever,
        and registers the PDF as a queryable database.
        """
        safe_name = sanitize_filename(filename)
        base_name, _ = os.path.splitext(safe_name)
        pdf_id = f"pdf_{slugify(base_name)}_{int(time.time())}"
        pdf_path = os.path.join(self.storage_dir, f"{pdf_id}_{safe_name}")

        # Save physical PDF
        with open(pdf_path, "wb") as f:
            f.write(file_bytes)

        file_size_kb = round(len(file_bytes) / 1024.0, 2)

        # Extract text via pypdf
        try:
            reader = pypdf.PdfReader(io.BytesIO(file_bytes))
            total_pages = len(reader.pages)
        except Exception as e:
            raise ValueError(f"Failed to parse PDF file '{filename}': {e}")

        extracted_chunks: List[Dict[str, Any]] = []

        heading = None
        for page_idx, page in enumerate(reader.pages):
            page_num = page_idx + 1
            try:
                page_text = page.extract_text() or ""
            except Exception:
                page_text = ""

            sections = iter_pdf_sections(page_text, heading) if self.section_aware else [(None, page_text)]
            chunk_index = 0
            for heading, text in sections:
                for chunk_text in split_text_into_chunks(text, max_chars=600, overlap=80):
                    chunk_id = f"{pdf_id}_p{page_num}_c{chunk_index}"
                    source = f"{safe_name} (Page {page_num})"
                    if heading:
                        source += f" · {heading}"
                    extracted_chunks.append({
                        "id": chunk_id,
                        "source": source,
                        "text": chunk_text,
                        "search_context": source if heading else "",
                        "pdf_metadata": {
                            "pdf_id": pdf_id,
                            "filename": safe_name,
                            "page": page_num,
                            "total_pages": total_pages,
                            "chunk_index": chunk_index,
                            **({"section": heading} if heading else {}),
                        },
                    })
                    chunk_index += 1

        # Persist extracted chunks to disk
        chunks_file = os.path.join(self.storage_dir, f"{pdf_id}_chunks.json")
        with open(chunks_file, "w") as f:
            json.dump(extracted_chunks, f, indent=2)

        # Ingest chunks into live FAISS & BM25 retriever
        indexed_count = 0
        if retriever is not None and extracted_chunks:
            indexed_count = retriever.add_documents(extracted_chunks)

        # Record in registry
        record = {
            "pdf_id": pdf_id,
            "filename": safe_name,
            "filepath": pdf_path,
            "chunks_file": chunks_file,
            "total_pages": total_pages,
            "total_chunks": len(extracted_chunks),
            "file_size_kb": file_size_kb,
            "uploaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "indexed",
        }

        registry = self._load_registry()
        registry.insert(0, record)
        self._save_registry(registry)

        print(f"[PDF Engine] Successfully ingested '{safe_name}': {total_pages} pages, {len(extracted_chunks)} chunks indexed.")
        return record

    def list_documents(self) -> List[Dict[str, Any]]:
        """Returns all registered PDF databases."""
        return self._load_registry()

    def delete_document(self, pdf_id: str, retriever: Optional[Any] = None) -> bool:
        """Deletes a PDF database, its chunks, and clears its vectors from the retriever."""
        registry = self._load_registry()
        target = next((item for item in registry if item["pdf_id"] == pdf_id), None)
        if not target:
            return False

        # Remove from retriever index
        if retriever is not None:
            retriever.remove_documents_by_prefix(f"{pdf_id}_")

        # Delete physical files
        for key in ["filepath", "chunks_file"]:
            fpath = target.get(key)
            if fpath and os.path.exists(fpath):
                try:
                    os.remove(fpath)
                except OSError:
                    pass

        # Update registry
        registry = [item for item in registry if item["pdf_id"] != pdf_id]
        self._save_registry(registry)
        return True

    def load_all_into_retriever(self, retriever: Any) -> int:
        """
        Loads all previously ingested PDF database chunks into the retriever on system startup.
        """
        registry = self._load_registry()
        total_loaded = 0
        all_chunks: List[Dict[str, Any]] = []

        for doc in registry:
            chunks_path = doc.get("chunks_file")
            if chunks_path and os.path.exists(chunks_path):
                try:
                    with open(chunks_path, "r") as f:
                        chunks = json.load(f)
                        all_chunks.extend(chunks)
                except Exception as e:
                    print(f"[PDF Engine] Error loading chunks for {doc.get('pdf_id')}: {e}")

        if all_chunks:
            total_loaded = retriever.add_documents(all_chunks)
            print(f"[PDF Engine] Restored {total_loaded} PDF knowledge chunks across {len(registry)} uploaded databases.")

        return total_loaded


# Singleton instance
pdf_engine = PdfDatabaseEngine(section_aware=os.getenv("PS7_PDF_CHUNKING") == "section")
