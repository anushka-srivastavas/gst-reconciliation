import os
import tempfile
import streamlit as st
from src.load import load_data
from src.report import build_tables, export_report
from src.validate import run_validation
from src.db import save_to_db
from src.chat import ask

EXPECTED_ROWS = {"Purchase_Register": 81, "GSTR2B": 76, "Sales_Register": 40, "GSTR1": 38, "Supplier_Master": 10}

st.set_page_config(page_title="GST Reconciliation", layout="wide")
st.title("GST Reconciliation")
st.caption("Purchases (ITC) vs GSTR-2B, and Sales vs GSTR-1. Matching is done by fixed rules, not by AI.")

uploaded = st.file_uploader("Upload the input workbook (.xlsx)", type="xlsx")
use_sample = st.checkbox("Or use data/GST_input.xlsx", value=False)

path = None
if uploaded is not None:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
    tmp.write(uploaded.getvalue())
    tmp.close()
    path = tmp.name
elif use_sample and os.path.exists("data/GST_input.xlsx"):
    path = "data/GST_input.xlsx"

if path is None:
    st.info("Upload the workbook to start.")
    st.stop()

# ---- run the same code we tested in the terminal ----
purchase, gstr2b, sales, gstr1, suppliers = load_data(path)
tables = build_tables(path)
warnings = run_validation(purchase, gstr2b, suppliers)

# ---- 1. sheets loaded ----
st.subheader("1. Sheets loaded")
actual = {"Purchase_Register": len(purchase), "GSTR2B": len(gstr2b), "Sales_Register": len(sales),
          "GSTR1": len(gstr1), "Supplier_Master": len(suppliers)}
cols = st.columns(5)
for col, (name, n) in zip(cols, actual.items()):
    col.metric(name, n, delta="OK" if n == EXPECTED_ROWS[name] else f"expected {EXPECTED_ROWS[name]}",
               delta_color="normal" if n == EXPECTED_ROWS[name] else "inverse")

# ---- data warnings ----
st.subheader("Data warnings")
if len(warnings) == 0:
    st.success("No data warnings found.")
else:
    st.warning(f"{len(warnings)} data warning(s) found")
    st.dataframe(warnings, hide_index=True)

# ---- 2. headline numbers ----
st.subheader("2. Reconciliation result")
a, b = st.columns(2)
with a:
    st.markdown("**Purchases (ITC)**")
    m1, m2, m3 = st.columns(3)
    m1.metric("Purchase lines", len(purchase))
    m2.metric("ITC matched", len(tables["ITC_Matched"]))
    m3.metric("ITC exceptions", len(tables["ITC_Exceptions"]))
with b:
    st.markdown("**Sales**")
    m1, m2, m3 = st.columns(3)
    m1.metric("Sales lines", len(sales))
    m2.metric("Sales matched", len(tables["Sales_Matched"]))
    m3.metric("Sales exceptions", len(tables["Sales_Exceptions"]))
st.dataframe(tables["Summary"], hide_index=True)

# ---- 3. exceptions ----
st.subheader("3. Exceptions, with the rule that caused each one and the suggested action")
t1, t2, t3, t4 = st.tabs(["ITC exceptions", "Sales exceptions", "Duplicate review", "Matched rows"])
with t1:
    st.dataframe(tables["ITC_Exceptions"], hide_index=True)
with t2:
    st.dataframe(tables["Sales_Exceptions"], hide_index=True)
with t3:
    st.caption("Both copies are listed for a reviewer. Nothing is deleted.")
    st.dataframe(tables["Duplicate_Check"], hide_index=True)
with t4:
    st.markdown("**ITC matched**")
    st.dataframe(tables["ITC_Matched"], hide_index=True)
    st.markdown("**Sales matched**")
    st.dataframe(tables["Sales_Matched"], hide_index=True)

# ---- 4. download ----
out = export_report(path, "outputs/reconciliation_report.xlsx")
with open(out, "rb") as f:
    st.download_button("Download Excel report", f.read(), file_name="reconciliation_report.xlsx")

# ---- 5. AI chat (text-to-SQL + rules knowledge base) ----
db_path = save_to_db(tables, warnings)

st.subheader("4. Ask a question about this data")
st.caption("Numeric questions run a read-only SQL query against this file's results. "
           "Logic questions are answered from the project's rules and suggested actions.")

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

question = st.chat_input("e.g. Which supplier has the most exceptions?")
if question:
    with st.chat_message("user"):
        st.write(question)
    answer, sql = ask(question, db_path)
    with st.chat_message("assistant"):
        st.write(answer)
        if sql:
            st.caption(f"SQL used: `{sql}`")
    st.session_state.chat_history += [{"role": "user", "content": question},
                                       {"role": "assistant", "content": answer}]