"""Text utility helpers."""

import re


def normalize_whitespace(text: str) -> str:
    """Collapse multiple whitespace characters into a single space."""
    return re.sub(r"\s+", " ", text).strip()


def strip_markdown_inline(text: str) -> str:
    """Remove common inline Markdown formatting (**, *, __, `) for plain-text matching."""
    cleaned = re.sub(r"[*_`~]+", "", text)
    return normalize_whitespace(cleaned)


def quote_exists_in_text(quote: str, full_text: str, min_overlap: int = 10) -> bool:
    """Return True if quote appears in full_text on word boundaries within a single line/bullet."""
    q = strip_markdown_inline(quote).lower()
    if not q:
        return False

    # Check line-by-line (never allow a quote to span across bullets or lines)
    for raw_line in full_text.split("\n"):
        line_clean = strip_markdown_inline(raw_line).lower()
        if not line_clean:
            continue
        idx = line_clean.find(q)
        if idx == -1 and len(q) > 60:
            idx = line_clean.find(q[:60])
            q_match_len = 60
        else:
            q_match_len = len(q)

        if idx != -1:
            # Verify word boundaries at start and end when alphanumeric
            before_ok = (idx == 0) or not line_clean[idx - 1].isalnum() or not q[0].isalnum()
            end_pos = idx + q_match_len
            after_ok = (end_pos >= len(line_clean)) or not line_clean[end_pos].isalnum() or not q[q_match_len - 1].isalnum()
            if before_ok and after_ok:
                return True

    return False
