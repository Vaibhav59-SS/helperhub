"""
HelperHub Database Viewer & Inspector Tool
Quickly inspect all tables, schemas, and records inside helper.db.

Usage:
    python view_helper_db.py            # Show all tables and rows
    python view_helper_db.py users      # Show only the users table
    python view_helper_db.py jobs       # Show only the jobs table
"""
import sys
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "helper.db"

def view_db(target_table=None):
    if not DB_PATH.exists():
        print(f"[!] Database file not found at: {DB_PATH}")
        return

    print("=" * 70)
    print(f"DATABASE: {DB_PATH.name} ({DB_PATH.stat().st_size} bytes)")
    print("=" * 70)

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name ASC")
    tables = [r[0] for r in cur.fetchall()]

    if target_table:
        if target_table not in tables:
            print(f"[!] Table '{target_table}' not found. Available tables: {', '.join(tables)}")
            conn.close()
            return
        tables = [target_table]

    for table in tables:
        cur.execute(f"SELECT * FROM `{table}`")
        rows = cur.fetchall()
        print(f"\nTABLE: [{table}] - Total Rows: {len(rows)}")
        print("-" * 70)
        if not rows:
            print("  (Empty table)")
            continue

        cols = [c[0] for c in cur.description]
        col_widths = {c: min(max(len(c), max(len(str(r[c] or "")) for r in rows)), 35) for c in cols}

        # Print Header
        header = " | ".join(c.ljust(col_widths[c]) for c in cols)
        sep = "-+-".join("-" * col_widths[c] for c in cols)
        print(header)
        print(sep)

        # Print Rows (up to first 25)
        for row in rows[:25]:
            vals = []
            for c in cols:
                v = str(row[c] or "").replace("\n", " ").replace("\r", "")
                if len(v) > col_widths[c]:
                    v = v[: col_widths[c] - 3] + "..."
                vals.append(v.ljust(col_widths[c]))
            print(" | ".join(vals))

        if len(rows) > 25:
            print(f"  ... and {len(rows) - 25} more rows.")

    conn.close()
    print("\n" + "=" * 70)

if __name__ == "__main__":
    table_arg = sys.argv[1] if len(sys.argv) > 1 else None
    view_db(table_arg)
