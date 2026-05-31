import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.debug_logger import DebugLogger


class InvoiceExtractor:
    """Extracts invoice number from OCR text."""

    def __init__(self):
        self.debug_logger = DebugLogger()

    def extract(self, text, filename="unknown.pdf"):
        if not text:
            return self._from_filename(filename, text)

        lines = text.splitlines()

        for i, line in enumerate(lines):
            if re.match(r"^\d{6,8}$", line.strip()):
                if i + 1 < len(lines):
                    next_line = lines[i + 1].strip()
                    if re.match(r"^\d{6}$", next_line):
                        self.debug_logger.log_invoice_extraction(filename, text, next_line)
                        return next_line

        for i, line in enumerate(lines):
            if re.search(r"invoice\s*#", line, re.IGNORECASE):
                for j in range(i + 1, min(i + 4, len(lines))):
                    candidate = re.sub(r"\D", "", lines[j])
                    if re.match(r"^\d{6}$", candidate):
                        self.debug_logger.log_invoice_extraction(filename, text, candidate)
                        return candidate

        patterns = [
            r"Invoice\s*#\s*(\d{6})",
            r"Invoice\s*Number\s*:?\s*(\d{6})",
            r"INV[-\s#]*(\d{6})",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result = match.group(1)
                self.debug_logger.log_invoice_extraction(filename, text, result)
                return result

        filename_result = self._from_filename(filename, text, log_missing=False)
        if filename_result:
            return filename_result

        match = re.search(r"\b(\d{6})\b", text)
        if match:
            result = match.group(1)
            self.debug_logger.log_invoice_extraction(filename, text, result)
            return result

        self.debug_logger.log_invoice_extraction(filename, text, None)
        return None

    def _from_filename(self, filename, text, log_missing=True):
        match = re.search(r"\b(?:INV|INVOICE|CR\s*MEMO)\s*[-#]?\s*(\d{5,8})\b", filename, re.IGNORECASE)
        if match:
            result = match.group(1)
            self.debug_logger.log_invoice_extraction(filename, text or "", result)
            return result
        if log_missing:
            self.debug_logger.log_invoice_extraction(filename, text or "", None)
        return None
