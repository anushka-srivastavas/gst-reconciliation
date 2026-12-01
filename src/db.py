import sqlite3
import re
import pandas as pd

DB_PATH = "outputs/reconciliation.db"

ALLOWED_TABLES = {"itc_matched", "itc_exceptions", "sales_matched",
                   "sales_exceptions", "duplicates", "data_warnings", "summary"}

def save_to_db(tables, warnings, db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    tables["ITC_Matched"].to_sql("itc_matched", conn, if_exists="replace", index=False)
    tables["ITC_Exceptions"].to_sql("itc_exceptions", conn, if_exists="replace", index=False)
    tables["Sales_Matched"].to_sql("sales_matched", conn, if_exists="replace", index=False)
    tables["Sales_Exceptions"].to_sql("sales_exceptions", conn, if_exists="replace", index=False)
    tables["Duplicate_Check"].to_sql("duplicates", conn, if_exists="replace", index=False)
    tables["Summary"].to_sql("summary", conn, if_exists="replace", index=False)
    warnings.to_sql("data_warnings", conn, if_exists="replace", index=False)
    conn.commit()
    conn.close()
    return db_path

def schema_text(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    lines = []
    for t in sorted(ALLOWED_TABLES):
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})")]
        lines.append(f"{t}({', '.join(cols)})")
    conn.close()
    return "\n".join(lines)

def run_readonly_query(sql, db_path=DB_PATH, row_limit=200):
    s = sql.strip().strip("`").strip()
    if s.lower().startswith("sql"):
        s = s[3:].strip()
    s = s.rstrip(";")
    if ";" in s:
        raise ValueError("Only a single statement is allowed.")
    low = s.lower().lstrip()
    if not (low.startswith("select") or low.startswith("with")):
        raise ValueError("Only SELECT queries are allowed.")
    forbidden = ("insert", "update", "delete", "drop", "alter", "create", "attach", "pragma", "replace")
    if any(f" {w} " in f" {low} " or low.startswith(w) for w in forbidden):
        raise ValueError("Only read-only SELECT queries are allowed.")
    referenced = set(re.findall(r"\bfrom\s+(\w+)|\bjoin\s+(\w+)", low))
    referenced = {t for pair in referenced for t in pair if t}
    if not referenced:
        raise ValueError("Could not determine which table is being queried.")
    if not referenced.issubset(ALLOWED_TABLES):
        raise ValueError(f"Query touches a table that isn't allowed: {referenced - ALLOWED_TABLES}")
    if " limit " not in f" {low} ":
        s += f" LIMIT {row_limit}"
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        df = pd.read_sql_query(s, conn)
    finally:
        conn.close()
    return df