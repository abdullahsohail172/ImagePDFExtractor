import asyncio
import os
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor
from tqdm import tqdm

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", message=".*pin_memory.*")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Import from config and modules
from config import PDF_FOLDER, MAX_WORKERS, CHECKPOINT_EVERY, FULL_PDF_OCR_FALLBACK
from modules import (
    OCRHandler, DateExtractor, InvoiceExtractor,
    TotalExtractor, BillToExtractor, FileHandler,
    ExcelHandler, ProgressHandler
)
from modules.debug_logger import DebugLogger

class PDFProcessor:
    """Main PDF processing orchestrator"""
    
    def __init__(self):
        self.ocr_handler = OCRHandler()
        self.date_extractor = DateExtractor()
        self.invoice_extractor = InvoiceExtractor()
        self.total_extractor = TotalExtractor()
        self.billto_extractor = BillToExtractor()
        self.file_handler = FileHandler()
        self.excel_handler = ExcelHandler()
        self.progress_handler = ProgressHandler()
        self.debug_logger = DebugLogger()
    
    async def process_single_pdf(self, pdf_path, executor, loop, pbar):
        """Process a single PDF file"""
        filename = os.path.basename(pdf_path)
        
        try:
            # Fast path: the requested fields are in the upper part of page 1.
            page1_text = await self.ocr_handler.extract_first_page_header(
                pdf_path, executor, loop
            )
            bill_to_text = await self.ocr_handler.extract_bill_to_region(
                pdf_path, executor, loop
            )
            other_pages_text = []
            total = None
            total_pages = 1
            
            # Check other pages in reverse order (from last page backward)
            for i, page_text in enumerate(reversed(other_pages_text)):
                page_number = total_pages - i
                # Skip summary pages
                if self.total_extractor.is_summary_page(page_text):
                    print(f"  ⏭  Skipping summary page in {filename} (page {page_number})")
                    continue
                total = self.total_extractor.extract(page_text, filename, page_number)
                if total:
                    print(f"  ✓ Found total on page {page_number}: ${total}")
                    break
            
            # If no total found on other pages, check first page
            if not total:
                # Check if first page is a summary page
                if not self.total_extractor.is_summary_page(page1_text):
                    total = self.total_extractor.extract(page1_text, filename, 1)
                    if total:
                        print(f"  ✓ Found total on page 1: ${total}")
                else:
                    print(f"  ⚠️  First page is summary page, skipping")
            
            # Extract other fields with filename for debug logging
            invoice_number = self.invoice_extractor.extract(page1_text, filename)
            date = self.date_extractor.extract(page1_text, filename)
            bill_to = self.billto_extractor.extract(bill_to_text, filename)
            if not bill_to:
                bill_to = self.billto_extractor.extract(page1_text, filename)

            if (
                FULL_PDF_OCR_FALLBACK
                and (not invoice_number or not date or not bill_to or not total)
            ):
                print(f"  Header extraction incomplete; running full PDF fallback for {filename}")
                full_page1_text, other_pages_text = await self.ocr_handler.extract_text_from_pdf(
                    pdf_path, executor, loop
                )
                field_text = full_page1_text or page1_text
                invoice_number = invoice_number or self.invoice_extractor.extract(field_text, filename)
                date = date or self.date_extractor.extract(field_text, filename)
                bill_to = bill_to or self.billto_extractor.extract(field_text, filename)

                if not total:
                    total_pages = len(other_pages_text) + 1
                    for i, page_text in enumerate(reversed(other_pages_text)):
                        page_number = total_pages - i
                        if self.total_extractor.is_summary_page(page_text):
                            print(f"  Skipping summary page in {filename} (page {page_number})")
                            continue
                        total = self.total_extractor.extract(page_text, filename, page_number)
                        if total:
                            print(f"  Found total on page {page_number}: ${total}")
                            break
                    if not total and not self.total_extractor.is_summary_page(full_page1_text):
                        total = self.total_extractor.extract(full_page1_text, filename, 1)
            
            # Log final summary
            self.debug_logger.log_summary(filename, {
                "invoice_number": invoice_number,
                "date": date,
                "bill_to": bill_to,
                "total": f"${total}" if total else None
            })
            
            # Debug output for missing fields
            if not invoice_number:
                print(f"  ⚠️  No invoice number found in {filename}")
            if not date:
                print(f"  ⚠️  No date found in {filename}")
            if not bill_to:
                print(f"  ⚠️  No bill to address found in {filename}")
            if not total:
                print(f"  ⚠️  No total found in {filename}")
            
            pbar.update(1)
            pbar.set_postfix_str(f"Last: {filename[:35]}...")
            
            return {
                "filename": filename,
                "invoice_number": invoice_number or "NOT FOUND",
                "date": date or "NOT FOUND",
                "bill_to": bill_to or "NOT FOUND",
                "total": f"${total}" if total else "NOT FOUND",
                "_pdf_path": pdf_path,
            }
        
        except Exception as e:
            pbar.update(1)
            print(f"\n  ✗ Error in {filename}: {e}")
            import traceback
            traceback.print_exc()
            return {
                "filename": filename,
                "invoice_number": "ERROR",
                "date": "ERROR",
                "bill_to": "ERROR",
                "total": "ERROR",
                "_pdf_path": pdf_path,
            }
    
    async def run(self):
        """Main execution method"""
        # Print debug log location
        print(f"📝 Debug log: {self.debug_logger.log_path}")
        print()
        
        # Check for PDFs
        if not os.path.exists(PDF_FOLDER):
            print(f"❌ Invoices folder not found: {PDF_FOLDER}")
            return
        
        all_pdf_files = [
            os.path.join(PDF_FOLDER, f)
            for f in os.listdir(PDF_FOLDER)
            if f.lower().endswith(".pdf")
        ]
        
        if not all_pdf_files:
            print("No PDF files found in invoices folder.")
            return
        
        # Load progress
        completed_results = self.progress_handler.load_progress()
        completed_filenames = {r["filename"] for r in completed_results}
        
        remaining_files = [
            p for p in all_pdf_files
            if os.path.basename(p) not in completed_filenames
        ]
        
        total_all = len(all_pdf_files)
        already = len(completed_results)
        remaining = len(remaining_files)
        
        print(f"\n{'='*60}")
        print(f"PDF INVOICE PROCESSOR")
        print(f"{'='*60}")
        print(f"Total PDFs   : {total_all}")
        print(f"Already done : {already}")
        print(f"Remaining    : {remaining}")
        print(f"Workers      : {MAX_WORKERS} threads")
        print(f"{'='*60}\n")
        
        # Ask about export
        export_all = False
        if already > 0:
            print(f"  You have {already} previously processed record(s) in progress.json.")
            answer = input("  Include ALL records (previous + new) in the Excel output? [y/N]: ").strip().lower()
            export_all = answer == 'y'
        
        print()
        
        # If nothing to process, just export
        if not remaining_files:
            print("✅ All PDFs already processed!")
            records_to_export = sorted(completed_results, key=lambda x: x["filename"])
            excel_path = self.excel_handler.get_output_path()
            self.excel_handler.save_results(records_to_export, excel_path)
            return
        
        # Process PDFs
        loop = asyncio.get_event_loop()
        executor = ThreadPoolExecutor(max_workers=MAX_WORKERS)
        new_results = []
        
        with tqdm(total=remaining, desc="Processing PDFs", unit="pdf", ncols=100) as pbar:
            for i in range(0, len(remaining_files), CHECKPOINT_EVERY):
                chunk = remaining_files[i:i + CHECKPOINT_EVERY]
                tasks = [self.process_single_pdf(pdf, executor, loop, pbar) for pdf in chunk]
                chunk_results = await asyncio.gather(*tasks)
                new_results.extend(chunk_results)
                
                all_so_far = list(completed_results) + new_results
                self.progress_handler.save_progress(all_so_far)
                
                # Show progress summary
                successful = sum(1 for r in all_so_far if r.get("total") != "NOT FOUND" and r.get("total") != "ERROR")
                print(f"\n  💾 Checkpoint saved ({len(all_so_far)}/{total_all} done, {successful} totals found)")
        
        executor.shutdown(wait=True)
        
        # Copy PDFs to output
        print("\n  📂 Copying PDFs to output/pdf_extracted/ ...")
        for data in new_results:
            pdf_path = data.pop("_pdf_path", None)
            if pdf_path:
                dest = self.file_handler.copy_pdf_to_output(pdf_path, data)
                print(f"     → {os.path.basename(dest)}")
        
        # Clean up internal paths
        for data in completed_results:
            data.pop("_pdf_path", None)
        
        # Save history
        self.progress_handler.save_history(new_results)
        
        # Export to Excel
        if export_all:
            records_to_export = sorted(
                list(completed_results) + new_results,
                key=lambda x: x["filename"]
            )
            print(f"\n  📊 Exporting ALL {len(records_to_export)} records to Excel...")
        else:
            records_to_export = sorted(new_results, key=lambda x: x["filename"])
            print(f"\n  📊 Exporting {len(records_to_export)} new record(s) to Excel...")
        
        excel_path = self.excel_handler.get_output_path()
        self.excel_handler.save_results(records_to_export, excel_path)
        
        # Cleanup
        from config import TEMP_DIR
        if os.path.exists(TEMP_DIR) and not os.listdir(TEMP_DIR):
            os.rmdir(TEMP_DIR)
            print("🗑️  Temp folder removed.")
        
        # Final summary
        successful_new = sum(1 for r in new_results if r.get("total") != "NOT FOUND" and r.get("total") != "ERROR")
        
        # Log final run summary to debug file
        self.debug_logger.log_run_summary(
            total_processed=len(new_results),
            successful=successful_new,
            failed=len(new_results) - successful_new,
            total_ever=len(self.progress_handler.load_history()['scrapped'])
        )
        
        print(f"\n{'='*60}")
        print(f"✅ PROCESSING COMPLETE")
        print(f"{'='*60}")
        print(f"   New PDFs processed: {len(new_results)}")
        print(f"   Totals found: {successful_new}/{len(new_results)}")
        print(f"   Total ever processed: {len(self.progress_handler.load_history()['scrapped'])}")
        print(f"   Debug log: {self.debug_logger.log_path}")
        print(f"{'='*60}")

def main():
    """Main entry point"""
    processor = PDFProcessor()
    asyncio.run(processor.run())

if __name__ == "__main__":
    main()
