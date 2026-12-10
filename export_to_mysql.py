"""
HelperHub SQLite to MySQL Database Exporter & Sync Tool
-------------------------------------------------------
Exports the live SQLite database into a MySQL script ready for MySQL Workbench,
or directly syncs tables and records to a running MySQL server.

Usage:
    python export_to_mysql.py                 # Generates helperhub_export.sql
    python export_to_mysql.py --help          # Shows all options
"""
import os
import sys
import sqlite3
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SQLITE_PATH = BASE_DIR / "helper.db"
DEFAULT_OUTPUT_SQL = BASE_DIR / "helperhub_export.sql"

TABLE_ORDER = [
    "users",
    "worker_profiles",
    "employer_profiles",
    "jobs",
    "applications",
    "documents",
    "verification_requests",
    "video_appointments",
    "messages",
    "notifications",
    "negotiations"
]

def escape_sql_value(val):
    if val is None:
        return "NULL"
    if isinstance(val, (int, float)):
        return str(val)
    # String escaping for MySQL
    s = str(val)
    s = s.replace("\\", "\\\\").replace("'", "\\'").replace("\r", "\\r").replace("\n", "\\n")
    return f"'{s}'"

def export_sqlite_to_mysql(sqlite_path=DEFAULT_SQLITE_PATH, output_sql=DEFAULT_OUTPUT_SQL):
    sqlite_path = Path(sqlite_path)
    if not sqlite_path.exists():
        print(f"[!] Error: SQLite database not found at {sqlite_path}")
        return False

    print(f"[*] Reading SQLite database from: {sqlite_path}")
    conn = sqlite3.connect(str(sqlite_path))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    lines = []
    lines.append("-- =====================================================================")
    lines.append(f"-- HelperHub Export from SQLite ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})")
    lines.append("-- Ready to execute in MySQL Workbench")
    lines.append("-- =====================================================================\n")
    lines.append("CREATE DATABASE IF NOT EXISTS `helperhub_db` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
    lines.append("USE `helperhub_db`;\n")
    lines.append("SET FOREIGN_KEY_CHECKS = 0;\n")

    # Read base schema from helperhub_mysql.sql if present, otherwise output drop and create
    base_schema_file = BASE_DIR / "helperhub_mysql.sql"
    if base_schema_file.exists():
        print("[*] Incorporating base schema from helperhub_mysql.sql...")
        schema_text = base_schema_file.read_text(encoding="utf-8")
        # Extract DDL up to SEED DATA
        if "-- SEED DATA" in schema_text:
            ddl_part = schema_text.split("-- SEED DATA")[0]
            lines.append(ddl_part)
        else:
            lines.append(schema_text)
    
    lines.append("\n-- =====================================================================")
    lines.append("-- LIVE DATA EXPORTED FROM SQLITE")
    lines.append("-- =====================================================================\n")

    for table in TABLE_ORDER:
        try:
            cursor.execute(f"SELECT * FROM {table}")
            rows = cursor.fetchall()
            if not rows:
                continue

            columns = [col[0] for col in cursor.description]
            col_list_str = ", ".join([f"`{c}`" for c in columns])

            lines.append(f"-- Table: {table} ({len(rows)} records)")
            lines.append(f"DELETE FROM `{table}`;")
            for row in rows:
                vals = [escape_sql_value(row[c]) for c in columns]
                val_list_str = ", ".join(vals)
                lines.append(f"INSERT INTO `{table}` ({col_list_str}) VALUES ({val_list_str});")
            lines.append("")
        except sqlite3.OperationalError as e:
            # Table might not exist yet in older databases
            pass

    lines.append("SET FOREIGN_KEY_CHECKS = 1;")
    lines.append("\n-- End of Export Script")

    output_path = Path(output_sql)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[+] Successfully exported MySQL script to: {output_path}")
    print("[+] You can now open this file in MySQL Workbench and click 'Execute'!")
    conn.close()
    return True

if __name__ == "__main__":
    export_sqlite_to_mysql()
