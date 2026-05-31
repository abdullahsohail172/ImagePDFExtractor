import os
import warnings
import re
from datetime import datetime

warnings.filterwarnings("ignore", message=".*pin_memory.*")

# ─── CONFIGURATION ───────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Directory paths
PDF_FOLDER = os.path.join(BASE_DIR, "invoices")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
PDF_OUT_DIR = os.path.join(OUTPUT_DIR, "pdf_extracted")
TEMP_DIR = os.path.join(BASE_DIR, "temp_images")
DEBUG_DIR = os.path.join(BASE_DIR, "debug_ocr")

# File paths
PROGRESS_FILE = os.path.join(BASE_DIR, "progress.json")
HISTORY_FILE = os.path.join(BASE_DIR, "history.json")

# Processing settings
MAX_WORKERS = 3
CHECKPOINT_EVERY = 50
OCR_DPI = 400
FAST_OCR_DPI = 80
FIRST_PAGE_HEADER_RATIO = 0.26
BILL_TO_OCR_DPI = 200
BILL_TO_REGION = (0.0, 0.18, 0.55, 0.30)
FULL_PDF_OCR_FALLBACK = False

# Create run-specific directories
RUN_DATE_DIR = os.path.join(PDF_OUT_DIR, datetime.now().strftime("%Y%m%d_%H%M%S"))

# Create all necessary directories
os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(PDF_OUT_DIR, exist_ok=True)
os.makedirs(RUN_DATE_DIR, exist_ok=True)
os.makedirs(DEBUG_DIR, exist_ok=True)

# OCR Settings
OCR_LANGUAGES = ['en']

# Excel Settings
EXCEL_HEADERS = ["File Name", "Invoice Number", "Date", "Bill To Address", "Total Amount", "Row Accuracy"]
EXCEL_COL_WIDTHS = [40, 18, 15, 45, 15, 14]
EXCEL_FIELDS = ["invoice_number", "date", "bill_to", "total"]

# Color settings for Excel
COLORS = {
    'header_fill': "1F4E79",
    'header_font': "FFFFFF",
    'ok_fill': "D6E4F0",
    'missing_fill': "FFD7D7",
    'error_fill': "FFB347",
    'label_fill': "E2EFDA",
    'summary_fill': "BDD7EE",
}
