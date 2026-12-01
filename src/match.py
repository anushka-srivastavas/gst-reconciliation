import pandas as pd
from src.load import load_data
from src.normalize import normalize, PURCHASE_COLS, GSTR2B_COLS, SALES_COLS, GSTR1_COLS

TOLERANCE = 1.00   # rupees
VALUE_MISMATCH = "Value mismatch: Taxable_Value"   # same wording as the mentor's report


def within_tolerance(a, b):
    # A missing amount (NaN) counts as NOT within tolerance, so it gets flagged
    return abs(a - b) <= TOLERANCE


def match_purchases(purchase, gstr2b):
    """Returns (results, duplicates). Duplicates are a separate review list, not a status."""
    purchase = purchase.copy()
    gstr2b = gstr2b.copy()

    # The "key" identifies an invoice: supplier GSTIN + cleaned invoice number
    purchase["key"] = purchase["gstin_clean"] + "|" + purchase["inv_norm"]
    gstr2b["key"] = gstr2b["gstin_clean"] + "|" + gstr2b["inv_norm"]

    # Flag BOTH copies (PR0005 and PR0081) for the review list. Nothing is deleted.
    both_copies = purchase.duplicated("key", keep=False)
    later_copy = purchase.duplicated("key", keep="first")

    # Only the first copy takes part in matching, so the invoice is counted once
    merged = purchase[~later_copy].merge(
        gstr2b, on="key", how="outer", suffixes=("_books", "_2b"), indicator=True
    )

    def decide(row):
        if row["_merge"] == "left_only":
            return "Missing in 2B"
        if row["_merge"] == "right_only":
            return "Missing in Purchase Register"
        if not within_tolerance(row["taxable_num_books"], row["taxable_num_2b"]):
            return VALUE_MISMATCH
        if row["date_clean_books"] != row["date_clean_2b"]:
            return "Date mismatch"
        return "Matched"

    merged["status"] = merged.apply(decide, axis=1)

    duplicates = purchase[both_copies].copy()
    duplicates["Duplicate_Flag"] = "Review duplicate invoice key"
    return merged, duplicates


def match_sales(sales, gstr1):
    merged = sales.merge(
        gstr1, on="inv_norm", how="outer", suffixes=("_books", "_govt"), indicator=True
    )

    def decide(row):
        if row["_merge"] == "left_only":
            return "Missing in GSTR-1"
        if row["_merge"] == "right_only":
            return "Missing in Sales Register"
        if not within_tolerance(row["taxable_num_books"], row["taxable_num_govt"]):
            return VALUE_MISMATCH
        return "Matched"

    merged["status"] = merged.apply(decide, axis=1)
    return merged


def run_matching(file="data/GST_input.xlsx"):
    purchase, gstr2b, sales, gstr1, suppliers = load_data(file)
    purchase = normalize(purchase, PURCHASE_COLS)
    gstr2b = normalize(gstr2b, GSTR2B_COLS)
    sales = normalize(sales, SALES_COLS)
    gstr1 = normalize(gstr1, GSTR1_COLS)
    p, dups = match_purchases(purchase, gstr2b)
    s = match_sales(sales, gstr1)
    return p, dups, s


if __name__ == "__main__":
    p, dups, s = run_matching()

    print("=== PURCHASES (target: 73 matched, 5 missing in 2B, 1 missing in PR, 1 date, 1 value) ===")
    print(p["status"].value_counts())
    print("\nDuplicate review list (target: 2 rows, PR0005 and PR0081):")
    print(dups[["PR_Line_ID", "Invoice_No", "Duplicate_Flag"]].to_string())

    print("\n=== SALES (target: 36 matched, 3 missing in GSTR-1, 1 value, 1 missing in Sales Register) ===")
    print(s["status"].value_counts())