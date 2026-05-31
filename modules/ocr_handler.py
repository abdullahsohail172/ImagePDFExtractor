import asyncio
import os
import sys
import threading

import easyocr
import fitz

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    BASE_DIR,
    TEMP_DIR,
    OCR_LANGUAGES,
    OCR_DPI,
    FAST_OCR_DPI,
    FIRST_PAGE_HEADER_RATIO,
    BILL_TO_OCR_DPI,
    BILL_TO_REGION,
)


class OCRHandler:
    """Handles OCR operations for PDF pages and targeted page regions."""

    def __init__(self):
        self.reader = None
        self.fast_reader = None
        self.fast_backend_available = None
        self.ocr_lock = threading.Lock()

    def _get_easyocr_reader(self):
        if self.reader is None:
            self.reader = easyocr.Reader(OCR_LANGUAGES, gpu=False, verbose=False)
        return self.reader

    def _get_fast_reader(self):
        if self.fast_backend_available is False:
            return None
        if self.fast_reader is not None:
            return self.fast_reader

        vendor_path = os.path.join(BASE_DIR, ".vendor", "python")
        if os.path.isdir(vendor_path) and vendor_path not in sys.path:
            sys.path.insert(0, vendor_path)

        try:
            from rapidocr_onnxruntime import RapidOCR

            self.fast_reader = RapidOCR(
                use_angle_cls=False,
                det_model_path=None,
                det_limit_side_len=480,
            )
            self.fast_backend_available = True
            return self.fast_reader
        except Exception:
            self.fast_backend_available = False
            return None

    @staticmethod
    def _page_clip(page, top_ratio=None):
        if top_ratio is None:
            return None
        rect = page.rect
        return fitz.Rect(rect.x0, rect.y0, rect.x1, rect.y0 + rect.height * top_ratio)

    @staticmethod
    def _relative_clip(page, region):
        x0, y0, x1, y1 = region
        rect = page.rect
        return fitz.Rect(
            rect.x0 + rect.width * x0,
            rect.y0 + rect.height * y0,
            rect.x0 + rect.width * x1,
            rect.y0 + rect.height * y1,
        )

    @staticmethod
    def _native_text(page, clip=None):
        return page.get_text("text", clip=clip).strip()

    def _ocr_image_path(self, img_path):
        fast_reader = self._get_fast_reader()
        if fast_reader is not None:
            with self.ocr_lock:
                result, _ = fast_reader(img_path)
            if not result:
                return ""
            return "\n".join(row[1] for row in result if len(row) > 1 and row[1])

        reader = self._get_easyocr_reader()
        with self.ocr_lock:
            result = reader.readtext(img_path, detail=0, paragraph=False)
        if not result:
            return ""
        return "\n".join(result)

    def ocr_page_sync(self, doc, page_number, dpi=None, top_ratio=None, region=None):
        """Perform OCR on a page, top region, or relative page region."""
        page = doc[page_number]
        clip = self._relative_clip(page, region) if region else self._page_clip(page, top_ratio)
        dpi = dpi or OCR_DPI

        native_text = self._native_text(page, clip=clip)
        if native_text:
            return native_text

        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
        thread_id = threading.get_ident()
        img_name = f"temp_{os.getpid()}_{thread_id}_{page_number}.png"
        img_path = os.path.join(TEMP_DIR, img_name)

        pix.save(img_path)
        if not os.path.exists(img_path):
            raise FileNotFoundError(f"Failed to save temp image: {img_path}")

        text = self._ocr_image_path(img_path)

        if os.path.exists(img_path):
            os.remove(img_path)

        return text

    async def ocr_page_async(self, executor, loop, doc, page_number, dpi=None, top_ratio=None, region=None):
        return await loop.run_in_executor(
            executor,
            self.ocr_page_sync,
            doc,
            page_number,
            dpi,
            top_ratio,
            region,
        )

    async def extract_first_page_header(self, pdf_path, executor, loop):
        """Extract only the upper header area from page 1."""
        doc = fitz.open(pdf_path)
        try:
            return await self.ocr_page_async(
                executor,
                loop,
                doc,
                0,
                FAST_OCR_DPI,
                FIRST_PAGE_HEADER_RATIO,
            )
        finally:
            doc.close()

    async def extract_bill_to_region(self, pdf_path, executor, loop):
        """Extract only the Bill To box from page 1 with higher detail."""
        doc = fitz.open(pdf_path)
        try:
            return await self.ocr_page_async(
                executor,
                loop,
                doc,
                0,
                BILL_TO_OCR_DPI,
                None,
                BILL_TO_REGION,
            )
        finally:
            doc.close()

    async def extract_text_from_pdf(self, pdf_path, executor, loop):
        """Extract text from all pages of a PDF. Kept as optional slow fallback."""
        doc = fitz.open(pdf_path)
        total_pages = len(doc)

        page1_text = await self.ocr_page_async(executor, loop, doc, 0)
        other_pages_text = []
        if total_pages > 1:
            other_pages_text = await asyncio.gather(*[
                self.ocr_page_async(executor, loop, doc, i)
                for i in range(1, total_pages)
            ])

        doc.close()
        return page1_text, other_pages_text
