"""Checks that don't depend on matching: GSTIN format and the supplier-ID vs GSTIN conflict
(the EX99 case: an invoice is filed under one supplier's ID but another supplier's GSTIN)."""
import re
import pandas as pd

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$")


def check_gstin_format(df, gstin_col, source):
    issues = []
    for i, val in df[gstin_col].items():
        v = str(val).strip().upper()
        if v and not GSTIN_RE.match(v):
            issues.append({"source": source, "row": i, "gstin": v, "issue": "GSTIN is not in the standard 15-character format"})
    return issues


def check_supplier_conflicts(df, master, source, id_col="Supplier_ID", gstin_col="Supplier_GSTIN"):
    """Flags a row whose Supplier_ID and Supplier_GSTIN belong to two different suppliers in the master list."""
    gstin_to_id = dict(zip(master["Supplier_GSTIN"].str.strip().str.upper(), master["Supplier_ID"]))
    issues = []
    for i, row in df.iterrows():
        gstin = str(row[gstin_col]).strip().upper()
        stated_id = str(row[id_col]).strip()
        true_owner = gstin_to_id.get(gstin)
        if true_owner and stated_id and true_owner != stated_id:
            issues.append({
                "source": source, "row": i,
                "issue": f"Row says Supplier_ID {stated_id}, but GSTIN {gstin} belongs to {true_owner}",
            })
    return issues


def run_validation(purchase, gstr2b, suppliers):
    issues = (
        check_gstin_format(purchase, "Supplier_GSTIN", "Purchase_Register")
        + check_gstin_format(gstr2b, "Supplier_GSTIN", "GSTR2B")
        + check_gstin_format(suppliers, "Supplier_GSTIN", "Supplier_Master")
        + check_supplier_conflicts(purchase, suppliers, "Purchase_Register")
        + check_supplier_conflicts(gstr2b, suppliers, "GSTR2B")
    )
    return pd.DataFrame(issues) if issues else pd.DataFrame(columns=["source", "row", "issue"])


if __name__ == "__main__":
    from src.load import load_data
    purchase, gstr2b, sales, gstr1, suppliers = load_data()
    warnings = run_validation(purchase, gstr2b, suppliers)
    print(f"{len(warnings)} data warning(s) found")
    print(warnings.to_string())