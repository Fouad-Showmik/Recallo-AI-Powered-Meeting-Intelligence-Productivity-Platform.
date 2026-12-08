import re

DEFAULT_CHUNK_SIZE = 3000
DEFAULT_CHUNK_OVERLAP = 300


# Normalize transcript formatting without removing
# speaker labels or meaningful paragraph boundaries.
def normalize_transcript(transcript: str):

    if not isinstance(transcript, str):
        raise TypeError("Transcript must be a string.")

    transcript = transcript.replace("\ufeff", "")
    transcript = transcript.replace("\r\n", "\n")
    transcript = transcript.replace("\r", "\n")

    lines = []

    for line in transcript.split("\n"):
        line = re.sub(r"[ \t]+", " ", line)
        lines.append(line.strip())

    normalized = "\n".join(lines)

    # Prevent excessive empty lines.
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)

    return normalized.strip()


# Split a transcript into overlapping chunks.
# Chunk boundaries prefer paragraph and word boundaries.
# Overlap preserves context between consecutive chunks.


def chunk_transcript(
    transcript: str,
    max_chars: int = DEFAULT_CHUNK_SIZE,
    overlap_chars: int = DEFAULT_CHUNK_OVERLAP,
):

    if max_chars <= 0:
        raise ValueError("max_chars must be positive.")

    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError(
            "overlap_chars must be non-negative and smaller " "than max_chars."
        )

    normalized = normalize_transcript(transcript)

    if not normalized:
        return []

    chunks: list[str] = []
    text_length = len(normalized)
    start = 0

    while start < text_length:

        hard_end = min(start + max_chars, text_length)
        end = hard_end

        if hard_end < text_length:
            search_start = start + (max_chars // 2)

            # Prefer paragraph boundaries.
            boundary = normalized.rfind(
                "\n",
                search_start,
                hard_end,
            )

            # Otherwise prefer word boundaries.
            if boundary == -1:
                boundary = normalized.rfind(
                    " ",
                    search_start,
                    hard_end,
                )

            if boundary > start:
                end = boundary

        chunk = normalized[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_length:
            break

        # Calculate the next starting position with overlap.
        next_start = max(
            start + 1,
            end - overlap_chars,
        )

        # Avoid beginning in the middle of a word.
        while next_start > start and not normalized[next_start - 1].isspace():
            next_start -= 1

        while next_start < text_length and normalized[next_start].isspace():
            next_start += 1

        if next_start <= start:
            next_start = end

        start = next_start

    return chunks
