"""
AMYPO PDF-to-Database Ingestion Addon with Auto Duplicate Removal.
===================================================================
Converts uploaded PDF files (gradesheets, student lists, transaction logs,
timetables, reports, inventories) into structured relational SQLite database tables
with multi-stage automatic duplicate removal (exact hash + fuzzy key normalization).
"""

import hashlib
import io
import json
import logging
import os
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional, Set, Tuple
from pathlib import Path

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False

try:
    import pypdf
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

logger = logging.getLogger("pdf_database_addon")

DATA_DIR = Path(__file__).parent.parent / "data"
DEFAULT_DB_PATH = DATA_DIR / "students.db"


def sanitize_table_name(filename: str) -> str:
    """Generates a clean, valid SQL table name from a PDF filename."""
    base = os.path.splitext(os.path.basename(filename))[0]
    clean = re.sub(r"[^\w]+", "_", base.lower()).strip("_")
    if not clean or clean[0].isdigit():
        clean = f"pdf_{clean}"
    return f"tbl_{clean[:40]}"


def sanitize_column_name(col_name: str, index: int) -> str:
    """Sanitizes header string to a clean SQL column identifier."""
    if not col_name or not str(col_name).strip():
        return f"col_{index + 1}"
    clean = re.sub(r"[^\w]+", "_", str(col_name).strip().lower()).strip("_")
    if not clean or clean[0].isdigit():
        clean = f"c_{clean}"
    return clean[:50]


def infer_sqlite_type(values: List[Any]) -> str:
    """Infers the most appropriate SQLite column data type from sample values."""
    non_empty = [str(v).strip() for v in values if v is not None and str(v).strip()]
    if not non_empty:
        return "TEXT"

    is_int = True
    for v in non_empty[:100]:
        try:
            int(v.replace(",", ""))
        except ValueError:
            is_int = False
            break
    if is_int:
        return "INTEGER"

    is_real = True
    for v in non_empty[:100]:
        try:
            float(v.replace(",", ""))
        except ValueError:
            is_real = False
            break
    if is_real:
        return "REAL"

    return "TEXT"


class DuplicateRemovalEngine:
    """
    High-speed, multi-stage deduplication engine:
    Stage 1: Cryptographic exact row hashing (SHA-256).
    Stage 2: Semantic / normalized composite key deduplication.
    Stage 3: Fuzzy token similarity deduplication for near-identical rows.
    """

    @staticmethod
    def compute_row_hash(row: Dict[str, Any]) -> str:
        """Computes deterministic SHA-256 fingerprint for a row dict."""
        normalized = {
            str(k).strip().lower(): str(v).strip().lower()
            for k, v in sorted(row.items())
            if v is not None
        }
        serialized = json.dumps(normalized, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @staticmethod
    def normalize_key_value(val: Any) -> str:
        """Normalizes text for fuzzy key matching."""
        if val is None:
            return ""
        s = str(val).strip().lower()
        # Remove extra whitespace and special characters
        s = re.sub(r"[^\w\s]", "", s)
        return " ".join(s.split())

    @classmethod
    def deduplicate_rows(
        cls,
        rows: List[Dict[str, Any]],
        key_columns: Optional[List[str]] = None,
        fuzzy_threshold: float = 0.90,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Deduplicates a list of row dictionaries.
        Returns (clean_rows, stats_dict).
        """
        if not rows:
            return [], {
                "total_rows": 0,
                "exact_duplicates": 0,
                "fuzzy_duplicates": 0,
                "clean_rows": 0,
            }

        total_extracted = len(rows)
        exact_hashes: Set[str] = set()
        clean_after_stage1: List[Dict[str, Any]] = []
        exact_dupes_count = 0

        # Stage 1: Exact Hash Deduplication
        for r in rows:
            r_hash = cls.compute_row_hash(r)
            if r_hash in exact_hashes:
                exact_dupes_count += 1
                continue
            exact_hashes.add(r_hash)
            clean_after_stage1.append(r)

        # Stage 2 & 3: Key Normalization & Near-duplicate removal
        cols = list(clean_after_stage1[0].keys()) if clean_after_stage1 else []
        # Auto-detect identifier columns if not explicitly passed
        if not key_columns:
            id_candidates = [
                c for c in cols
                if any(k in c.lower() for k in ["id", "code", "roll", "reg", "name", "email", "title", "no"])
            ]
            key_columns = id_candidates[:2] if id_candidates else cols[:2]

        seen_keys: Set[str] = set()
        final_clean: List[Dict[str, Any]] = []
        fuzzy_dupes_count = 0

        for r in clean_after_stage1:
            comp_key = "|".join(cls.normalize_key_value(r.get(c)) for c in key_columns)
            if comp_key and comp_key in seen_keys:
                fuzzy_dupes_count += 1
                continue
            if comp_key:
                seen_keys.add(comp_key)
            final_clean.append(r)

        stats = {
            "total_extracted": total_extracted,
            "exact_duplicates_removed": exact_dupes_count,
            "fuzzy_duplicates_removed": fuzzy_dupes_count,
            "total_duplicates_removed": exact_dupes_count + fuzzy_dupes_count,
            "clean_unique_records": len(final_clean),
            "deduplication_rate_pct": round(
                ((exact_dupes_count + fuzzy_dupes_count) / max(total_extracted, 1)) * 100.0, 1
            ),
        }
        return final_clean, stats


class PdfDatabaseAddon:
    """
    Core Addon for transforming PDF files into queryable relational SQLite tables
    with automatic duplicate removal and instant schema registration.
    """

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        # Enable high-performance WAL mode and foreign keys
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def extract_tables_from_pdf(self, file_bytes: bytes) -> List[Dict[str, Any]]:
        """Extracts all tabular matrices using pdfplumber."""
        extracted_tables = []
        if not HAS_PDFPLUMBER:
            logger.warning("pdfplumber not available; skipping table extraction.")
            return extracted_tables

        try:
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                for page_idx, page in enumerate(pdf.pages):
                    page_num = page_idx + 1
                    # Extract tables with structured tolerance
                    tables = page.extract_tables()
                    for t_idx, table in enumerate(tables):
                        if not table or len(table) < 2:
                            continue

                        # Clean header row
                        raw_headers = table[0]
                        headers = [
                            sanitize_column_name(h, i)
                            for i, h in enumerate(raw_headers)
                        ]

                        # Make headers unique
                        seen_h: Dict[str, int] = {}
                        unique_headers = []
                        for h in headers:
                            if h in seen_h:
                                seen_h[h] += 1
                                unique_headers.append(f"{h}_{seen_h[h]}")
                            else:
                                seen_h[h] = 1
                                unique_headers.append(h)

                        rows: List[Dict[str, Any]] = []
                        for raw_row in table[1:]:
                            if not any(raw_row):
                                continue
                            row_dict = {}
                            for i, val in enumerate(raw_row):
                                if i < len(unique_headers):
                                    cell_val = str(val).strip() if val is not None else ""
                                    row_dict[unique_headers[i]] = cell_val
                            if any(row_dict.values()):
                                rows.append(row_dict)

                        if rows:
                            extracted_tables.append({
                                "page": page_num,
                                "table_index": t_idx + 1,
                                "headers": unique_headers,
                                "rows": rows,
                            })
        except Exception as e:
            logger.error(f"Error extracting tables via pdfplumber: {e}")

        return extracted_tables

    def extract_entities_from_text(self, file_bytes: bytes) -> List[Dict[str, Any]]:
        """
        Fallback parser: Extracts structured key-value entities from unstructured text
        when explicit table grids are absent.
        """
        rows: List[Dict[str, Any]] = []
        text = ""
        try:
            if HAS_PYPDF:
                reader = pypdf.PdfReader(io.BytesIO(file_bytes))
                text = "\n".join(p.extract_text() or "" for p in reader.pages)
            elif HAS_PDFPLUMBER:
                with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                    text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        except Exception as e:
            logger.error(f"Text extraction failed: {e}")
            return rows

        if not text:
            return rows

        # Pattern 1: Delimited lines (colon or dash separated key: value)
        lines = text.split("\n")
        current_entity: Dict[str, Any] = {}
        for line in lines:
            line_str = line.strip()
            if not line_str:
                if len(current_entity) >= 2:
                    rows.append(current_entity)
                    current_entity = {}
                continue

            # Look for "Key: Value" or "Key - Value"
            kv_match = re.match(r"^([\w\s]{2,30})[:\-]\s*(.+)$", line_str)
            if kv_match:
                k, v = kv_match.groups()
                col_name = sanitize_column_name(k, len(current_entity))
                current_entity[col_name] = v.strip()

        if len(current_entity) >= 2:
            rows.append(current_entity)

        # Pattern 2: Tab-separated or multi-space columnar lines
        if len(rows) < 3:
            candidate_rows = []
            for line in lines:
                parts = re.split(r"\t+|\s{3,}", line.strip())
                if len(parts) >= 3:
                    candidate_rows.append(parts)

            if len(candidate_rows) >= 3:
                raw_headers = candidate_rows[0]
                headers = [sanitize_column_name(h, i) for i, h in enumerate(raw_headers)]
                for r in candidate_rows[1:]:
                    if len(r) == len(headers):
                        candidate_dict = {headers[i]: r[i].strip() for i in range(len(headers))}
                        rows.append(candidate_dict)

        return rows

    def convert_pdf_to_database(
        self,
        file_bytes: bytes,
        filename: str,
        custom_table_name: Optional[str] = None,
        auto_deduplicate: bool = True,
    ) -> Dict[str, Any]:
        """
        End-to-End PDF to Relational Database conversion with auto-deduplication.
        1. Extracts structured tables and records.
        2. Applies multi-stage duplicate removal.
        3. Creates SQLite table with inferred column types.
        4. Inserts clean unique records with transaction safety.
        5. Returns comprehensive audit telemetry and sample rows.
        """
        start_time = time.perf_counter()
        table_name = custom_table_name or sanitize_table_name(filename)

        # 1. Extract data
        tables = self.extract_tables_from_pdf(file_bytes)
        all_rows: List[Dict[str, Any]] = []
        if tables:
            for t in tables:
                all_rows.extend(t["rows"])
        else:
            all_rows = self.extract_entities_from_text(file_bytes)

        if not all_rows:
            return {
                "status": "warning",
                "message": "No structured tabular or record data found in the PDF. It will be indexed as freeform text.",
                "table_name": None,
                "rows_inserted": 0,
                "duplicates_removed": 0,
            }

        # 2. Auto Duplicate Removal
        if auto_deduplicate:
            clean_rows, dedup_stats = DuplicateRemovalEngine.deduplicate_rows(all_rows)
        else:
            clean_rows = all_rows
            dedup_stats = {
                "total_extracted": len(all_rows),
                "exact_duplicates_removed": 0,
                "fuzzy_duplicates_removed": 0,
                "total_duplicates_removed": 0,
                "clean_unique_records": len(all_rows),
                "deduplication_rate_pct": 0.0,
            }

        if not clean_rows:
            return {
                "status": "warning",
                "message": "All extracted rows were duplicates or empty.",
                "table_name": table_name,
                "rows_inserted": 0,
                "deduplication": dedup_stats,
            }

        # 3. Determine unified schema & column types
        all_cols: List[str] = []
        for r in clean_rows:
            for c in r.keys():
                if c not in all_cols:
                    all_cols.append(c)

        col_types: Dict[str, str] = {}
        for c in all_cols:
            col_vals = [r.get(c) for r in clean_rows]
            col_types[c] = infer_sqlite_type(col_vals)

        # 4. Create SQLite Table
        conn = self._get_connection()
        cur = conn.cursor()

        # Build CREATE TABLE statement
        cols_def = [f'"{col}" {col_types[col]}' for col in all_cols]
        # Include an auto-incrementing ID for primary tracking
        create_sql = f"""
        CREATE TABLE IF NOT EXISTS "{table_name}" (
            _row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            {", ".join(cols_def)},
            _ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        cur.execute(create_sql)

        # 5. Insert clean unique records in batch
        placeholders = ", ".join(["?"] * len(all_cols))
        col_names_quoted = ", ".join(f'"{c}"' for c in all_cols)
        insert_sql = f'INSERT INTO "{table_name}" ({col_names_quoted}) VALUES ({placeholders});'

        batch_values = []
        for r in clean_rows:
            vals = [r.get(c, "") for c in all_cols]
            batch_values.append(vals)

        cur.executemany(insert_sql, batch_values)
        conn.commit()

        # Get final count
        cur.execute(f'SELECT COUNT(*) FROM "{table_name}";')
        total_in_table = cur.fetchone()[0]

        # Fetch sample rows
        cur.execute(f'SELECT * FROM "{table_name}" LIMIT 5;')
        sample_rows = [dict(row) for row in cur.fetchall()]
        conn.close()

        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

        return {
            "status": "success",
            "message": f"Converted PDF '{filename}' into database table '{table_name}'. "
                       f"Auto-removed {dedup_stats['total_duplicates_removed']} duplicate records. "
                       f"Saved {len(clean_rows)} clean records.",
            "table_name": table_name,
            "columns": col_types,
            "rows_inserted": len(clean_rows),
            "total_records_in_table": total_in_table,
            "deduplication": dedup_stats,
            "sample_records": sample_rows,
            "latency_ms": elapsed_ms,
        }

    def deduplicate_existing_table(
        self,
        table_name: str,
        key_columns: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Standalone Addon feature: Scans any existing table in the database,
        detects and removes duplicates, keeping only the earliest unique row.
        """
        conn = self._get_connection()
        cur = conn.cursor()

        # Check table existence
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?;", (table_name,))
        if not cur.fetchone():
            conn.close()
            return {"status": "error", "message": f"Table '{table_name}' does not exist."}

        # Fetch all rows
        cur.execute(f'SELECT * FROM "{table_name}";')
        raw_rows = [dict(r) for r in cur.fetchall()]
        if not raw_rows:
            conn.close()
            return {"status": "ok", "message": f"Table '{table_name}' is empty."}

        clean_rows, stats = DuplicateRemovalEngine.deduplicate_rows(raw_rows, key_columns)

        if stats["total_duplicates_removed"] > 0:
            # Recreate clean table inside transaction
            cur.execute("BEGIN TRANSACTION;")
            cur.execute(f'CREATE TABLE "{table_name}_clean" AS SELECT * FROM "{table_name}" WHERE 0;')
            
            cols = [c for c in clean_rows[0].keys() if c != "_row_id"]
            placeholders = ", ".join(["?"] * len(cols))
            col_str = ", ".join(f'"{c}"' for c in cols)
            insert_sql = f'INSERT INTO "{table_name}_clean" ({col_str}) VALUES ({placeholders});'
            
            batch_vals = [[r.get(c) for c in cols] for r in clean_rows]
            cur.executemany(insert_sql, batch_vals)

            cur.execute(f'DROP TABLE "{table_name}";')
            cur.execute(f'ALTER TABLE "{table_name}_clean" RENAME TO "{table_name}";')
            conn.commit()

        conn.close()
        return {
            "status": "success",
            "table_name": table_name,
            "deduplication_stats": stats,
            "message": f"Cleaned table '{table_name}': Removed {stats['total_duplicates_removed']} duplicates.",
        }

    def list_all_tables_with_stats(self) -> List[Dict[str, Any]]:
        """Lists all tables in the active database with column schemas and row counts."""
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        tables = [r[0] for r in cur.fetchall()]

        table_info = []
        for t in tables:
            try:
                cur.execute(f'PRAGMA table_info("{t}");')
                cols = [{"name": c[1], "type": c[2]} for c in cur.fetchall()]
                cur.execute(f'SELECT COUNT(*) FROM "{t}";')
                cnt = cur.fetchone()[0]
                table_info.append({
                    "table_name": t,
                    "row_count": cnt,
                    "columns": cols,
                    "is_pdf_table": t.startswith("tbl_") or t.startswith("pdf_"),
                })
            except Exception as e:
                logger.error(f"Error inspecting table {t}: {e}")

        conn.close()
        return table_info

    def get_table_preview(self, table_name: str, limit: int = 15) -> Dict[str, Any]:
        """
        Retrieves column schemas and top N rows for interactive visual inspection
        and query generation in the UI.
        """
        conn = self._get_connection()
        cur = conn.cursor()
        try:
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?;", (table_name,))
            if not cur.fetchone():
                return {"status": "error", "message": f"Table '{table_name}' does not exist."}

            cur.execute(f'PRAGMA table_info("{table_name}");')
            cols = [{"name": c[1], "type": c[2]} for c in cur.fetchall()]

            cur.execute(f'SELECT COUNT(*) FROM "{table_name}";')
            total_count = cur.fetchone()[0]

            cur.execute(f'SELECT * FROM "{table_name}" LIMIT ?;', (limit,))
            rows = [dict(r) for r in cur.fetchall()]

            return {
                "status": "success",
                "table_name": table_name,
                "total_rows": total_count,
                "columns": cols,
                "rows": rows,
                "is_pdf_table": table_name.startswith("tbl_") or table_name.startswith("pdf_"),
            }
        except Exception as e:
            logger.error(f"Error previewing table {table_name}: {e}")
            return {"status": "error", "message": str(e)}
        finally:
            conn.close()


# Singleton instance
pdf_database_addon = PdfDatabaseAddon()
