import pandas as pd


def load_data(file="data/GST_input.xlsx"):
    purchase = pd.read_excel(file, sheet_name="Purchase_Register", dtype=str).fillna("")
    gstr2b = pd.read_excel(file, sheet_name="GSTR2B", dtype=str).fillna("")
    sales = pd.read_excel(file, sheet_name="Sales_Register", dtype=str).fillna("")
    gstr1 = pd.read_excel(file, sheet_name="GSTR1", dtype=str).fillna("")
    suppliers = pd.read_excel(file, sheet_name="Supplier_Master", dtype=str).fillna("")
    return purchase, gstr2b, sales, gstr1, suppliers


if __name__ == "__main__":
    purchase, gstr2b, sales, gstr1, suppliers = load_data()
    print("Purchase rows:", len(purchase))
    print("GSTR-2B rows:", len(gstr2b))
    print("Sales rows:", len(sales))
    print("GSTR-1 rows:", len(gstr1))
    print("Suppliers:", len(suppliers))

    print("\n--- Column Names ---")
    print("Purchase columns:", purchase.columns.tolist())
    print("GSTR-2B columns:", gstr2b.columns.tolist())
    print("Sales columns:", sales.columns.tolist())
    print("GSTR-1 columns:", gstr1.columns.tolist())
    print("Supplier columns:", suppliers.columns.tolist())
