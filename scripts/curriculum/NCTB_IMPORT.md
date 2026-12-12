# NCTB Class 1–12 import staging

Official 2026 catalog: https://nctb.gov.bd/pages/static-pages/695b97ffc4774958d7b70329

This is an initial import utility, not a completed textbook collection. The official catalog could not be opened to verify individual PDF links during implementation. Use the official catalog to populate a reviewed JSON manifest. Do not use unauthorized HSC publisher copies; free download does not automatically authorize commercial reuse or AI indexing.

Install in a virtual environment: `pip install requests pymupdf`.

Manifest format (replace placeholders with verified values; example is not a verified download):
```json
{
  "curriculumYear": 2026,
  "curriculumVersion": "2026-NCTB",
  "books": [
    {
      "classLevel": 1,
      "medium": "bangla",
      "slug": "primary-mathematics",
      "title": "Primary Mathematics",
      "titleBn": "প্রাথমিক গণিত",
      "sourcePage": "https://nctb.gov.bd/...",
      "url": "https://...",
      "rightsReviewed": false,
      "subjectId": "",
      "approvedForUpload": false
    }
  ]
}
```
Run from the repository:
```sh
python scripts/curriculum/import_nctb.py /path/to/manifest.json
python scripts/curriculum/import_nctb.py /path/to/manifest.json --download --output /path/outside/repo
# Only after manual curriculum and rights review, on a staging API:
# export SHIKKHOK_ADMIN_TOKEN using your secure local environment
python scripts/curriculum/import_nctb.py /path/to/manifest.json --download --upload --output /path/outside/repo
```
The existing admin upload API validates subject scope, persists the PDF and queues indexing. It publishes textbook metadata by default, so run on staging only until content is approved. The script deliberately refuses Class 2/3 Bangla uploads to protect curated content. Create or select correct subjects via the admin console first. Shared grade 9/10 and 11/12 books need explicit grade entries; never infer group or subject mappings. The 50 MiB API upload limit applies; larger PDFs need a separately reviewed storage/import path. Google Drive preview links may require a verified direct download URL. Submission does not mean indexing or teacher approval succeeded. Inspect the admin indexing status and retrieval tests before promotion. Do not commit downloaded PDF binaries or tokens.
