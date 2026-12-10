"""Secure resume text extraction for PDF, DOCX, and TXT uploads."""

import io
from pathlib import Path

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.exceptions import JobTrackError

MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx", ".txt"}
ALLOWED_RESUME_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "application/octet-stream",  # Some browsers send generic octet-stream for .docx
}


def validate_resume_upload(filename: str, mime_type: str, content: bytes) -> str:
    """Validate extension, size, and non-empty payload; return normalized extension."""
    if not filename:
        raise JobTrackError("Resume filename is required.", code="invalid_file")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_RESUME_EXTENSIONS:
        raise JobTrackError(
            "Unsupported file format. Only PDF, DOCX, and TXT resumes are allowed.",
            code="unsupported_file_type",
        )

    if mime_type and mime_type.lower() not in ALLOWED_RESUME_MIME_TYPES:
        raise JobTrackError(
            f"Unsupported MIME type '{mime_type}'. Upload a valid PDF, DOCX, or TXT file.",
            code="unsupported_mime_type",
        )

    if not content:
        raise JobTrackError("Uploaded resume file is empty.", code="empty_file")

    if len(content) > MAX_RESUME_BYTES:
        raise JobTrackError(
            "Resume exceeds maximum allowed size of 5 MB.",
            code="file_too_large",
            status_code=413,
        )

    if ext == ".pdf" and not content.lstrip().startswith(b"%PDF"):
        raise JobTrackError("File content is not a valid PDF document.", code="invalid_pdf")

    if ext == ".docx" and not content.startswith(b"PK"):
        raise JobTrackError("File content is not a valid DOCX document.", code="invalid_docx")

    return ext


def extract_resume_text(content: bytes, extension: str) -> str:
    """Extract sanitized plain text from PDF, DOCX, or TXT bytes."""
    ext = extension.lower()
    raw_text = ""

    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            pages = [page.extract_text() or "" for page in reader.pages]
            raw_text = "\n".join(pages)
        except PdfReadError as exc:
            raise JobTrackError(
                "Could not read PDF resume. Ensure the PDF is not encrypted or corrupted.",
                code="pdf_parse_error",
            ) from exc

    elif ext == ".docx":
        try:
            doc = Document(io.BytesIO(content))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            table_cells = [
                cell.text.strip()
                for table in doc.tables
                for row in table.rows
                for cell in row.cells
                if cell.text.strip()
            ]
            raw_text = "\n".join([*paragraphs, *table_cells])
        except (PackageNotFoundError, ValueError) as exc:
            raise JobTrackError(
                "Could not read DOCX resume. Ensure it is a valid Word document.",
                code="docx_parse_error",
            ) from exc

    elif ext == ".txt":
        raw_text = content.decode("utf-8", errors="replace")

    else:
        raise JobTrackError("Unsupported file extension.", code="unsupported_file_type")

    sanitized = raw_text.replace("\x00", "").strip()
    if not sanitized:
        raise JobTrackError(
            "No readable text could be extracted from the uploaded resume.",
            code="no_extractable_text",
        )
    return sanitized
