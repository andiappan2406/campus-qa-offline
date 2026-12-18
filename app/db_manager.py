"""
Versatile Multi-Dialect Database Manager for AMYPO Institute of Technology & Science.
Supports production Supabase PostgreSQL and seamless local SQLite fallback,
providing connection pooling, automatic parameter translation, table migration,
seed synchronization, dynamic query execution, and live health metrics.
"""

import os
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import quote_plus, urlparse

from app.router.schemas import (
    DatabaseConnectionConfig,
    DatabaseDialect,
    DatabaseHealthStatus,
    DynamicQueryPayload,
)

# Optional psycopg2 import for PostgreSQL / Supabase
try:
    import psycopg2
    from psycopg2 import pool
    from psycopg2.extras import RealDictCursor
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False


_BASE_DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
_DEFAULT_STUDENTS_DB = os.path.join(_BASE_DATA_DIR, "students.db")
_DEFAULT_COLLEGE_DB = os.path.join(_BASE_DATA_DIR, "college.db")

_env_fallback = os.getenv("FALLBACK_SQLITE_PATH", "")
if _env_fallback:
    if os.path.isabs(_env_fallback) and os.path.exists(_env_fallback):
        SQLITE_DEFAULT_PATH = _env_fallback
    elif os.path.exists(os.path.join(_BASE_DATA_DIR, os.path.basename(_env_fallback))):
        SQLITE_DEFAULT_PATH = os.path.join(_BASE_DATA_DIR, os.path.basename(_env_fallback))
    else:
        SQLITE_DEFAULT_PATH = os.path.abspath(_env_fallback)
else:
    SQLITE_DEFAULT_PATH = _DEFAULT_STUDENTS_DB if os.path.exists(_DEFAULT_STUDENTS_DB) else _DEFAULT_COLLEGE_DB

if not os.path.exists(SQLITE_DEFAULT_PATH) and os.path.exists(_DEFAULT_STUDENTS_DB):
    SQLITE_DEFAULT_PATH = _DEFAULT_STUDENTS_DB



def normalize_postgres_url(raw_url: str) -> str:
    """
    Sanitize and URL-encode credentials if special characters like '@' appear
    in the password component.
    """
    if not raw_url:
        return ""
    # Standardize scheme
    if raw_url.startswith("postgres://"):
        raw_url = "postgresql://" + raw_url[len("postgres://"):]

    # Check for unencoded '@' in password: e.g. postgresql://user:pass@word@host:port/db
    match = re.match(r"^(postgresql://)([^:]+):(.*)@([^@/]+(?::\d+)?)(/.*)?$", raw_url)
    if match:
        prefix, user, password, host, rest = match.groups()
        if "@" in password and not "%40" in password:
            encoded_password = quote_plus(password)
            return f"{prefix}{user}:{encoded_password}@{host}{rest or ''}"
    return raw_url


class DatabaseManager:
    """
    Unified database manager providing multi-dialect support (PostgreSQL/Supabase + SQLite),
    automatic placeholder adaptation, health monitoring, and schema auto-migration.
    """

    CORE_TABLES = [
        "students",
        "staff",
        "courses",
        "student_course_attendance",
        "exam_schedule",
        "company_openings",
        "student_skills",
        "student_placement_records",
        "student_evaluations",
        "job_postings",
    ]

    def __init__(self, database_url: Optional[str] = None, sqlite_path: Optional[str] = None):
        self.raw_db_url = ""
        self.db_url = normalize_postgres_url(self.raw_db_url)
        self.sqlite_path = sqlite_path or SQLITE_DEFAULT_PATH
        self.force_sqlite = True

        self.dialect: DatabaseDialect = DatabaseDialect.SQLITE
        self.is_connected: bool = False
        self.active_engine_name: str = "SQLite 3 (Local)"
        self.pool: Optional[Any] = None
        self._cached_health: Optional[DatabaseHealthStatus] = None
        self._last_health_time: float = 0.0
        self._health_ttl_seconds: float = 5.0
        self._query_cache: Dict[Tuple[str, Tuple, str], Tuple[float, Any]] = {}
        self._query_cache_ttl: float = 30.0

        self._initialize_connection()
        self._ensure_schema_and_seed()

    @property
    def active_dialect(self) -> str:
        return self.dialect.value if hasattr(self.dialect, "value") else str(self.dialect)

    def _initialize_connection(self):
        """Initialize connection pool for PostgreSQL or fall back to SQLite."""
        if not self.force_sqlite and self.db_url and HAS_PSYCOPG2:
            try:
                # Test connection directly
                test_conn = psycopg2.connect(self.db_url, connect_timeout=5)
                cur = test_conn.cursor()
                cur.execute("SELECT version();")
                version_str = cur.fetchone()[0]
                test_conn.close()

                # Initialize connection pool
                self.pool = psycopg2.pool.ThreadedConnectionPool(
                    minconn=1,
                    maxconn=10,
                    dsn=self.db_url,
                )
                self.dialect = DatabaseDialect.SUPABASE if "supabase" in self.db_url else DatabaseDialect.POSTGRESQL
                self.is_connected = True
                
                # Format engine name
                short_ver = version_str.split(",")[0] if "," in version_str else version_str.split()[0] + " " + version_str.split()[1]
                target_label = "Supabase Cloud" if "supabase" in self.db_url else "PostgreSQL"
                self.active_engine_name = f"{target_label} ({short_ver})"
                print(f"[DB Manager] Connected to {self.active_engine_name} successfully.")
                return
            except Exception as e:
                print(f"[DB Manager] Failed to connect to PostgreSQL ({e}). Falling back to SQLite.")
                self.pool = None

        # Fallback: SQLite
        self.dialect = DatabaseDialect.SQLITE
        self.active_engine_name = f"SQLite 3 ({os.path.basename(self.sqlite_path)})"
        self.is_connected = os.path.exists(self.sqlite_path)
        print(f"[DB Manager] Using {self.active_engine_name} at {self.sqlite_path}")

    def _get_pg_connection(self):
        """Obtain a PostgreSQL connection from the pool or directly."""
        if self.pool:
            return self.pool.getconn()
        return psycopg2.connect(self.db_url)

    def _put_pg_connection(self, conn):
        """Return a PostgreSQL connection to the pool."""
        if self.pool and conn:
            try:
                self.pool.putconn(conn)
            except Exception:
                try:
                    conn.close()
                except Exception:
                    pass
        elif conn:
            try:
                conn.close()
            except Exception:
                pass

    def get_sqlite_connection(self) -> sqlite3.Connection:
        """Create and return a configured SQLite connection with row factory."""
        conn = sqlite3.connect(self.sqlite_path)
        conn.row_factory = sqlite3.Row
        base_dir = os.path.dirname(self.sqlite_path)
        college_path = os.path.join(base_dir, "college.db")
        if os.path.exists(college_path) and os.path.abspath(college_path) != os.path.abspath(self.sqlite_path):
            try:
                conn.execute(f"ATTACH DATABASE '{college_path}' AS college;")
            except Exception:
                pass
        return conn

    def adapt_query(self, query: str) -> str:
        """
        Adapt parameter placeholders:
        Converts '?' to '%s' when targeting PostgreSQL, while escaping literal '%'
        characters so psycopg2 does not confuse them with Python format specifiers.
        """
        if self.dialect in (DatabaseDialect.POSTGRESQL, DatabaseDialect.SUPABASE):
            # Replace ? with %s
            adapted = query.replace("?", "%s")
            # Escape literal % that is not %s and not already %%
            return re.sub(r"%(?!s|%)", "%%", adapted)
        return query

    def execute_query(
        self,
        query: str,
        params: Union[Tuple, List] = (),
        fetch: str = "all",
    ) -> Any:
        """
        Execute a query across the active dialect with automatic parameter adaptation,
        short-TTL read caching for SELECTs, and dictionary-friendly row conversion.
        fetch: 'all', 'one', or 'none' (for INSERT/UPDATE/DELETE).
        """
        is_read = fetch in ("all", "one") and bool(re.match(r"^\s*SELECT\b", query, re.IGNORECASE))
        cache_key = (query.strip(), tuple(params) if isinstance(params, (list, tuple)) else (params,), fetch)
        if is_read:
            cached = self._query_cache.get(cache_key)
            if cached and (time.time() - cached[0]) < self._query_cache_ttl:
                return cached[1]
        else:
            # Invalidate read cache on any mutating query
            self._query_cache.clear()

        adapted_sql = self.adapt_query(query)

        def _store_and_return(res: Any) -> Any:
            if is_read:
                if len(self._query_cache) >= 256:
                    self._query_cache.clear()
                self._query_cache[cache_key] = (time.time(), res)
            return res

        # ── PostgreSQL / Supabase Path ──────────────────────────────────────────
        if self.dialect in (DatabaseDialect.POSTGRESQL, DatabaseDialect.SUPABASE) and HAS_PSYCOPG2:
            conn = None
            try:
                conn = self._get_pg_connection()
                cur = conn.cursor(cursor_factory=RealDictCursor)
                cur.execute(adapted_sql, params)

                if fetch == "all":
                    rows = cur.fetchall()
                    result = [dict(r) for r in rows]
                elif fetch == "one":
                    row = cur.fetchone()
                    result = dict(row) if row else None
                else:
                    conn.commit()
                    result = cur.rowcount

                cur.close()
                self._put_pg_connection(conn)

                # Fallback to local SQLite if PG returned empty for large offline datasets
                is_empty_or_zero = (
                    result is None
                    or result == []
                    or result == {}
                    or (isinstance(result, dict) and list(result.values()) == [0])
                    or (isinstance(result, list) and len(result) == 1 and isinstance(result[0], dict) and list(result[0].values()) == [0])
                )
                if is_empty_or_zero and any(t in query.lower() for t in ("student_placement_records", "student_evaluations", "job_postings")):
                    conn_sq = self.get_sqlite_connection()
                    c_sq = conn_sq.cursor()
                    sqlite_sql = query.replace("%s", "?")
                    c_sq.execute(sqlite_sql, params)
                    if fetch == "all":
                        rows = c_sq.fetchall()
                        result = [dict(r) for r in rows]
                    elif fetch == "one":
                        row = c_sq.fetchone()
                        result = dict(row) if row else None
                    conn_sq.close()

                return _store_and_return(result)
            except Exception as pg_err:
                print(f"[DB Manager] PG Query error: {pg_err}. Attempting SQLite fallback.")
                if conn:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                    self._put_pg_connection(conn)
                # Fall through to SQLite fallback on query error

        # ── SQLite Fallback Path ──────────────────────────────────────────────
        conn = self.get_sqlite_connection()
        c = conn.cursor()
        # Ensure ? placeholders for SQLite
        sqlite_sql = query.replace("%s", "?")
        try:
            c.execute(sqlite_sql, params)
            if fetch == "all":
                rows = c.fetchall()
                result = [dict(r) for r in rows]
            elif fetch == "one":
                row = c.fetchone()
                result = dict(row) if row else None
            else:
                conn.commit()
                result = c.rowcount
            conn.close()
            return _store_and_return(result)
        except Exception as sq_err:
            print(f"[DB Manager] SQLite Query error: {sq_err}")
            conn.close()
            raise sq_err

    # ══════════════════════════════════════════════════════════════════════════
    # Schema Provisioning & Auto-Sync
    # ══════════════════════════════════════════════════════════════════════════

    def _ensure_schema_and_seed(self):
        """Provision schema on cloud PostgreSQL if missing, and sync seed data."""
        if self.dialect in (DatabaseDialect.POSTGRESQL, DatabaseDialect.SUPABASE) and HAS_PSYCOPG2:
            try:
                self.create_tables_postgres()
                self.sync_seed_data_to_postgres()
            except Exception as e:
                print(f"[DB Manager] Error during PostgreSQL schema ensure/seed: {e}")

    def create_tables_postgres(self):
        """Create standard institutional and placement tables in PostgreSQL if not present."""
        tables_ddl = [
            """
            CREATE TABLE IF NOT EXISTS students (
                student_id VARCHAR(50) PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                department VARCHAR(255) NOT NULL,
                semester INT NOT NULL,
                section VARCHAR(50) NOT NULL,
                attendance_percentage REAL NOT NULL,
                gpa REAL NOT NULL,
                fees_status TEXT NOT NULL,
                pending_dues INT NOT NULL,
                email VARCHAR(255) NOT NULL,
                mentor VARCHAR(255) NOT NULL,
                hostel_details TEXT NOT NULL
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS staff (
                staff_id VARCHAR(50) PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                department VARCHAR(255) NOT NULL,
                role VARCHAR(255) NOT NULL,
                email VARCHAR(255) NOT NULL,
                office VARCHAR(255) NOT NULL,
                specialization VARCHAR(255) NOT NULL
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS courses (
                course_code VARCHAR(50) PRIMARY KEY,
                course_name VARCHAR(255) NOT NULL,
                department VARCHAR(255) NOT NULL,
                semester INT NOT NULL,
                credits INT NOT NULL,
                instructor VARCHAR(255) NOT NULL
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS student_course_attendance (
                student_id VARCHAR(50) NOT NULL,
                course_code VARCHAR(50) NOT NULL,
                course_name VARCHAR(255) NOT NULL,
                attendance_percentage REAL NOT NULL,
                classes_attended INT NOT NULL,
                total_classes INT NOT NULL,
                status VARCHAR(50) NOT NULL,
                PRIMARY KEY (student_id, course_code)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS exam_schedule (
                course_code VARCHAR(50) NOT NULL,
                course_name VARCHAR(255) NOT NULL,
                exam_date VARCHAR(50) NOT NULL,
                exam_time VARCHAR(50) NOT NULL,
                venue VARCHAR(100) NOT NULL,
                session VARCHAR(50) NOT NULL,
                PRIMARY KEY (course_code, exam_date)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS company_openings (
                opening_id VARCHAR(50) PRIMARY KEY,
                company_name VARCHAR(255) NOT NULL,
                role_title VARCHAR(255) NOT NULL,
                required_skills TEXT NOT NULL,
                preferred_skills TEXT NOT NULL,
                min_cgpa REAL NOT NULL,
                min_attendance REAL NOT NULL,
                eligible_departments TEXT NOT NULL,
                ctc VARCHAR(100) NOT NULL,
                location VARCHAR(255) NOT NULL,
                positions_open INT NOT NULL,
                deadline VARCHAR(50) NOT NULL,
                description TEXT NOT NULL
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS student_skills (
                student_id VARCHAR(50) PRIMARY KEY,
                primary_skills TEXT NOT NULL,
                secondary_skills TEXT NOT NULL,
                certifications TEXT NOT NULL,
                projects TEXT NOT NULL,
                preferred_role VARCHAR(255) NOT NULL,
                placement_status VARCHAR(100) NOT NULL
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS student_placement_records (
                student_id INT PRIMARY KEY,
                age INT,
                gender VARCHAR(20),
                cgpa REAL,
                branch VARCHAR(100),
                college_tier VARCHAR(50),
                internships_count INT,
                projects_count INT,
                certifications_count INT,
                coding_skill_score REAL,
                aptitude_score REAL,
                communication_skill_score REAL,
                logical_reasoning_score REAL,
                hackathons_participated INT,
                github_repos INT,
                linkedin_connections INT,
                mock_interview_score REAL,
                attendance_percentage REAL,
                backlogs INT,
                extracurricular_score REAL,
                leadership_score REAL,
                volunteer_experience VARCHAR(10),
                sleep_hours REAL,
                study_hours_per_day REAL,
                placement_status VARCHAR(50),
                salary_package_lpa REAL
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS student_evaluations (
                student_id INT,
                age INT,
                gender VARCHAR(20),
                degree VARCHAR(50),
                branch VARCHAR(100),
                cgpa REAL,
                internships INT,
                projects INT,
                coding_skills REAL,
                communication_skills REAL,
                aptitude_test_score REAL,
                soft_skills_rating REAL,
                certifications INT,
                backlogs INT,
                placement_status VARCHAR(50),
                dataset_split VARCHAR(20),
                PRIMARY KEY (student_id, dataset_split)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS job_postings (
                id SERIAL PRIMARY KEY,
                job_title VARCHAR(255),
                company VARCHAR(255),
                job_location VARCHAR(255),
                job_link TEXT,
                first_seen VARCHAR(50),
                search_city VARCHAR(100),
                search_country VARCHAR(100),
                job_level VARCHAR(100),
                job_type VARCHAR(100),
                job_summary TEXT,
                job_skills TEXT
            );
            """,
        ]

        conn = self._get_pg_connection()
        cur = conn.cursor()
        for ddl in tables_ddl:
            cur.execute(ddl)
        conn.commit()
        cur.close()
        self._put_pg_connection(conn)
        print("[DB Manager] PostgreSQL institutional schema verified.")

    def sync_seed_data_to_postgres(self):
        """
        If PostgreSQL tables are empty, copy all records from local SQLite data/students.db
        into PostgreSQL to guarantee full data availability.
        """
        if not os.path.exists(self.sqlite_path):
            return

        sq_conn = sqlite3.connect(self.sqlite_path)
        sq_cur = sq_conn.cursor()

        pg_conn = self._get_pg_connection()
        pg_cur = pg_conn.cursor()

        SEED_SYNC_TABLES = [
            "students",
            "staff",
            "courses",
            "student_course_attendance",
            "exam_schedule",
            "company_openings",
            "student_skills",
        ]

        for table in SEED_SYNC_TABLES:
            try:
                pg_cur.execute(f"SELECT COUNT(*) FROM {table}")
                count = pg_cur.fetchone()[0]
                if count == 0:
                    sq_cur.execute(f"SELECT * FROM {table}")
                    rows = sq_cur.fetchall()
                    if rows:
                        col_names = [desc[0] for desc in sq_cur.description]
                        cols_joined = ", ".join(col_names)
                        placeholders = ", ".join(["%s"] * len(col_names))
                        insert_sql = f"INSERT INTO {table} ({cols_joined}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
                        
                        for row in rows:
                            pg_cur.execute(insert_sql, list(row))
                        pg_conn.commit()
                        print(f"[DB Manager] Synced {len(rows)} rows for '{table}' to PostgreSQL.")
            except Exception as sync_err:
                pg_conn.rollback()
                print(f"[DB Manager] Sync note for '{table}': {sync_err}")

        sq_conn.close()
        pg_cur.close()
        self._put_pg_connection(pg_conn)

    # ══════════════════════════════════════════════════════════════════════════
    # Health & Status Inspection
    # ══════════════════════════════════════════════════════════════════════════

    def get_health_status(self, force_refresh: bool = False) -> DatabaseHealthStatus:
        """
        Probe the active database, calculate real latency, and count table records.
        Optimized with 5-second TTL cache and single-roundtrip multi-table scalar aggregation.
        """
        now = time.time()
        if not force_refresh and self._cached_health and (now - self._last_health_time < self._health_ttl_seconds):
            return self._cached_health

        start_time = time.time()
        connected = False
        table_counts: Dict[str, int] = {}
        total_records = 0
        active_tables = []
        latency_ms = -1.0

        # Attempt high-performance single batch scalar subquery
        batch_subqueries = [f"(SELECT COUNT(*) FROM {tbl}) AS {tbl}" for tbl in self.CORE_TABLES]
        batch_sql = f"SELECT {', '.join(batch_subqueries)}"

        try:
            batch_result = self.execute_query(batch_sql, fetch="one")
            latency_ms = round((time.time() - start_time) * 1000, 2)
            connected = True
            if batch_result and isinstance(batch_result, dict):
                for tbl, cnt in batch_result.items():
                    c_int = int(cnt or 0)
                    table_counts[tbl] = c_int
                    total_records += c_int
                    active_tables.append(tbl)
            elif batch_result and isinstance(batch_result, (list, tuple)):
                for idx, tbl in enumerate(self.CORE_TABLES):
                    c_int = int(batch_result[idx] or 0) if idx < len(batch_result) else 0
                    table_counts[tbl] = c_int
                    total_records += c_int
                    active_tables.append(tbl)
        except Exception:
            # Fallback to individual table probes if batch syntax fails on custom dialect
            try:
                self.execute_query("SELECT 1 AS ping", fetch="one")
                latency_ms = round((time.time() - start_time) * 1000, 2)
                connected = True
            except Exception:
                latency_ms = -1.0
                connected = False

            for tbl in self.CORE_TABLES:
                try:
                    res = self.execute_query(f"SELECT COUNT(*) as cnt FROM {tbl}", fetch="one")
                    count = res.get("cnt", 0) if isinstance(res, dict) else (res[0] if res else 0)
                    table_counts[tbl] = count
                    total_records += count
                    active_tables.append(tbl)
                except Exception:
                    pass

        # Identify host
        host_display = None
        db_name = "college.db"
        is_cloud = self.dialect in (DatabaseDialect.POSTGRESQL, DatabaseDialect.SUPABASE)

        if is_cloud and self.db_url:
            parsed = urlparse(self.db_url)
            host_display = parsed.hostname
            db_name = parsed.path.lstrip("/") or "postgres"
        else:
            host_display = "local_filesystem"
            db_name = os.path.basename(self.sqlite_path)

        status = DatabaseHealthStatus(
            connected=connected,
            engine=self.active_engine_name,
            dialect=self.dialect,
            database_name=db_name,
            host=host_display,
            latency_ms=latency_ms,
            active_tables=active_tables,
            total_records=total_records,
            is_cloud_hosted=is_cloud,
            last_sync_timestamp=time.time(),
        )

        self._cached_health = status
        self._last_health_time = now
        return status

    # ══════════════════════════════════════════════════════════════════════════
    # Dynamic Query Execution
    # ══════════════════════════════════════════════════════════════════════════

    def query_dynamic(self, payload: DynamicQueryPayload) -> Dict[str, Any]:
        """
        Execute a flexible, validated dynamic query across the active database.
        """
        safe_table = re.sub(r"[^a-zA-Z0-9_]", "", payload.table)
        if safe_table not in self.CORE_TABLES and not safe_table.startswith("view_"):
            raise ValueError(f"Table '{safe_table}' is not permitted for dynamic queries.")

        # Build column list safely
        safe_cols = []
        for c in payload.columns:
            if c == "*":
                safe_cols.append("*")
            else:
                safe_cols.append(re.sub(r"[^a-zA-Z0-9_]", "", c))
        cols_sql = ", ".join(safe_cols) if safe_cols else "*"

        # Build WHERE clause
        where_clauses = []
        params = []
        for k, v in payload.filters.items():
            col = re.sub(r"[^a-zA-Z0-9_]", "", k)
            where_clauses.append(f"{col} = ?")
            params.append(v)
        where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        # Order by
        order_sql = ""
        if payload.order_by:
            clean_order = re.sub(r"[^a-zA-Z0-9_ ]", "", payload.order_by)
            order_sql = f" ORDER BY {clean_order}"

        # Pagination
        limit = min(max(1, payload.limit or 100), 500)
        offset = max(0, payload.offset or 0)
        limit_sql = f" LIMIT {limit} OFFSET {offset}"

        query = f"SELECT {cols_sql} FROM {safe_table}{where_sql}{order_sql}{limit_sql}"
        rows = self.execute_query(query, tuple(params), fetch="all")
        return {
            "table": safe_table,
            "count": len(rows),
            "rows": rows,
            "dialect": self.dialect.value,
            "engine": self.active_engine_name,
        }


# Global Singleton Database Manager Instance
db_manager = DatabaseManager()
