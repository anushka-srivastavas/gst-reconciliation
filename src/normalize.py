import re
from datetime import datetime
import pandas as pd
from src.load import load_data

PURCHASE_COLS = {
    "gstin": "Supplier_GSTIN",
    "invoice": "Invoice_No",
    "date": "Invoice_Date",
    "taxable": "Taxable_Value",
}

GSTR2B_COLS = {
    "gstin": "Supplier_GSTIN",
    "invoice": "Invoice_No",
    "date": "Invoice_Date",
    "taxable": "Taxable_Value",
}

SALES_COLS = {
    "invoice": "Invoice_No",
    "date": "Invoice_Date",
    "taxable": "Taxable_Value",
}

GSTR1_COLS = {
    "invoice": "Invoice_No",
    "date": "Invoice_Date",
    "taxable": "Taxable_Value",
}


def clean_gstin(val: str) -> str:
    return str(val).strip().upper()


def norm_invoice(val: str) -> str:
    # Uppercase, trim spaces, unify '/' and '-' so INV/26-27/0003 == inv-26-27-0003
    s = str(val).strip().upper()
    return re.sub(r"[/\-]+", "-", s)


def clean_date(val: str) -> str:
    # Returns "" for a blank or badly formatted date instead of crashing
    s = str(val).strip()
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return s
    except ValueError:
        return ""


def clean_amount(val: str) -> float:
    # Blank or non-numeric becomes NaN, so the "bad amounts" check can see it
    s = str(val).strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return float("nan")


def normalize(df: pd.DataFrame, cols: dict) -> pd.DataFrame:
    out = df.copy()
    if "gstin" in cols and cols["gstin"] in out.columns:
        out["gstin_clean"] = out[cols["gstin"]].map(clean_gstin)
    out["inv_norm"] = out[cols["invoice"]].map(norm_invoice)
    out["date_clean"] = out[cols["date"]].map(clean_date)
    out["taxable_num"] = out[cols["taxable"]].map(clean_amount)
    return out


if __name__ == "__main__":
    purchase, gstr2b, sales, gstr1, _ = load_data()
    for label, df, cfg in [
        ("Purchase", purchase, PURCHASE_COLS),
        ("GSTR-2B", gstr2b, GSTR2B_COLS),
        ("Sales", sales, SALES_COLS),
        ("GSTR-1", gstr1, GSTR1_COLS),
    ]:
        normed = normalize(df, cfg)
        bad_dates = (normed["date_clean"] == "").sum()
        bad_amounts = normed["taxable_num"].isna().sum()
        print(f"{label}: Bad dates={bad_dates}, Bad amounts={bad_amounts}")
        print(normed[["inv_norm", "date_clean", "taxable_num"]].head(2), "\n")