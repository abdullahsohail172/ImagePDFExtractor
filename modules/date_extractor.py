import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.debug_logger import DebugLogger


class DateExtractor:
    """Extracts invoice date from OCR text."""

    def __init__(self):
        self.debug_logger = DebugLogger()

    @staticmethod
    def validate_date(date_str):
        parts = re.split(r"[/\-]", date_str)
        if len(parts) != 3:
            return False
        try:
            nums = [int(p) for p in parts]
            if nums[2] > 1000:
                m, d, y = nums[0], nums[1], nums[2]
            else:
                y, m, d = nums[0], nums[1], nums[2]
            return (1 <= m <= 12) and (1 <= d <= 31) and (2000 <= y <= 2099)
        except ValueError:
            return False

    def extract(self, text, filename="unknown.pdf"):
        if not text:
            return None

        lines = text.splitlines()
        for line in lines:
            match = re.search(r"(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})", line)
            if match and not re.search(r"\d{1,2}:\d{2}", line):
                candidate = match.group(1)
                if self.validate_date(candidate):
                    self.debug_logger.log_date_extraction(filename, text, candidate)
                    return candidate

        for line in lines:
            match = re.search(r"\b(\d{6,8})\b", line)
            if not match:
                continue
            date_num = match.group(1)
            attempts = []
            if len(date_num) == 8:
                attempts = [
                    (date_num[:2], date_num[2:4], date_num[4:]),
                    (date_num[:1], date_num[1:3], date_num[3:]),
                ]
            elif len(date_num) == 7:
                attempts = [(date_num[:1], date_num[1:3], date_num[3:])]
            for month, day, year in attempts:
                result = f"{int(month)}/{int(day)}/{year}"
                if self.validate_date(result):
                    self.debug_logger.log_date_extraction(filename, text, result)
                    return result

        self.debug_logger.log_date_extraction(filename, text, None)
        return None

    @staticmethod
    def to_yyyymmdd(date_str):
        if not date_str or date_str in ("NOT FOUND", "ERROR"):
            return "00000000"
        for fmt in (
            "%m/%d/%Y", "%m-%d-%Y", "%d/%m/%Y", "%d-%m-%Y",
            "%Y/%m/%d", "%Y-%m-%d", "%B %d, %Y", "%B %d %Y",
            "%d %B %Y",
        ):
            try:
                return datetime.strptime(date_str.strip(), fmt).strftime("%Y%m%d")
            except ValueError:
                continue
        digits = re.sub(r"\D", "", date_str)
        return digits[:8] if len(digits) >= 8 else digits.ljust(8, "0")
