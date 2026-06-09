"""Extract the Introduction section from a BRS Word document."""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _extract_paragraphs(docx_path: str | Path) -> list[str]:
    with zipfile.ZipFile(docx_path) as archive:
        document_xml = archive.read("word/document.xml")

    root = ET.fromstring(document_xml)
    paragraphs: list[str] = []

    for paragraph in root.iter(f"{W_NS}p"):
        parts: list[str] = []
        for text_node in paragraph.iter(f"{W_NS}t"):
            if text_node.text:
                parts.append(text_node.text)
            if text_node.tail:
                parts.append(text_node.tail)
        if parts:
            paragraphs.append("".join(parts))

    return paragraphs


def _is_toc_line(text: str) -> bool:
    """Table-of-contents entries often end with a page number."""
    return bool(re.search(r"\d+$", text.strip())) and re.match(
        r"^\d+(\.\d+)*\s", text.strip()
    )


def _find_section_bounds(paragraphs: list[str]) -> tuple[int, int]:
    start = None
    end = len(paragraphs)

    for index, text in enumerate(paragraphs):
        normalized = text.strip()
        if start is None and re.match(
            r"^1\.?\s*Introduction and High-Level Requirement\s*$",
            normalized,
            re.IGNORECASE,
        ):
            start = index
            continue

        if start is not None and re.match(
            r"^2\.?\s*Requirement Description\s*$",
            normalized,
            re.IGNORECASE,
        ):
            end = index
            break

    if start is None:
        raise ValueError(
            "Could not find '1. Introduction and High-Level Requirement' in the BRS document."
        )

    return start, end


def extract_introduction(docx_path: str | Path) -> str:
    paragraphs = _extract_paragraphs(docx_path)
    start, end = _find_section_bounds(paragraphs)
    section = paragraphs[start:end]

    cleaned_lines: list[str] = []
    for line in section:
        stripped = line.strip()
        if not stripped:
            continue
        if _is_toc_line(stripped):
            continue
        cleaned_lines.append(stripped)

    if not cleaned_lines:
        raise ValueError("Introduction section is empty in the BRS document.")

    return "\n".join(cleaned_lines)


def extract_document_name(docx_path: str | Path) -> str | None:
    paragraphs = _extract_paragraphs(docx_path)
    for line in paragraphs[:10]:
        match = re.match(r"Document Name:\s*(.+)", line.strip(), re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None
