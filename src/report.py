import os
import pandas as pd
from src.match import run_matching, VALUE_MISMATCH

# Suggested actions, copied word for word from the mentor's reconciliation report
PURCHASE_ACTIONS = {
    "Missing in 2B": "Obtain supplier filing/2B update; hold ITC until eligible and reflected.",
    "Missing in Purchase Register": "Verify whether 2B contains an unrecorded invoice; book only after document validation.",
    "Date mismatch": "Validate invoice date and reporting period; check amendment/period cut-off.",
    VALUE_MISMATCH: "Compare invoice/tax values with original tax invoice and supplier amendment; correct books or follow up.",
}
SALES_ACTIONS = {
    "Missing in GSTR-1": "Check invoice omitted from GSTR-1 and assess amendment/next-period reporting.",
    "Missing in Sales Register": "Validate additional GSTR-1 document and book it if genuine.",
    VALUE_MISMATCH: "Reconcile invoice/tax amounts and amend books or return data as appropriate.",
}


def tidy_purchases(p):
    """The merged table has messy columns (Invoice_No_books, Invoice_No_2b...). Keep the useful ones."""
    return pd.DataFrame({
        "Supplier_GSTIN": p["Supplier_GSTIN_books"].fillna(p["Supplier_GSTIN_2b"]),
        "Invoice_No": p["Invoice_No_books"].fillna(p["Invoice_No_2b"]),   # books value, else the 2B one
        "Books_Invoice_Date": p["date_clean_books"],
        "GSTR2B_Invoice_Date": p["date_clean_2b"],
        "Books_Taxable": p["taxable_num_books"],
        "GSTR2B_Taxable": p["taxable_num_2b"],
        "Reconciliation_Status": p["status"],
    })


def tidy_sales(s):
    return pd.DataFrame({
        "Invoice_No": s["Invoice_No_books"].fillna(s["Invoice_No_govt"]),
        "Books_Invoice_Date": s["date_clean_books"],
        "GSTR1_Invoice_Date": s["date_clean_govt"],
        "Books_Taxable": s["taxable_num_books"],
        "GSTR1_Taxable": s["taxable_num_govt"],
        "Reconciliation_Status": s["status"],
    })


def exceptions_only(tidy, actions):
    """Keep rows that are not 'Matched' and look up the suggested action for each status."""
    ex = tidy[tidy["Reconciliation_Status"] != "Matched"].copy()
    ex["Suggested_Action"] = ex["Reconciliation_Status"].map(actions)
    return ex.reset_index(drop=True)


def build_tables(file="data/GST_input.xlsx"):
    p, dups, s = run_matching(file)
    tp, ts = tidy_purchases(p), tidy_sales(s)

    summary = pd.DataFrame(
        [("Purchases (ITC)", k, v) for k, v in tp["Reconciliation_Status"].value_counts().items()]
        + [("Sales", k, v) for k, v in ts["Reconciliation_Status"].value_counts().items()]
        + [("Purchases (ITC)", "Duplicate rows for review", len(dups))],
        columns=["Area", "Status", "Count"])

    dup_cols = ["PR_Line_ID", "Supplier_GSTIN", "Invoice_No", "Invoice_Date", "Taxable_Value", "Duplicate_Flag"]
    return {
        "Summary": summary,
        "ITC_Matched": tp[tp["Reconciliation_Status"] == "Matched"].reset_index(drop=True),
        "ITC_Exceptions": exceptions_only(tp, PURCHASE_ACTIONS),
        "Duplicate_Check": dups[dup_cols].reset_index(drop=True),
        "Sales_Matched": ts[ts["Reconciliation_Status"] == "Matched"].reset_index(drop=True),
        "Sales_Exceptions": exceptions_only(ts, SALES_ACTIONS),
    }


def export_report(file="data/GST_input.xlsx", out="outputs/reconciliation_report.xlsx"):
    tables = build_tables(file)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        for name, df in tables.items():
            df.to_excel(w, sheet_name=name, index=False)
            ws = w.sheets[name]
            for col in ws.columns:                      # widen columns so the file is readable
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(width + 2, 60)
    return out


if __name__ == "__main__":
    out = export_report()
    print("Report written to", out)
    for name, df in build_tables().items():
        print(f"  {name}: {len(df)} rows")