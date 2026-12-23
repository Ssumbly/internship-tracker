"""Text chunking for the retrieval index.

Splits a document into overlapping character windows so a long notes field
can match a query on any part of it, while short documents stay one chunk.
"""


def chunk_text(text: str, max_chars: int = 400, overlap: int = 80) -> list[str]:
    """Split ``text`` into chunks of at most ``max_chars`` characters.

    Consecutive chunks share ``overlap`` characters. Whitespace is collapsed
    first so stored notes with newlines index cleanly. Empty text yields no
    chunks.
    """
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must be >= 0 and < max_chars")

    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    chunks: list[str] = []
    step = max_chars - overlap
    start = 0
    while start < len(cleaned):
        chunks.append(cleaned[start : start + max_chars])
        if start + max_chars >= len(cleaned):
            break
        start += step
    return chunks
