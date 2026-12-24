
import sqlite3
import csv
from pathlib import Path
from supabase import create_client

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "techsphere.db"
CSV_PATH = BASE_DIR / "data" / "records.csv"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS records (
                record_id TEXT PRIMARY KEY,
                record_type TEXT NOT NULL,
                content TEXT NOT NULL,
                related_ids TEXT,
                version INTEGER DEFAULT 1
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                project_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_name TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS test_executions (
                execution_id INTEGER PRIMARY KEY AUTOINCREMENT,
                test_case_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('PASS', 'FAIL')),
                actual_result TEXT NOT NULL,
                executed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

    print("Knowledge database initialized!")


def import_csv():
    if not CSV_PATH.exists():
        print(f"CSV file not found: {CSV_PATH}")
        return

    with open(
        CSV_PATH,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        required = {
            "record_id", "record_type",
            "content", "related_ids", "version"
        }

        if not required.issubset(reader.fieldnames or []):
            print("CSV headers do not match the required schema.")
            return

        rows = []

        for row in reader:
            rows.append((
                row["record_id"],
                row["record_type"],
                row["content"],
                row["related_ids"],
                int(row["version"] or 1)
            ))

    with get_connection() as conn:
        conn.executemany("""
            INSERT OR REPLACE INTO records
            (record_id, record_type, content, related_ids, version)
            VALUES (?, ?, ?, ?, ?)
        """, rows)

    print(f"Imported {len(rows)} records successfully!")


def search_records(keyword):
    with get_connection() as conn:
        results = conn.execute("""
            SELECT record_id, record_type, content,
                   related_ids, version
            FROM records
            WHERE content LIKE ?
            ORDER BY record_id
        """, (f"%{keyword}%",)).fetchall()

    return results


def get_all_records():
    with get_connection() as conn:
        return conn.execute("""
            SELECT * FROM records ORDER BY record_id
        """).fetchall()


def save_project(project_name, description=""):
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO projects (project_name, description)
            VALUES (?, ?)
            """,
            (project_name, description)
        )
        return cursor.lastrowid


def get_all_projects():
    with get_connection() as conn:
        return conn.execute("""
            SELECT project_id, project_name, description,
                   created_at, updated_at
            FROM projects
            ORDER BY created_at DESC
        """).fetchall()


def get_project(project_id):
    with get_connection() as conn:
        return conn.execute("""
            SELECT project_id, project_name, description,
                   created_at, updated_at
            FROM projects
            WHERE project_id = ?
        """, (project_id,)).fetchone()


# TEST EXECUTION RECORDING

def save_test_execution(test_case_id, status, actual_result):
    test_case_id = str(test_case_id).strip()
    status = str(status).strip().upper()
    actual_result = str(actual_result).strip()

    if not test_case_id:
        raise ValueError("Test case ID cannot be empty.")

    if status not in ("PASS", "FAIL"):
        raise ValueError("Status must be PASS or FAIL.")

    if not actual_result:
        raise ValueError("Actual result cannot be empty.")

    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO test_executions
            (test_case_id, status, actual_result)
            VALUES (?, ?, ?)
        """, (test_case_id, status, actual_result))

        return cursor.lastrowid


def get_test_executions(test_case_id=None):
    with get_connection() as conn:

        if test_case_id:
            return conn.execute("""
                SELECT execution_id, test_case_id, status,
                       actual_result, executed_at
                FROM test_executions
                WHERE test_case_id = ?
                ORDER BY executed_at DESC
            """, (str(test_case_id).strip(),)).fetchall()

        return conn.execute("""
            SELECT execution_id, test_case_id, status,
                   actual_result, executed_at
            FROM test_executions
            ORDER BY executed_at DESC
        """).fetchall()


def sync_records_to_supabase(supabase):
    records = get_all_records()

    if not records:
        print("No records found in SQLite.")
        return

    data = []

    for record in records:
        data.append({
            "record_id": record[0],
            "record_type": record[1],
            "content": record[2],
            "related_ids": record[3],
            "version": record[4],
            "project_id": None
        })

    response = supabase.table("records").upsert(
        data,
        on_conflict="record_id"
    ).execute()

    print(f"Synced {len(response.data)} records to Supabase.")


if __name__ == "__main__":
    initialize_database()
    import_csv()

    print("\nDATABASE RECORDS:")
    for record in get_all_records():
        print(record)
