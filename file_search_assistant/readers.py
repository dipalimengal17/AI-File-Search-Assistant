"""Safe, read-only extraction for supported office document formats."""
from pathlib import Path
import re


class DocumentReadError(Exception):
    pass


class DocumentReader:
    def read(self, path: str | Path) -> str:
        p = Path(path)
        if not p.is_file():
            raise DocumentReadError("File is missing or inaccessible")
        ext = p.suffix.lower()
        try:
            if ext == ".txt": return self._txt(p)
            if ext == ".pdf": return self._pdf(p)
            if ext == ".docx": return self._docx(p)
            if ext == ".pptx": return self._pptx(p)
        except DocumentReadError:
            raise
        except Exception as exc:
            raise DocumentReadError(f"Could not read {ext or 'document'}: {exc}") from exc
        raise DocumentReadError(f"Unsupported file type: {ext or '(none)'}")

    @staticmethod
    def _txt(p: Path) -> str:
        data = p.read_bytes()
        for encoding in ("utf-8-sig", "utf-16", "utf-8", "cp1252"):
            try: return data.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
            except UnicodeDecodeError: pass
        return data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")

    @staticmethod
    def _pdf(p: Path) -> str:
        from pypdf import PdfReader
        reader = PdfReader(str(p), strict=False)
        if reader.is_encrypted:
            try:
                if reader.decrypt("") == 0: raise DocumentReadError("PDF is encrypted and requires a password")
            except DocumentReadError: raise
            except Exception as exc: raise DocumentReadError("PDF is encrypted and cannot be opened") from exc
        return "\n\n".join((page.extract_text() or "") for page in reader.pages)

    @staticmethod
    def _docx(p: Path) -> str:
        from docx import Document
        doc = Document(str(p)); items = [para.text for para in doc.paragraphs if para.text.strip()]
        for table in doc.tables:
            for row in table.rows: items.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(items)

    @staticmethod
    def _pptx(p: Path) -> str:
        from pptx import Presentation
        pres = Presentation(str(p)); slides = []
        for i, slide in enumerate(pres.slides, 1):
            parts = [shape.text for shape in slide.shapes if getattr(shape, "has_text_frame", False) and shape.text.strip()]
            for shape in slide.shapes:
                if getattr(shape, "has_table", False):
                    parts.extend(" | ".join(cell.text for cell in row.cells) for row in shape.table.rows)
            slides.append(f"Slide {i}\n" + "\n".join(parts))
        return "\n\n".join(slides)


def normalize_text(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text).strip()
