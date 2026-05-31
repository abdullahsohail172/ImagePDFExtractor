import os
import re
from datetime import datetime

from config import DEBUG_DIR


class DebugLogger:
    """Handles debug logging to a single consolidated file per run."""

    _shared_session_id = None
    _shared_log_path = None

    def __init__(self):
        self.enabled = True
        if DebugLogger._shared_session_id is None:
            DebugLogger._shared_session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
            DebugLogger._shared_log_path = os.path.join(
                DEBUG_DIR, f"debug_run_{DebugLogger._shared_session_id}.log"
            )
            self._init_log_file(DebugLogger._shared_log_path)

        self.session_id = DebugLogger._shared_session_id
        self.log_path = DebugLogger._shared_log_path

    def _init_log_file(self, log_path):
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("=" * 100 + "\n")
            f.write("DEBUG LOG - PDF INVOICE PROCESSOR\n")
            f.write(f"Run started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Session ID: {DebugLogger._shared_session_id}\n")
            f.write("=" * 100 + "\n\n")
        print(f"Debug log: {log_path}")

    def _write_to_log(self, content):
        if not self.log_path:
            return
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(content)
            f.write("\n")

    def log_date_extraction(self, filename, text, result):
        self._write_to_log(
            f"\n{'='*80}\nDATE EXTRACTOR DEBUG - {filename}\n"
            f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n{'='*80}"
        )
        lines = text.splitlines() if text else []
        self._write_to_log(f"Total lines: {len(lines)}\n")
        self._write_to_log("--- Relevant lines ---")
        for i, line in enumerate(lines[:50]):
            if "Date" in line or re.search(r"\d{1,2}[/\-]\d{1,2}[/\-]\d{4}", line) or re.search(r"\d{6,8}", line):
                self._write_to_log(f"Line {i:3d}: {repr(line)}")
        self._write_to_log(f"\nEXTRACTION RESULT: {result if result else 'NOT FOUND'}\n")

    def log_invoice_extraction(self, filename, text, result):
        self._write_to_log(
            f"\n{'='*80}\nINVOICE EXTRACTOR DEBUG - {filename}\n"
            f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n{'='*80}"
        )
        lines = text.splitlines() if text else []
        self._write_to_log(f"Total lines: {len(lines)}\n")
        self._write_to_log("--- Searching for invoice patterns ---")
        for i, line in enumerate(lines[:30]):
            if "Invoice" in line or "INV" in line or re.search(r"\d{6}", line):
                self._write_to_log(f"Line {i:3d}: {repr(line)}")
        self._write_to_log(f"\nEXTRACTION RESULT: {result if result else 'NOT FOUND'}\n")

    def log_billto_extraction(self, filename, text, result):
        self._write_to_log(
            f"\n{'='*80}\nBILLTO EXTRACTOR DEBUG - {filename}\n"
            f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n{'='*80}"
        )
        lines = text.splitlines() if text else []
        self._write_to_log(f"Total lines: {len(lines)}\n")
        self._write_to_log("--- OCR lines ---")
        for i, line in enumerate(lines[:40]):
            self._write_to_log(f"Line {i:3d}: {repr(line)}")
        self._write_to_log(f"\nEXTRACTION RESULT:\n{result if result else 'NOT FOUND'}\n")

    def log_total_extraction(self, filename, text, result, page_num=1):
        self._write_to_log(
            f"\n{'='*80}\nTOTAL EXTRACTOR DEBUG - {filename} (Page {page_num})\n"
            f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n{'='*80}"
        )
        lines = text.splitlines() if text else []
        self._write_to_log(f"Total lines: {len(lines)}\n")
        self._write_to_log("--- Lines with Total, $, Credit, or Balance ---")
        count = 0
        for i, line in enumerate(lines):
            if "Total" in line or "$" in line or "Credit" in line or "Balance" in line or re.search(r"\d+\.\d{2}", line):
                self._write_to_log(f"Line {i:3d}: {repr(line)}")
                count += 1
                if count > 50:
                    break
        self._write_to_log(f"\nEXTRACTION RESULT: {result if result else 'NOT FOUND'}\n")

    def log_summary(self, filename, data):
        self._write_to_log(f"\n{'='*80}\nFINAL EXTRACTION SUMMARY - {filename}\n{'='*80}")
        self._write_to_log(f"Invoice Number: {data.get('invoice_number', 'NOT FOUND')}")
        self._write_to_log(f"Date: {data.get('date', 'NOT FOUND')}")
        self._write_to_log(f"Bill To: {data.get('bill_to', 'NOT FOUND')}")
        self._write_to_log(f"Total: {data.get('total', 'NOT FOUND')}")
        self._write_to_log(f"\n{'-'*80}\n")

    def log_run_summary(self, total_processed, successful, failed, total_ever):
        self._write_to_log(f"\n{'='*100}\nRUN COMPLETE SUMMARY\n{'='*100}")
        self._write_to_log(f"Run ended: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self._write_to_log(f"PDFs processed in this run: {total_processed}")
        self._write_to_log(f"Successful extractions: {successful}")
        self._write_to_log(f"Failed extractions: {failed}")
        self._write_to_log(f"Total ever processed: {total_ever}")
