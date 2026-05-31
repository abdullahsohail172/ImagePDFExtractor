import os
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from config import COLORS, EXCEL_FIELDS, OUTPUT_DIR


class ExcelHandler:
    """Writes extraction results to Excel."""

    @staticmethod
    def get_output_path():
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return os.path.join(OUTPUT_DIR, f"Invoice_Report_{ts}.xlsx")

    @staticmethod
    def field_ok(value):
        return value not in (None, "", "NOT FOUND", "ERROR")

    @staticmethod
    def _style_header(ws):
        fill = PatternFill("solid", fgColor=COLORS["header_fill"])
        font = Font(color=COLORS["header_font"], bold=True)
        for cell in ws[1]:
            cell.fill = fill
            cell.font = font
            cell.alignment = Alignment(horizontal="center", vertical="center")

    @staticmethod
    def _autosize(ws):
        for column_cells in ws.columns:
            col = column_cells[0].column
            letter = get_column_letter(col)
            max_len = 0
            for cell in column_cells:
                max_len = max(max_len, len(str(cell.value or "")))
            ws.column_dimensions[letter].width = min(max(max_len + 2, 12), 55)

    @staticmethod
    def save_results(results, excel_path):
        wb = Workbook()
        ws = wb.active
        ws.title = "Invoice Data"

        headers = ["S.No", "File Name", "Invoice Number", "Date", "Bill To Address", "Total Amount", "Row Accuracy"]
        ws.append(headers)

        field_ok_counts = {field: 0 for field in EXCEL_FIELDS}
        sorted_results = sorted(results, key=lambda x: x.get("filename", ""))

        for idx, data in enumerate(sorted_results, start=1):
            ok_count = 0
            row_values = [
                idx,
                data.get("filename", ""),
                data.get("invoice_number", "NOT FOUND"),
                data.get("date", "NOT FOUND"),
                data.get("bill_to", "NOT FOUND"),
                data.get("total", "NOT FOUND"),
                "",
            ]
            for field in EXCEL_FIELDS:
                if ExcelHandler.field_ok(data.get(field)):
                    field_ok_counts[field] += 1
                    ok_count += 1
            row_values[-1] = f"{round(ok_count / len(EXCEL_FIELDS) * 100)}%"
            ws.append(row_values)

        ExcelHandler._style_header(ws)
        missing_fill = PatternFill("solid", fgColor=COLORS["missing_fill"])
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                if cell.value in ("NOT FOUND", "ERROR"):
                    cell.fill = missing_fill
                cell.alignment = Alignment(vertical="top", wrap_text=True)

        ws.auto_filter.ref = f"A1:G{len(sorted_results) + 1}"
        ws.freeze_panes = "A2"
        ExcelHandler._autosize(ws)

        ws_summary = wb.create_sheet("Summary")
        ws_summary.append(["Metric", "Extracted", "Percentage"])
        total_records = len(results)
        for field in EXCEL_FIELDS:
            count = field_ok_counts[field]
            pct = round(count / total_records * 100) if total_records else 0
            ws_summary.append([field, count, f"{pct}%"])
        ExcelHandler._style_header(ws_summary)
        ExcelHandler._autosize(ws_summary)

        wb.save(excel_path)
        total_ok = sum(field_ok_counts.values())
        total_fields = len(EXCEL_FIELDS) * total_records
        overall_pct = round(total_ok / total_fields * 100) if total_fields else 0
        print(f"   Excel saved: {excel_path}")
        print(f"   Overall Accuracy: {overall_pct}% ({total_ok}/{total_fields} fields)")
        print(f"   Records Processed: {total_records}")
