import json
import os

from config import HISTORY_FILE, PROGRESS_FILE


class ProgressHandler:
    """Handles progress and history JSON files."""

    @staticmethod
    def _read_json(path, default):
        if not os.path.exists(path):
            return default
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return default

    def load_progress(self):
        data = self._read_json(PROGRESS_FILE, {"results": []})
        results = data.get("results", []) if isinstance(data, dict) else []
        if results:
            print(f"  Resuming - {len(results)} PDFs already done.")
        return results

    def save_progress(self, results):
        with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
            json.dump({"results": results}, f, indent=2, ensure_ascii=False)

    def load_history(self):
        data = self._read_json(HISTORY_FILE, {"scrapped": []})
        if not isinstance(data, dict):
            return {"scrapped": []}
        data.setdefault("scrapped", [])
        return data

    def save_history(self, new_results):
        history = self.load_history()
        existing = {r.get("filename") for r in history["scrapped"]}
        added = 0
        for item in new_results:
            clean_item = dict(item)
            clean_item.pop("_pdf_path", None)
            if clean_item.get("filename") not in existing:
                history["scrapped"].append(clean_item)
                existing.add(clean_item.get("filename"))
                added += 1
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
        print(f"  History updated - {added} new record(s) added (total: {len(history['scrapped'])})")
