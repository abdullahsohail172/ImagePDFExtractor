import argparse
import asyncio
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from modules import OCRHandler, DateExtractor, InvoiceExtractor, TotalExtractor, BillToExtractor

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


async def extract_one(pdf_path, processor, executor, loop):
    start = time.perf_counter()
    filename = os.path.basename(pdf_path)
    text = await processor["ocr"].extract_first_page_header(pdf_path, executor, loop)
    bill_to_text = await processor["ocr"].extract_bill_to_region(pdf_path, executor, loop)

    data = {
        "filename": filename,
        "invoice_number": processor["invoice"].extract(text, filename) or "NOT FOUND",
        "date": processor["date"].extract(text, filename) or "NOT FOUND",
        "bill_to": (
            processor["bill_to"].extract(bill_to_text, filename)
            or processor["bill_to"].extract(text, filename)
            or "NOT FOUND"
        ),
        "total": "NOT FOUND",
        "seconds": 0,
    }

    total = processor["total"].extract(text, filename, 1)
    if total:
        data["total"] = f"${total}"

    data["seconds"] = round(time.perf_counter() - start, 2)
    return data


def collect_pdfs(path):
    if os.path.isfile(path):
        return [path]
    return [
        os.path.join(path, name)
        for name in os.listdir(path)
        if name.lower().endswith(".pdf")
    ]


async def main():
    parser = argparse.ArgumentParser(description="Benchmark fast page-1 header extraction.")
    parser.add_argument("path", nargs="?", default="invoices", help="PDF file or folder")
    parser.add_argument("--limit", type=int, default=0, help="Only process the first N PDFs")
    args = parser.parse_args()

    pdfs = collect_pdfs(args.path)
    if args.limit:
        pdfs = pdfs[:args.limit]
    if not pdfs:
        print("No PDFs found.")
        return

    processor = {
        "ocr": OCRHandler(),
        "invoice": InvoiceExtractor(),
        "date": DateExtractor(),
        "bill_to": BillToExtractor(),
        "total": TotalExtractor(),
    }

    loop = asyncio.get_event_loop()
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=1) as executor:
        for pdf_path in pdfs:
            data = await extract_one(pdf_path, processor, executor, loop)
            print(
                f"{data['seconds']:>5}s | {data['invoice_number']} | "
                f"{data['date']} | {data['total']} | {data['bill_to']} | {data['filename']}"
            )

    elapsed = time.perf_counter() - started
    print(f"\nProcessed {len(pdfs)} PDF(s) in {elapsed:.2f}s")


if __name__ == "__main__":
    asyncio.run(main())
