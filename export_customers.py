import os
import psycopg2
from dotenv import load_dotenv
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

load_dotenv()

# Columns pulled from the DB, in the order they'll appear in the sheet.
# extra_info (JSONB) is included as a raw string - if you add real new
# columns later via add_customer_column(), add them to this list too.
COLUMNS = ["customer_id", "name", "gender", "vendor_code", "loan_history", "debt", "extra_info"]
HEADERS = ["Customer ID", "Name", "Gender", "Vendor Code", "Loan History", "Debt", "Extra Info"]


def export_customers_to_excel(output_path="customers_export.xlsx"):
    """Pulls every row from the customers table and writes it to a
    formatted .xlsx file at output_path. Returns the output_path.
    Safe to call anytime - it always reflects whatever is currently in
    the database at the moment it's called (not a live-synced file).
    """
    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    cur = conn.cursor()
    cur.execute(f"SELECT {', '.join(COLUMNS)} FROM customers ORDER BY customer_id;")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    #Creates a new workbook, grabs its default active sheet, and renames it.
    wb = Workbook()
    ws = wb.active
    ws.title = "Customers"

    #Defines reusable style objects
    header_font = Font(name="Arial", bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="16273B", end_color="16273B", fill_type="solid")
    body_font = Font(name="Arial")


    for col_idx, header in enumerate(HEADERS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    
    for row_idx, row in enumerate(rows, start=2):
        for col_idx, value in enumerate(row, start=1):
            # extra_info comes back as a dict from psycopg2 (JSONB) -
            # stringify it so it displays cleanly in a single cell.
            if isinstance(value, dict):
                value = ", ".join(f"{k}: {v}" for k, v in value.items()) or ""
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = body_font

    # Auto-size columns based on content, capped so no column runs away.
    for col_idx, header in enumerate(HEADERS, start=1):
        col_letter = get_column_letter(col_idx)
        max_len = max(
            [len(str(header))] + [len(str(row[col_idx - 1])) for row in rows]
        )
        ws.column_dimensions[col_letter].width = min(max_len + 4, 45)

   #this freezes just the header row, so it stays visible while scrolling through many customer rows.
    ws.freeze_panes = "A2"
    wb.save(output_path)
    return output_path



if __name__ == "__main__":
    path = export_customers_to_excel("customers_export.xlsx")
    print(f"Exported customers table to {path}")
