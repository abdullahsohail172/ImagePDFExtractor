import os
import re
import shutil

from config import RUN_DATE_DIR


class FileHandler:
    """Handles output PDF copying and filename cleanup."""

    @staticmethod
    def sanitize_filename(name):
        name = re.sub(r'[<>:"/\\|?*]', "", name)
        name = re.sub(r"\s+", " ", name).strip()
        return name[:180] if len(name) > 180 else name

    @staticmethod
    def copy_pdf_to_output(pdf_path, data):
        from modules.date_extractor import DateExtractor

        bill_to = data.get("bill_to", "UNKNOWN")
        if bill_to in ("NOT FOUND", "ERROR", None):
            bill_to = "UNKNOWN"
        else:
            bill_to = str(bill_to).splitlines()[0]

        invoice = data.get("invoice_number", "UNKNOWN")
        if invoice in ("NOT FOUND", "ERROR", None):
            invoice = "UNKNOWN"

        date_raw = data.get("date", "UNKNOWN")
        date_fmt = DateExtractor.to_yyyymmdd(date_raw)

        total = data.get("total", "UNKNOWN")
        if total in ("NOT FOUND", "ERROR", None):
            total = "UNKNOWN"
        else:
            total = str(total).lstrip("$")

        raw_name = f"{bill_to} INV {invoice} {date_fmt} {total}.pdf"
        safe_name = FileHandler.sanitize_filename(raw_name)
        dest_path = os.path.join(RUN_DATE_DIR, safe_name)

        counter = 2
        base, ext = os.path.splitext(dest_path)
        while os.path.exists(dest_path):
            dest_path = f"{base} ({counter}){ext}"
            counter += 1

        shutil.copy2(pdf_path, dest_path)
        return dest_path
