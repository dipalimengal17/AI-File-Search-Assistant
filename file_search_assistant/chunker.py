"""Character based overlapping chunks preserve local context while bounding model input."""
import re


class TextChunker:
    def __init__(self, chunk_size: int = 400, overlap: int = 80):
        if chunk_size < 1 or overlap < 0 or overlap >= chunk_size:
            raise ValueError("chunk_size must be positive and overlap smaller than chunk_size")
        self.chunk_size, self.overlap = chunk_size, overlap

    def split(self, text: str) -> list[str]:
        text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        if not text:
            return []
        # Prefer paragraph/sentence boundaries, but hard-split long paragraphs.
        units = re.split(r"(?<=[.!?])\s+|\n\s*\n", text)
        chunks, current = [], ""
        for unit in units:
            unit = re.sub(r"\s+", " ", unit).strip()
            if not unit:
                continue
            while len(unit) > self.chunk_size:
                if current:
                    chunks.append(current)
                    current = self._tail(current)
                take = unit[: self.chunk_size].strip()
                if take:
                    chunks.append(take)
                unit = unit[max(1, self.chunk_size - self.overlap):].strip()
            candidate = f"{current} {unit}".strip()
            if len(candidate) <= self.chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = f"{self._tail(current)} {unit}".strip()
                if len(current) > self.chunk_size:
                    current = current[-self.chunk_size:]
        if current:
            chunks.append(current)
        return [c for c in chunks if c.strip()]

    def _tail(self, text: str) -> str:
        return text[-self.overlap:].strip() if self.overlap else ""
