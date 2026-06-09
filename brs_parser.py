"""Extract purpose-of-deployment content from a BRS Word document."""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SECTION_PATTERN = re.compile(r"^(\d+\.\d+)\s+(.+)$")
TARGET_SECTIONS = ("1.1", "1.3", "2.1")
PLACEHOLDER_PATTERN = re.compile(r"^<.*updated.*>$", re.IGNORECASE)
DOC_BULLET_PATTERN = re.compile(r"^[\u2022\u25CF\u25E6\u2043\u2219\u00B7•●○◦\-–—]\s+")


@dataclass
class PurposeSection:
    number: int
    title: str
    lines: list[str]


class ParagraphInfo:
    __slots__ = ("text", "is_list_item")

    def __init__(self, text: str, is_list_item: bool = False) -> None:
        self.text = text
        self.is_list_item = is_list_item


def _paragraph_text(paragraph: ET.Element) -> str:
    parts: list[str] = []
    for text_node in paragraph.iter(f"{W_NS}t"):
        if text_node.text:
            parts.append(text_node.text)
        if text_node.tail:
            parts.append(text_node.tail)
    return "".join(parts)


def _is_list_paragraph(paragraph: ET.Element) -> bool:
    return paragraph.find(f".//{W_NS}numPr") is not None


def _extract_paragraphs(docx_path: str | Path) -> list[ParagraphInfo]:
    with zipfile.ZipFile(docx_path) as archive:
        document_xml = archive.read("word/document.xml")

    root = ET.fromstring(document_xml)
    paragraphs: list[ParagraphInfo] = []

    for paragraph in root.iter(f"{W_NS}p"):
        text = _paragraph_text(paragraph)
        if text:
            paragraphs.append(ParagraphInfo(text, _is_list_paragraph(paragraph)))

    return paragraphs


def _is_toc_line(text: str) -> bool:
    """Table-of-contents entries often end with a page number."""
    return bool(re.search(r"\d+$", text.strip())) and re.match(
        r"^\d+(\.\d+)*\s", text.strip()
    )


def _clean_section_title(title: str) -> str:
    return title.rstrip("*").strip()


def _is_placeholder(text: str) -> bool:
    return bool(PLACEHOLDER_PATTERN.match(text.strip()))


def _strip_doc_bullet_prefix(text: str) -> str:
    return DOC_BULLET_PATTERN.sub("", text.strip()).strip()


def _format_section_lines(lines: list[ParagraphInfo]) -> list[str]:
    formatted: list[str] = []
    list_counter = 0

    for paragraph in lines:
        text = _strip_doc_bullet_prefix(paragraph.text.strip())
        if not text:
            continue

        if paragraph.is_list_item:
            list_counter += 1
            formatted.append(f"{list_counter}. {text}")
            continue

        list_counter = 0
        formatted.append(text)

    return formatted


def extract_purpose_sections(docx_path: str | Path) -> list[PurposeSection]:
    """Extract sections 1.1, 1.3, and 2.1 as numbered purpose blocks."""
    paragraphs = _extract_paragraphs(docx_path)
    sections: dict[str, dict[str, object]] = {
        section: {"title": "", "lines": []} for section in TARGET_SECTIONS
    }
    current_section: str | None = None

    for paragraph in paragraphs:
        stripped = paragraph.text.strip()
        if not stripped or _is_toc_line(stripped):
            continue

        match = SECTION_PATTERN.match(stripped)
        if match:
            section_number, section_title = match.groups()
            if section_number in TARGET_SECTIONS:
                current_section = section_number
                sections[section_number]["title"] = _clean_section_title(section_title)
            else:
                current_section = None
            continue

        if current_section and not _is_placeholder(stripped):
            sections[current_section]["lines"].append(paragraph)

    purpose_sections: list[PurposeSection] = []
    for index, section_number in enumerate(TARGET_SECTIONS, start=1):
        section = sections[section_number]
        lines: list[ParagraphInfo] = section["lines"]
        title = section["title"]
        if not lines:
            continue

        purpose_sections.append(
            PurposeSection(
                number=index,
                title=title,
                lines=_format_section_lines(lines),
            )
        )

    if not purpose_sections:
        raise ValueError(
            "Could not find sections 1.1, 1.3, and 2.1 in the BRS document."
        )

    return purpose_sections


def extract_purpose_text(docx_path: str | Path) -> str:
    """Plain-text preview of numbered purpose sections."""
    blocks: list[str] = []
    for section in extract_purpose_sections(docx_path):
        blocks.append(f"{section.number}. {section.title}")
        blocks.extend(section.lines)
        blocks.append("")
    return "\n".join(blocks).strip()


def extract_introduction(docx_path: str | Path) -> str:
    """Backward-compatible alias for purpose text extraction."""
    return extract_purpose_text(docx_path)


def extract_document_name(docx_path: str | Path) -> str | None:
    paragraphs = _extract_paragraphs(docx_path)
    for paragraph in paragraphs[:10]:
        match = re.match(r"Document Name:\s*(.+)", paragraph.text.strip(), re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None
