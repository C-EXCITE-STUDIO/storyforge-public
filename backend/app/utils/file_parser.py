"""Extract a single local manuscript. Never execute embedded markup."""
from pathlib import Path


class FileParser:
    @staticmethod
    def extract_text(file_path):
        source = Path(file_path)
        ext = source.suffix.casefold()
        if ext == ".pdf":
            import pymupdf
            with pymupdf.open(source) as pdf:
                text = "\n\n".join(page.get_text() for page in pdf)
        elif ext in {".md", ".markdown", ".txt"}:
            data = source.read_bytes()
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                from charset_normalizer import from_bytes
                match = from_bytes(data).best()
                if not match:
                    raise ValueError("Save the manuscript in UTF-8")
                text = str(match)
        else:
            raise ValueError("Use PDF, Markdown or plain text")
        if not text.strip():
            raise ValueError("No readable manuscript text")
        return text

    @classmethod
    def extract_from_multiple(cls, file_paths):
        return "\n\n".join(map(cls.extract_text, file_paths))
