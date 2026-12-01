import os
import json
from src.db import schema_text, run_readonly_query
from src.rules_kb import retrieve

SQL_SYSTEM_PROMPT = """You turn a question about GST reconciliation data into ONE read-only SQLite
SELECT query.

Tables you may query:
{schema}

Rules:
- Default to writing SQL. Any question involving a count, a list, a filter (like "above ₹50,000"),
  a sum, a specific supplier/invoice, or "which/how many/what is the total" needs a SQL query.
- Only skip SQL (output exactly NO_QUERY_NEEDED, nothing else) for questions that are PURELY about
  rules or logic and name no specific numbers or filters — e.g. "why does a date mismatch happen",
  "what should I do about a missing invoice".
- When in doubt, write SQL rather than skipping it.
- Output ONLY the SQL query when you write one — no markdown fences, no explanation, no extra text.
- Exactly one SELECT statement. Never INSERT/UPDATE/DELETE/DROP/ALTER/CREATE.

Example: "Which suppliers have Missing in 2B invoices above 50000?" → write SQL using
WHERE Reconciliation_Status = 'Missing in 2B' AND Books_Taxable > 50000, not NO_QUERY_NEEDED.
"""

ANSWER_SYSTEM_PROMPT = """You answer a user's question about a GST reconciliation project using two
sources given to you: (1) rows from a SQL query against this file's actual reconciliation results,
and (2) excerpts from the project's rules and suggested-actions documentation. Use only these sources
— never invent numbers or rules. If a source is empty or missing, say so, don't guess. Reconciliation
decisions (matched/exception) were made by fixed rules, not by you; you only report and explain them.
Keep the answer short and in plain English."""

def _llm_chat(system, user_content, max_tokens=500):
    from groq import Groq
    client = Groq()  # reads GROQ_API_KEY from the environment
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
    except ValueError:
        pass
    except Exception:
        pass
    kb_chunks = retrieve(question, k=3)
    user_content = (
        f"Question: {question}\n\n"
        f"SQL result rows (data source): {rows_json}\n\n"
        f"Rules/actions documentation excerpts (logic source): {json.dumps(kb_chunks)}"
    )
    answer = _llm_chat(ANSWER_SYSTEM_PROMPT, user_content)
    return answer, sql_used