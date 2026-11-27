from __future__ import annotations

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile


MAX_ATTACHMENTS = 3
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 150
MAX_DOCX_EXPANDED_BYTES = 20 * 1024 * 1024
MAX_EXTRACTED_CHARS = 40_000
ALLOWED_EXTENSIONS = {".txt", ".pdf", ".docx"}


class DocumentValidationError(ValueError):
    pass


def _read_bounded(upload) -> bytes:
    size = getattr(upload, "size", None)
    if size is not None and size > MAX_FILE_BYTES:
        raise DocumentValidationError(f"{Path(upload.name).name} exceeds the 5 MB limit.")
    data = upload.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise DocumentValidationError(f"{Path(upload.name).name} exceeds the 5 MB limit.")
    return data


def _extract_pdf(data: bytes, name: str) -> str:
    if not data.startswith(b"%PDF-"):
        raise DocumentValidationError(f"{name} is not a valid PDF file.")
    try:
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise DocumentValidationError(f"{name} is password-protected and cannot be read.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise DocumentValidationError(f"{name} exceeds the {MAX_PDF_PAGES}-page limit.")
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except DocumentValidationError:
        raise
    except Exception as exc:
        raise DocumentValidationError(f"{name} could not be read as a PDF.") from exc


def _extract_docx(data: bytes, name: str) -> str:
    try:
        with ZipFile(BytesIO(data)) as archive:
            names = set(archive.namelist())
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise DocumentValidationError(f"{name} is not a valid DOCX file.")
            expanded = sum(item.file_size for item in archive.infolist())
            if expanded > MAX_DOCX_EXPANDED_BYTES:
                raise DocumentValidationError(f"{name} expands beyond the safe document limit.")
        from docx import Document

        document = Document(BytesIO(data))
        blocks = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                blocks.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(blocks)
    except DocumentValidationError:
        raise
    except Exception as exc:
        raise DocumentValidationError(f"{name} could not be read as a DOCX file.") from exc


def _extract_text(data: bytes, name: str) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentValidationError(f"{name} must be UTF-8 text.") from exc


def extract_uploaded_documents(uploads) -> list[dict]:
    uploads = list(uploads or [])
    if len(uploads) > MAX_ATTACHMENTS:
        raise DocumentValidationError(f"Attach no more than {MAX_ATTACHMENTS} documents per message.")

    documents = []
    remaining = MAX_EXTRACTED_CHARS
    for upload in uploads:
        name = Path(getattr(upload, "name", "document")).name
        extension = Path(name).suffix.lower()
        if extension not in ALLOWED_EXTENSIONS:
            raise DocumentValidationError(
                f"{name} is not supported. Upload PDF, DOCX, or TXT files."
            )
        data = _read_bounded(upload)
        if extension == ".pdf":
            text = _extract_pdf(data, name)
        elif extension == ".docx":
            text = _extract_docx(data, name)
        else:
            text = _extract_text(data, name)
        text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
        if not text:
            raise DocumentValidationError(
                f"No readable text was found in {name}. Scanned PDFs require OCR, which is not enabled yet."
            )
        if remaining <= 0:
            break
        text = text[:remaining]
        remaining -= len(text)
        documents.append({"name": name, "text": text, "characters": len(text)})
    return documents