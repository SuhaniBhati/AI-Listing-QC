"""Parses a Markdown product listing into structured sections.

The parser is intentionally lenient: it does not require a fixed
Markdown structure and handles missing sections gracefully.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.exceptions import ParseError
from app.utils.text_utils import normalize_whitespace


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class ListingSection:
    """A single parsed section from the Markdown listing."""
    name: str            # canonical section key (e.g. "title", "about_this_item")
    heading: str         # original heading text
    content: str         # raw section text
    start_line: int = 0  # for location tracking


@dataclass
class ParsedListing:
    """The result of parsing a Markdown product listing."""
    raw_content: str
    title: str = ""
    sections: dict[str, ListingSection] = field(default_factory=dict)
    price_info: dict[str, Any] = field(default_factory=dict)
    bullet_features: list[str] = field(default_factory=list)

    def get_section_text(self, key: str) -> str:
        """Return the text content of a section, or empty string if missing."""
        sec = self.sections.get(key)
        if not sec and key == "specifications":
            sec = self.sections.get("technical_details")
        elif not sec and key == "technical_details":
            sec = self.sections.get("specifications")
        return sec.content if sec else ""

    def find_quote_location(self, quote: str) -> dict[str, str]:
        """Return {section, quote} for the first section containing the quote."""
        from app.utils.text_utils import strip_markdown_inline
        q = strip_markdown_inline(quote).lower()
        for key, sec in self.sections.items():
            if q in strip_markdown_inline(sec.content).lower():
                return {"section": key, "quote": quote}
        return {"section": "unknown", "quote": quote}


# ---------------------------------------------------------------------------
# Section name normalisation map
# ---------------------------------------------------------------------------

SECTION_ALIASES: dict[str, str] = {
    "about this item": "about_this_item",
    "about": "about_this_item",
    "features": "about_this_item",
    "key features": "about_this_item",
    "highlights": "about_this_item",
    "product description": "description",
    "description": "description",
    "product details": "product_details",
    "technical details": "technical_details",
    "specifications": "technical_details",
    "in the box": "in_the_box",
    "what's in the box": "in_the_box",
    "box contents": "in_the_box",
    "included in box": "in_the_box",
    "warranty": "warranty",
    "warranty information": "warranty",
    "price": "price",
    "pricing": "price",
    "offer": "price",
}


def _normalize_section_name(heading: str) -> str:
    """Map a heading string to a canonical section key."""
    h = heading.strip().lower().rstrip(":")
    return SECTION_ALIASES.get(h, h.replace(" ", "_"))


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

class ListingParser:
    """Parses a Markdown product listing into a ParsedListing."""

    def parse(self, content: str) -> ParsedListing:
        if not content or not content.strip():
            raise ParseError("Listing content is empty.")

        lines = content.split("\n")
        result = ParsedListing(raw_content=content)

        # --- Extract title from first H1 ---
        result.title = self._extract_title(lines)

        # --- Split into sections ---
        result.sections = self._split_into_sections(lines)

        # --- Extract price info ---
        result.price_info = self._extract_price_info(content)

        # --- Extract bullet features ---
        result.bullet_features = self._extract_bullets(content)

        return result

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _extract_title(self, lines: list[str]) -> str:
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("# "):
                return stripped[2:].strip()
        # Fallback: first non-empty line
        for line in lines:
            if line.strip():
                return line.strip()
        return ""

    def _split_into_sections(self, lines: list[str]) -> dict[str, ListingSection]:
        """Split the listing into sections based on ## headings."""
        sections: dict[str, ListingSection] = {}
        current_heading = "title"
        current_content_lines: list[str] = []
        start_line = 0

        def _flush(heading: str, content_lines: list[str], line_no: int) -> None:
            key = _normalize_section_name(heading)
            text = "\n".join(content_lines).strip()
            # Keep the first occurrence of a section
            if key not in sections and text:
                sections[key] = ListingSection(
                    name=key,
                    heading=heading,
                    content=text,
                    start_line=line_no,
                )

        for i, line in enumerate(lines):
            # Detect H2 / H3 headings as section boundaries
            m = re.match(r"^#{2,3}\s+(.+)$", line)
            if m:
                _flush(current_heading, current_content_lines, start_line)
                current_heading = m.group(1).strip()
                current_content_lines = []
                start_line = i
            else:
                current_content_lines.append(line)

        _flush(current_heading, current_content_lines, start_line)

        # Keep only the actual title line(s) in sections["title"] and move price lines to sections["price"]
        if "title" in sections:
            title_content = sections["title"].content
            if not title_content.strip():
                del sections["title"]
            else:
                price_lines = [
                    ln for ln in title_content.split("\n")
                    if re.search(r"(?:mrp|price|save|%\s*off|[₹$£€]\s*\d)", ln, re.IGNORECASE)
                    and not ln.strip().startswith("# ")
                ]
                if price_lines and "price" not in sections:
                    sections["price"] = ListingSection(
                        name="price",
                        heading="Price",
                        content="\n".join(price_lines).strip(),
                        start_line=1,
                    )
                # Strip price lines and leading '# ' from title section
                clean_title_lines = [
                    re.sub(r"^#\s+", "", ln)
                    for ln in title_content.split("\n")
                    if ln not in price_lines and not re.match(r"^(?:inclusive of all taxes)\s*$", ln.strip(), re.IGNORECASE)
                ]
                cleaned_title = "\n".join(clean_title_lines).strip()
                if cleaned_title:
                    sections["title"].content = cleaned_title

        return sections

    def _extract_price_info(self, content: str) -> dict[str, Any]:
        """Extract MRP and selling price from common Markdown patterns."""
        info: dict[str, Any] = {}

        # Pattern: MRP ₹3,999 or MRP: 3999 or Original Price: ₹3,999
        mrp_patterns = [
            r"(?:mrp|original price|list price)[:\s]+[₹$£€]?\s*([\d,]+)",
            r"~~[₹$£€]?\s*([\d,]+)~~",  # strikethrough = MRP
        ]
        for pat in mrp_patterns:
            m = re.search(pat, content, re.IGNORECASE)
            if m:
                info["mrp"] = float(m.group(1).replace(",", ""))
                break

        # Pattern: ₹2,799 or Selling Price: ₹2,799 (ignore strikethrough MRP prices)
        content_no_strike = re.sub(r"~~[^~]+~~", "", content)
        sell_patterns = [
            r"(?:selling price|sale price|offer price|our price)[:\s]+[₹$£€]?\s*([\d,]+)",
            r"(?<!\d)[₹$£€]\s*([\d,]+)(?!\s*(?:mrp|original))",
        ]
        for pat in sell_patterns:
            m = re.search(pat, content_no_strike, re.IGNORECASE)
            if m:
                info["selling_price"] = float(m.group(1).replace(",", ""))
                break

        # Discount percentage claimed in listing
        disc_m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*off", content, re.IGNORECASE)
        if disc_m:
            info["claimed_discount_pct"] = float(disc_m.group(1))

        return info

    def _extract_bullets(self, content: str) -> list[str]:
        """Extract all bullet-point lines from the Markdown."""
        bullets = []
        for line in content.split("\n"):
            stripped = line.strip()
            if re.match(r"^[-*•]\s+.+", stripped):
                bullets.append(stripped.lstrip("-*• ").strip())
        return bullets


# Module-level singleton
listing_parser = ListingParser()
