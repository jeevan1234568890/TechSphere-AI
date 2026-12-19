
import sqlite3
import csv
from pathlib import Path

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
    print("Knowledge database initialized!")


def import_csv():
    if not CSV_PATH.exists():
        print(f"CSV file not found: {CSV_PATH}")
        return

    with open(CSV_PATH, "r", encoding="utf-8-sig",
              newline="") as file:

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


if __name__ == "__main__":
    initialize_database()
    import_csv()

    print("\nDATABASE RECORDS:")
    for record in get_all_records():
        print(record)
