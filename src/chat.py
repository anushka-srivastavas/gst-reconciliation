import os
import json
import sqlite3
from src.db import schema_text, run_readonly_query
from src.rules_kb import retrieve

SQL_SYSTEM_PROMPT = """You turn a question about GST reconciliation data into ONE read-only SQLite
SELECT query.

Tables you may query:
{schema}

Rules:
- Default to writing SQL. Any question involving a count, a list, a filter, a sum, a specific
  supplier/invoice, or "which/how many/what is the total" needs a SQL query.
- Only skip SQL (output exactly NO_QUERY_NEEDED, nothing else) for questions that are PURELY about
  rules or logic and name no specific numbers or filters.
- Output ONLY the SQL query when you write one - no markdown fences, no explanation, no extra text.
- Exactly one SELECT statement. Never INSERT/UPDATE/DELETE/DROP/ALTER/CREATE.
"""

ANSWER_SYSTEM_PROMPT = """You answer a question about a GST reconciliation project using THREE sources:
(1) rows from a SQL query attempt against this file's results (may be empty or wrong - don't trust it
blindly if source 2 contradicts it),
(2) the FULL actual contents of the exception tables for this file (this is ground truth - always
correct, use this to verify or find the answer even if source 1 is empty or wrong),
(3) excerpts from the project's rules and suggested-actions documentation (for logic/reasoning).
Always compute the final answer from source 2 if source 1 doesn't have what's needed - source 2 is
the real data and is never wrong. Never invent numbers. Keep the answer short and in plain English."""

def _llm_chat(system, user_content, max_tokens=800):
    from groq import Groq
    client = Groq()
    resp = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        max_tokens=max_tokens,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user_content}],
    )
    return resp.choices[0].message.content.strip()

def question_to_sql(question, db_path):
    sql = _llm_chat(SQL_SYSTEM_PROMPT.format(schema=schema_text(db_path)), question, max_tokens=600)
    if sql.startswith("```"):
        sql = sql.strip("`").replace("sql\n", "", 1).strip()
    if not sql.strip():
        return "NO_QUERY_NEEDED"
    return sql

def full_tables_snapshot(db_path, limit_per_table=150):
    tables = ["itc_exceptions", "sales_exceptions", "itc_matched", "sales_matched",
              "duplicates", "data_warnings", "summary"]
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    snapshot = {}
    try:
        for t in tables:
            try:
                rows = conn.execute(f"SELECT * FROM {t} LIMIT {limit_per_table}").fetchall()
                cols = [d[0] for d in conn.execute(f"SELECT * FROM {t} LIMIT 1").description]
                snapshot[t] = [dict(zip(cols, r)) for r in rows]
            except Exception:
                snapshot[t] = []
    finally:
        conn.close()
    return snapshot

def ask(question, db_path="outputs/reconciliation.db"):
    if not os.getenv("GROQ_API_KEY"):
        return "AI chat is not configured: set the GROQ_API_KEY environment variable.", None
    sql_used = None
    rows_json = "[]"
    try:
        sql = question_to_sql(question, db_path)
        if sql.strip() != "NO_QUERY_NEEDED":
            result_df = run_readonly_query(sql, db_path)
            rows_json = json.dumps(result_df.head(50).to_dict(orient="records"), default=str)
            sql_used = sql
    except Exception:
        pass

    snapshot = full_tables_snapshot(db_path)
    kb_chunks = retrieve(question, k=3)
    user_content = (
        f"Question: {question}\n\n"
        f"Source 1 - SQL query attempt result: {rows_json}\n\n"
        f"Source 2 - Full ground-truth tables for this file: {json.dumps(snapshot, default=str)}\n\n"
        f"Source 3 - Rules/actions documentation: {json.dumps(kb_chunks)}"
    )
    answer = _llm_chat(ANSWER_SYSTEM_PROMPT, user_content)
    return answer, sql_used
