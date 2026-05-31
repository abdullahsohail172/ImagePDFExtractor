import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.debug_logger import DebugLogger


class TotalExtractor:
    """Extracts total amount from OCR text."""

    def __init__(self):
        self.debug_logger = DebugLogger()

    @staticmethod
    def clean_amount(amount_str):
        if not amount_str:
            return None
        amount_str = re.sub(r"[~S]", "", amount_str)
        amount_str = amount_str.replace(",", "")
        amount_str = amount_str.lstrip("-")
        amount_str = re.sub(r"[^\d.]", "", amount_str)
        amount_str = amount_str.replace(",.", ".")
        match = re.search(r"(\d+\.\d{2})", amount_str)
        return match.group(1) if match else None

    @staticmethod
    def is_summary_page(text):
        signals = [
            r"customer\s+open\s+balance",
            r"all\s+transactions",
            r"accrual\s+basis",
            r"open\s+balance",
            r"total\s+m\d",
        ]
        return sum(1 for pattern in signals if re.search(pattern, text, re.IGNORECASE)) >= 2

    @staticmethod
    def is_timestamp(line):
        patterns = [
            r"\d{1,2}[/\-]\d{1,2}[/\-]\d{4}\s+\d{1,2}[:.]\d{2}",
            r"\d{1,2}[:.]\d{2}\s*(AM|PM)",
            r"Last Updated",
            r"Packed by",
            r"Scanned by",
            r"Order Picked by",
        ]
        return any(re.search(pattern, line, re.IGNORECASE) for pattern in patterns)

    def extract(self, text, filename="unknown.pdf", page_num=1):
        if not text:
            return None

        lines = text.splitlines()
        result = None

        print(f"\n{'='*60}")
        print(f"TOTAL EXTRACTOR - {filename} (Page {page_num})")
        print(f"{'='*60}")
        print("\n--- Lines with 'Total', 'Credit', 'Balance', 'Invoices' ---")
        for i, line in enumerate(lines):
            if any(keyword in line for keyword in ["Total", "Credit", "Balance", "Invoices"]):
                print(f"  Line {i:3d}: {repr(line)}")
        print()

        print("Strategy 0: Looking for header Total followed by amount...")
        for i, line in enumerate(lines):
            normalized = re.sub(r"[^a-z]", "", line.lower())
            if normalized != "total":
                continue
            if re.search(r"customer|category|item|balance", line, re.IGNORECASE):
                continue
            for j in range(i + 1, min(i + 4, len(lines))):
                if re.search(r"customer|balance|bill\s*to|contact|phone", lines[j], re.IGNORECASE):
                    break
                amount_match = re.search(r"[-~]?[S\$]?\s*([\d,]+\.\d{2})", lines[j])
                if amount_match:
                    result = self.clean_amount(amount_match.group(1))
                    if result:
                        print(f"  Found header total at line {i}: ${result}")
                        self.debug_logger.log_total_extraction(filename, text, result, page_num)
                        return result

        print("Strategy 1: Looking for Total followed by amount on next line...")
        for i, line in enumerate(lines):
            if re.search(r"^Total$", line.strip(), re.IGNORECASE):
                print(f"  Found 'Total' at line {i}")
                if i + 1 < len(lines):
                    next_line = lines[i + 1]
                    print(f"    Next line: {repr(next_line)}")
                    amount_match = re.search(r"[-~]?[S\$]?\s*([\d,]+\.\d{2})", next_line)
                    if amount_match:
                        result = self.clean_amount(amount_match.group(1))
                        if result:
                            self.debug_logger.log_total_extraction(filename, text, result, page_num)
                            return result

        print("\nStrategy 2: Looking for Total -> Balance Credit pattern...")
        for i, line in enumerate(lines):
            if re.search(r"Total", line, re.IGNORECASE) and not self.is_timestamp(line):
                for j in range(i + 1, min(i + 6, len(lines))):
                    if re.search(r"Balance\s+Credit", lines[j], re.IGNORECASE):
                        amount_match = re.search(r"[-~]?[S\$]?\s*([\d,]+\.\d{2})", lines[j])
                        if amount_match:
                            result = self.clean_amount(amount_match.group(1))
                            if result:
                                self.debug_logger.log_total_extraction(filename, text, result, page_num)
                                return result

        print("\nStrategy 3: Looking for Total -> Credit -> Balance pattern...")
        for i, line in enumerate(lines):
            if re.search(r"Total", line, re.IGNORECASE) and not self.is_timestamp(line):
                for j in range(i + 1, min(i + 6, len(lines))):
                    if re.search(r"Credit", lines[j], re.IGNORECASE):
                        for k in range(j + 1, min(j + 6, len(lines))):
                            if re.search(r"Balance", lines[k], re.IGNORECASE):
                                amount_match = re.search(r"[S\$]\s*([\d,]+\.\d{2})", line) or re.search(r"([\d,]+\.\d{2})", line)
                                if amount_match:
                                    result = self.clean_amount(amount_match.group(1))
                                    if result:
                                        self.debug_logger.log_total_extraction(filename, text, result, page_num)
                                        return result

        print("\nStrategy 8: Fallback - looking for any Total with amount...")
        for i, line in enumerate(lines):
            if self.is_timestamp(line):
                continue
            match = re.search(r"Total.*?[-~]?[S\$]?\s*([\d,]+\.\d{2})", line, re.IGNORECASE)
            if match:
                result = self.clean_amount(match.group(1))
                if result and float(result) > 0:
                    self.debug_logger.log_total_extraction(filename, text, result, page_num)
                    return result

        print(f"NO TOTAL FOUND on page {page_num}")
        self.debug_logger.log_total_extraction(filename, text, None, page_num)
        return None
