"""Keep paragraph boundaries while preparing windows for graph extraction."""
from ..utils.file_parser import FileParser


class TextProcessor:
    extract_from_files = staticmethod(FileParser.extract_from_multiple)

    @staticmethod
    def preprocess_text(text):
        lines = []
        for line in text.splitlines():
            if line.strip() or (lines and lines[-1]):
                lines.append(line.strip())
        return "\n".join(lines).strip()

    @staticmethod
    def split_text(text, chunk_size=500, overlap=50):
        if not 0 <= overlap < chunk_size:
            raise ValueError("Overlap must be smaller than the window")
        windows = []
        start = 0
        while start < len(text):
            end = min(len(text), start + chunk_size)
            if end != len(text):
                floor = start + max(chunk_size // 2, overlap + 1)
                boundary = max(text.rfind(mark, floor, end) for mark in "\n。！？.!?")
                if boundary >= floor:
                    end = boundary + 1
            windows.append(text[start:end])
            if end >= len(text):
                break
            start = end - overlap
        return windows
