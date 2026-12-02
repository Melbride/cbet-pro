"""
bulk_ingest_drive.py
--------------------
Streams every CDACC PDF from a shared Google Drive folder directly into RAM
and ingests it via the existing engine pipeline — no files are written to disk.

Usage (run from the backend/ directory):
    python -m scripts.bulk_ingest_drive --folder-id <DRIVE_FOLDER_ID>

Or set env var and omit the flag:
    DRIVE_FOLDER_ID=...  python -m scripts.bulk_ingest_drive

Requires credentials.json (OAuth2 Desktop app) in the backend/ directory.
On first run a browser window will open for you to log in once.
A token.json is then saved so future runs need no browser.
"""

import argparse
import io
import os
import re
import sys
from contextlib import contextmanager
from unittest.mock import patch

import pymupdf
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

# ---------------------------------------------------------------------------
# Engine imports (catalog.py, unit_detector.py, pdf_slicer.py live here)
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))  # backend/ on path
from engine.unit_detector import build_units
from engine.pdf_slicer import slice_unit
from engine.catalog import check_unit
from engine.db import save_unit

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SKIP_KEYWORDS = ("training schedules", "mentoring tools")

LEVEL_RE = re.compile(r"/(\d)/[A-Z]", re.IGNORECASE)   # e.g. /4/MA  /5/A

PDF_MIME   = "application/pdf"
FOLDER_MIME = "application/vnd.google-apps.folder"

# ---------------------------------------------------------------------------
# Google Drive helpers
# ---------------------------------------------------------------------------

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
_BASE_DIR = os.path.dirname(os.path.dirname(__file__))  # backend/


def make_drive_client():
    """Return an OAuth2-authenticated Drive v3 service.
    Opens a browser on first run to log in; saves token.json for future runs.
    """
    creds = None
    token_path = os.path.join(_BASE_DIR, "token.json")
    creds_path = os.path.join(_BASE_DIR, "credentials.json")

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as f:
            f.write(creds.to_json())

    return build("drive", "v3", credentials=creds, cache_discovery=False)


OS_RE = re.compile(r"occupational\s+standard|\bOS\b", re.IGNORECASE)


def _is_os_file(name: str) -> bool:
    """True if the filename indicates an Occupational Standard PDF."""
    return bool(OS_RE.search(name))


def _should_skip(name: str) -> bool:
    low = name.lower()
    return any(kw in low for kw in SKIP_KEYWORDS)


def _detect_cycle(folder_name: str) -> str | None:
    low = folder_name.lower()
    if "cycle 4" in low or "(mb)" in low:
        return "Cycle 4"
    if "cycle 3" in low or "(ma)" in low:
        return "Cycle 3"
    return None


def _detect_level(text: str) -> str | None:
    """Extract level from a filename or unit code, e.g. /4/MA -> 'Level 4'."""
    m = LEVEL_RE.search(text)
    return f"Level {m.group(1)}" if m else None


def list_pdfs_recursive(drive, folder_id: str, cycle: str | None = None) -> list[dict]:
    """
    Walk the folder tree and return a flat list of PDF file records.
    Each record: {id, name, cycle, level}
    Folders/files matching SKIP_KEYWORDS are silently skipped.
    Non-PDF, non-folder items (Docs, Sheets, shortcuts) emit a warning and are skipped.
    """
    results = []
    page_token = None

    while True:
        resp = drive.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken, files(id, name, mimeType)",
            pageToken=page_token,
            pageSize=200,
        ).execute()

        for item in resp.get("files", []):
            name = item["name"]
            mime = item["mimeType"]

            if _should_skip(name):
                continue

            if mime == FOLDER_MIME:
                child_cycle = _detect_cycle(name) or cycle
                results.extend(list_pdfs_recursive(drive, item["id"], child_cycle))

            elif mime == PDF_MIME:
                results.append({
                    "id":    item["id"],
                    "name":  name,
                    "cycle": cycle,
                    "level": _detect_level(name),
                })

            else:
                # Google Docs, Sheets, shortcuts, etc. — warn and move on
                print(f"  [SKIP] '{name}' is not a PDF (mimeType: {mime})")

        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return results


def download_to_memory(drive, file_id: str) -> io.BytesIO:
    """Download a Drive file into a BytesIO buffer without touching disk."""
    request = drive.files().get_media(fileId=file_id)
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, request, chunksize=4 * 1024 * 1024)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    buf.seek(0)
    return buf

# ---------------------------------------------------------------------------
# PyMuPDF patch — the core of in-memory ingestion
# ---------------------------------------------------------------------------

@contextmanager
def patch_pymupdf_for_stream(pdf_bytes: bytes):
    """
    Temporarily replace pymupdf.open so that every call made by the engine
    (build_units, slice_pages, etc.) opens a *fresh* Document from the same
    in-memory bytes instead of trying to read a file path from disk.

    A fresh Document is returned on every call because the engine calls
    pymupdf.open() four times across build_units + slice_unit, and each
    call does doc.close() at the end — reusing one Document would fail.
    """
    real_open = pymupdf.open

    def open_from_bytes(*args, **kwargs):
        # If called with a positional path string (the normal engine call),
        # ignore it and open from our in-memory bytes instead.
        # If called with stream= already (e.g. future-proofing), pass through.
        if kwargs.get("stream") is None and not kwargs.get("filetype"):
            return real_open(stream=pdf_bytes, filetype="pdf")
        return real_open(*args, **kwargs)

    # Patch in all three modules that call pymupdf.open directly
    with patch("pymupdf.open", side_effect=open_from_bytes), \
         patch("engine.unit_detector.pymupdf.open", side_effect=open_from_bytes), \
         patch("engine.pdf_slicer.pymupdf.open",    side_effect=open_from_bytes):
        yield

# ---------------------------------------------------------------------------
# Ingestion logic (mirrors catalog.ingest_pdf but works with a byte stream)
# ---------------------------------------------------------------------------

_SENTINEL = "__STREAM__"   # fake path passed to engine functions under the patch


def ingest_stream(pdf_bytes: bytes, cycle: str | None, level: str | None,
                  source_file: str) -> dict:
    """
    Run the full ingest pipeline on an in-memory PDF.
    Returns the same report dict as catalog.ingest_pdf.
    """
    with patch_pymupdf_for_stream(pdf_bytes):
        found = build_units(_SENTINEL)

    report = {
        "added":       [],
        "already_there": [],
        "skipped":     [],
        "warnings":    found["warnings"],
    }

    for item in found["units"]:
        entry = {"unit_code": item["unit_code"], "unit_title": item["unit_title"]}

        # Detect level from unit code if filename didn't give us one
        unit_level = level or _detect_level(item["unit_code"])

        try:
            with patch_pymupdf_for_stream(pdf_bytes):
                unit = slice_unit(_SENTINEL, item["unit_code"])
        except ValueError as err:
            report["skipped"].append({**entry, "reason": str(err)})
            continue

        reason = check_unit(unit)
        if reason:
            report["skipped"].append({**entry, "reason": reason})
            continue

        row, created = save_unit(unit, level=unit_level, cycle=cycle,
                                 source_file=source_file,
                                 is_os=_is_os_file(source_file))
        report["added" if created else "already_there"].append(entry)

    return report

# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Bulk-ingest CDACC PDFs from Google Drive")
    parser.add_argument("--folder-id", default=os.getenv("DRIVE_FOLDER_ID"),
                        help="Google Drive folder ID (or set DRIVE_FOLDER_ID env var)")
    args = parser.parse_args()

    if not args.folder_id:
        sys.exit("ERROR: Provide --folder-id or set DRIVE_FOLDER_ID env var.")

    drive = make_drive_client()

    print("Scanning Google Drive folder…")
    pdfs = list_pdfs_recursive(drive, args.folder_id)
    total = len(pdfs)
    print(f"Found {total} PDF(s) to process.\n")

    grand = {"added": 0, "already_there": 0, "skipped": 0, "warnings": 0}

    for i, pdf_info in enumerate(pdfs, start=1):
        name  = pdf_info["name"]
        cycle = pdf_info["cycle"]
        level = pdf_info["level"]
        prefix = f"[{i}/{total}]"

        print(f"{prefix} Downloading  {name}  (cycle={cycle}, level={level})")

        try:
            buf = download_to_memory(drive, pdf_info["id"])
            pdf_bytes = buf.read()
        except Exception as err:
            print(f"{prefix} DOWNLOAD ERROR — {err}")
            grand["skipped"] += 1
            continue

        try:
            report = ingest_stream(pdf_bytes, cycle=cycle, level=level, source_file=name)
        except Exception as err:
            print(f"{prefix} INGEST ERROR  — {err}")
            grand["skipped"] += 1
            continue

        added    = len(report["added"])
        existing = len(report["already_there"])
        skipped  = len(report["skipped"])
        warns    = len(report["warnings"])

        print(f"{prefix} Done  →  Added {added}  |  Already existed {existing}"
              f"  |  Skipped {skipped}  |  Warnings {warns}")

        if report["warnings"]:
            for w in report["warnings"]:
                print(f"         ⚠  {w}")
        if report["skipped"]:
            for s in report["skipped"]:
                print(f"         ✗  {s['unit_code']} — {s['reason']}")

        grand["added"]        += added
        grand["already_there"] += existing
        grand["skipped"]      += skipped
        grand["warnings"]     += warns

    print("\n" + "=" * 60)
    print(f"TOTAL  →  Added {grand['added']}  |  Already existed {grand['already_there']}"
          f"  |  Skipped {grand['skipped']}  |  Warnings {grand['warnings']}")
    print("=" * 60)


if __name__ == "__main__":
    main()
