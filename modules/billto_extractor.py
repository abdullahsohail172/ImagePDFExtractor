import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.debug_logger import DebugLogger


class BillToExtractor:
    """Extracts Bill To address from OCR text."""

    def __init__(self):
        self.debug_logger = DebugLogger()

    @staticmethod
    def _is_stop_line(line):
        return bool(re.search(
            r"(pulled by|puled by|checked by|terms|phone|contact|item code|barcode|"
            r"customer total|total balance|due on|rep|area|rg\.?\s*rate|"
            r"\bqty\b|\brate\b|description|amount)",
            line,
            re.IGNORECASE,
        ))

    @staticmethod
    def _clean_line(line):
        line = line.strip()
        line = re.sub(r"\s+", " ", line)
        line = re.sub(r"(?<=\d)(?=[A-Z])", " ", line)
        line = re.sub(r"(?<=[A-Z])\.(?=[A-Z])", " ", line)
        line = re.sub(r"\b([A-Z]{1,4})\.(?=\d)", r"\1 ", line)
        line = re.sub(r"SUPPLIESLLC\b", "SUPPLIES LLC", line, flags=re.IGNORECASE)
        line = re.sub(r"[;:]+(?=\s*TX\b)", ",", line, flags=re.IGNORECASE)
        line = re.sub(r"\.,(?=\s*TX\b)", ",", line, flags=re.IGNORECASE)
        line = re.sub(r"\.(?=,?\s*TX\b)", "", line, flags=re.IGNORECASE)
        line = re.sub(
            r"(?<=[A-Z])(?=(RD|DR|ST|BLVD|AVE|HWY|LN|CT|PKWY|FWY|FRWY)\b)",
            " ",
            line,
        )
        business_words = [
            "FOOD", "MART", "STORE", "GROCERY", "CHEVRON", "EXXON",
            "TEXACO", "VALERO", "DOLLAR", "LIQUOR", "EXPRESS",
            "SUPPLIES", "CENTER", "RICHMOND", "MISSOURI", "EMANUEL",
            "BREAKTIME", "SPOT",
        ]
        for word in business_words:
            line = re.sub(rf"(?<=[A-Z0-9])(?={word}(?:\b|[A-Z0-9]))", " ", line)
        line = re.sub(r"\b(RD|DR|ST|AVE|BLVD|HWY|LN|CT|PKWY|FWY|FRWY)\s+\1\b", r"\1", line)
        line = re.sub(r"\s+", " ", line)
        return line.strip(" .':")

    @staticmethod
    def _is_noise_line(line):
        return (
            not line
            or bool(re.search(r"^[S\$]?\s*[\d,.]+\.\d{2}\s*$", line))
            or bool(re.search(r"^(bill\s*(to|1o)|customer)$", line, re.IGNORECASE))
        )

    def _collect_after_anchor(self, lines, anchor_index):
        address_lines = []
        for j in range(anchor_index + 1, min(anchor_index + 8, len(lines))):
            stripped = self._clean_line(lines[j])
            if self._is_stop_line(stripped):
                break
            if self._is_noise_line(stripped):
                continue
            address_lines.append(stripped)
            if len(address_lines) >= 3:
                break
        return "\n".join(address_lines).strip() if address_lines else None

    def extract(self, text, filename="unknown.pdf"):
        if not text:
            return None

        lines = text.splitlines()
        result = None

        for i, line in enumerate(lines):
            if re.search(r"bill\s*(to|1o)", line, re.IGNORECASE):
                result = self._collect_after_anchor(lines, i)
                if result:
                    break

        if not result:
            for i, line in enumerate(lines):
                if re.search(r"^customer$", line.strip(), re.IGNORECASE):
                    result = self._collect_after_anchor(lines, i)
                    if result:
                        break

        if not result:
            address_lines = []
            for line in lines:
                stripped = self._clean_line(line)
                if self._is_stop_line(stripped):
                    break
                if self._is_noise_line(stripped):
                    continue
                address_lines.append(stripped)
                if len(address_lines) >= 3:
                    break
            if address_lines:
                result = "\n".join(address_lines)

        self.debug_logger.log_billto_extraction(filename, text, result)
        return result
