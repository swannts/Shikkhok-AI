#!/usr/bin/env python3
"""Download reviewed NCTB manifest entries; optionally submit to the existing admin API."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlparse
import requests

ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 50 * 1024 * 1024

def envelope(value):
    return value.get("data", value) if isinstance(value, dict) else value

def download(url, target):
    if urlparse(url).scheme != "https":
        raise ValueError("Only HTTPS sources are accepted")
    temp = target.with_suffix(".part")
    digest = hashlib.sha256()
    size = 0
    try:
        with requests.get(url, stream=True, timeout=(15, 90)) as response:
            response.raise_for_status()
            if urlparse(response.url).scheme != "https":
                raise ValueError("Non-HTTPS redirect")
            with temp.open("wb") as out:
                for block in response.iter_content(65536):
                    size += len(block)
                    if size > MAX_BYTES:
                        raise ValueError("PDF exceeds existing admin upload limit (50 MiB)")
                    digest.update(block)
                    out.write(block)
        with temp.open("rb") as handle:
            if handle.read(5) != b"%PDF-":
                raise ValueError("Source did not return a PDF")
        import fitz
        with fitz.open(temp) as pdf:
            if pdf.page_count < 1 or pdf.is_encrypted:
                raise ValueError("Empty or encrypted PDF")
            pages = pdf.page_count
        temp.replace(target)
        return digest.hexdigest(), size, pages
    finally:
        temp.unlink(missing_ok=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "nctb-import")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    year = manifest["curriculumYear"]
    if not isinstance(year, int) or not 2020 <= year <= 2100:
        raise ValueError("Invalid year")
    books = manifest["books"]
    if not books:
        raise ValueError("Manifest has no reviewed book entries")
    if args.upload and not args.download:
        parser.error("--upload requires --download")
    api = os.getenv("SHIKKHOK_API_URL", "http://localhost:4000").rstrip("/")
    token = os.getenv("SHIKKHOK_ADMIN_TOKEN")
    if args.upload and not token:
        parser.error("Set SHIKKHOK_ADMIN_TOKEN before upload")
    keys = set()
    for b in books:
        grade, medium, slug = b["classLevel"], b["medium"], b["slug"]
        if not isinstance(grade, int) or not 1 <= grade <= 12 or medium not in ("bangla", "english"):
            raise ValueError("Invalid grade or medium")
        if not slug or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in slug):
            raise ValueError("Invalid slug")
        key = (grade, medium, slug)
        if key in keys:
            raise ValueError(f"Duplicate manifest entry: {key}")
        keys.add(key)
        if b.get("rightsReviewed") is not True:
            raise ValueError(f"Rights review required: {key}")
        if not b.get("sourcePage") or not b.get("url") or not b.get("title") or not b.get("titleBn"):
            raise ValueError(f"Missing source metadata: {key}")
        if args.upload and (not b.get("subjectId") or b.get("approvedForUpload") is not True):
            raise ValueError(f"Explicit existing subject ID and upload approval required: {key}")
        if args.upload and grade in (2, 3) and medium == "bangla":
            raise ValueError("Existing curated Class 2/3 Bangla data protected; use existing admin workflow")
    results = []
    for b in books:
        grade, medium, slug = b["classLevel"], b["medium"], b["slug"]
        target = args.output / str(year) / f"class-{grade}" / medium / f"{slug}.pdf"
        print(f"{grade}/{medium}/{slug}", flush=True)
        if not args.download:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        result = {"classLevel":grade,"medium":medium,"slug":slug,"sourcePage":b["sourcePage"],"url":b["url"]}
        try:
            checksum, size, pages = download(b["url"], target)
            result.update(status="downloaded", sha256=checksum, bytes=size, pages=pages, file=str(target))
            if args.upload:
                fields = {"title":b["title"],"titleBn":b["titleBn"],"subjectId":b["subjectId"],"classLevel":str(grade),"medium":medium,"curriculumYear":str(year),"curriculumVersion":manifest["curriculumVersion"],"edition":f"{year} NCTB"}
                with target.open("rb") as pdf:
                    response = requests.post(api + "/api/v1/admin/textbooks/upload", headers={"Authorization":f"Bearer {token}"}, data=fields, files={"file":(target.name,pdf,"application/pdf")}, timeout=(15,180))
                    response.raise_for_status()
                    result.update(status="submitted", api=envelope(response.json()))
        except Exception as exc:
            result.update(status="failed", error=type(exc).__name__ + ": " + str(exc))
        results.append(result)
        report = args.output / f"report-{year}.json"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    if any(r["status"] == "failed" for r in results):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
