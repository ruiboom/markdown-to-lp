"""
Markdown to LivePerson Structured Content converter.

Converts a Markdown string into a LivePerson Structured Content JSON object
that can be sent via the LivePerson Messaging API.

LivePerson element types used:
  - "vertical" / "horizontal" layouts
  - "text" elements (with style: bold, italic, size, color)
  - "button" elements (with click actions: link, publishText)
  - "image" elements
  - "carousel" for top-level horizontal card sequences (optional)

Reference: https://developers.liveperson.com/getting-started-with-rich-messaging-introduction.html
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Inline parsing helpers
# ---------------------------------------------------------------------------

@dataclass
class TextRun:
    """A contiguous run of text with uniform styling."""
    text: str
    bold: bool = False
    italic: bool = False
    link: str | None = None


def _parse_inline(text: str) -> list[TextRun]:
    """Parse inline markdown (bold, italic, links, inline code) into TextRuns."""
    runs: list[TextRun] = []

    # Regex that captures:
    #  1. images: ![alt](url)
    #  2. links: [text](url)
    #  3. bold+italic: ***text*** or ___text___
    #  4. bold: **text** or __text__
    #  5. italic: *text* or _text_
    #  6. inline code: `code`
    #  7. plain text
    pattern = re.compile(
        r"!\[([^\]]*)\]\(([^)]+)\)"       # group 1,2: image alt, url
        r"|"
        r"\[([^\]]+)\]\(([^)]+)\)"        # group 3,4: link text, url
        r"|"
        r"\*\*\*(.+?)\*\*\*"             # group 5: bold+italic
        r"|"
        r"___(.+?)___"                    # group 6: bold+italic (underscore)
        r"|"
        r"\*\*(.+?)\*\*"                 # group 7: bold
        r"|"
        r"__(.+?)__"                      # group 8: bold (underscore)
        r"|"
        r"\*(.+?)\*"                      # group 9: italic
        r"|"
        r"_(.+?)_"                        # group 10: italic (underscore)
        r"|"
        r"`([^`]+)`"                      # group 11: inline code
        r"|"
        r"((?:(?!\*\*\*|___|\*\*|__|\*|_|`|!\[|\[).)+)"  # group 12: plain text
    )

    for m in pattern.finditer(text):
        if m.group(1) is not None or m.group(2) is not None:
            # Image — we'll handle at block level; inline images become text placeholder
            runs.append(TextRun(text=m.group(1) or "", bold=False, italic=True))
        elif m.group(3) is not None:
            runs.append(TextRun(text=m.group(3), link=m.group(4)))
        elif m.group(5) is not None:
            runs.append(TextRun(text=m.group(5), bold=True, italic=True))
        elif m.group(6) is not None:
            runs.append(TextRun(text=m.group(6), bold=True, italic=True))
        elif m.group(7) is not None:
            runs.append(TextRun(text=m.group(7), bold=True))
        elif m.group(8) is not None:
            runs.append(TextRun(text=m.group(8), bold=True))
        elif m.group(9) is not None:
            runs.append(TextRun(text=m.group(9), italic=True))
        elif m.group(10) is not None:
            runs.append(TextRun(text=m.group(10), italic=True))
        elif m.group(11) is not None:
            runs.append(TextRun(text=m.group(11), bold=False, italic=False))
        elif m.group(12) is not None:
            runs.append(TextRun(text=m.group(12)))

    return runs


# ---------------------------------------------------------------------------
# Block-level parsing
# ---------------------------------------------------------------------------

@dataclass
class Block:
    """Base class for parsed markdown blocks."""
    pass


@dataclass
class HeadingBlock(Block):
    level: int  # 1-6
    text: str


@dataclass
class ParagraphBlock(Block):
    text: str


@dataclass
class ImageBlock(Block):
    alt: str
    url: str


@dataclass
class LinkBlock(Block):
    """A standalone link (paragraph that is just a link)."""
    text: str
    url: str


@dataclass
class ListBlock(Block):
    ordered: bool
    items: list[str]


@dataclass
class CodeBlock(Block):
    language: str
    code: str


@dataclass
class HorizontalRuleBlock(Block):
    pass


@dataclass
class BlockquoteBlock(Block):
    text: str


def _parse_blocks(markdown: str) -> list[Block]:
    """Parse markdown text into a list of blocks."""
    lines = markdown.split("\n")
    blocks: list[Block] = []
    i = 0

    while i < len(lines):
        line = lines[i]

        # Blank line
        if not line.strip():
            i += 1
            continue

        # Fenced code block
        if line.strip().startswith("```"):
            lang = line.strip().removeprefix("```").strip()
            code_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing ```
            blocks.append(CodeBlock(language=lang, code="\n".join(code_lines)))
            continue

        # Horizontal rule: --- or *** or ___ (at least 3 chars, possibly with spaces)
        if re.match(r"^\s*([-*_])\s*\1\s*\1[\s\1]*$", line):
            blocks.append(HorizontalRuleBlock())
            i += 1
            continue

        # Heading: # Heading text
        heading_match = re.match(r"^(#{1,6})\s+(.+)$", line.strip())
        if heading_match:
            level = len(heading_match.group(1))
            blocks.append(HeadingBlock(level=level, text=heading_match.group(2).strip()))
            i += 1
            continue

        # Image on its own line: ![alt](url)
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", line.strip())
        if img_match:
            blocks.append(ImageBlock(alt=img_match.group(1), url=img_match.group(2)))
            i += 1
            continue

        # Blockquote
        if line.strip().startswith(">"):
            quote_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            blocks.append(BlockquoteBlock(text="\n".join(quote_lines)))
            continue

        # Unordered list: - item or * item or + item
        ul_match = re.match(r"^(\s*)([-*+])\s+(.+)$", line)
        if ul_match:
            items: list[str] = []
            while i < len(lines):
                item_match = re.match(r"^\s*[-*+]\s+(.+)$", lines[i])
                if item_match:
                    items.append(item_match.group(1))
                    i += 1
                else:
                    break
            blocks.append(ListBlock(ordered=False, items=items))
            continue

        # Ordered list: 1. item
        ol_match = re.match(r"^\s*\d+\.\s+(.+)$", line)
        if ol_match:
            items = []
            while i < len(lines):
                item_match = re.match(r"^\s*\d+\.\s+(.+)$", lines[i])
                if item_match:
                    items.append(item_match.group(1))
                    i += 1
                else:
                    break
            blocks.append(ListBlock(ordered=True, items=items))
            continue

        # Paragraph (collect consecutive non-blank, non-special lines)
        para_lines: list[str] = []
        while i < len(lines) and lines[i].strip():
            # Stop if next line is a heading, list, hr, code fence, blockquote, or image
            if re.match(r"^(#{1,6}\s|```|>\s|[-*+]\s|\d+\.\s|!\[)", lines[i].strip()):
                break
            if re.match(r"^\s*([-*_])\s*\1\s*\1[\s\1]*$", lines[i]):
                break
            para_lines.append(lines[i].strip())
            i += 1

        if para_lines:
            full_text = " ".join(para_lines)
            # Check if the paragraph is just a single link
            link_only = re.match(r"^\[([^\]]+)\]\(([^)]+)\)$", full_text.strip())
            if link_only:
                blocks.append(LinkBlock(text=link_only.group(1), url=link_only.group(2)))
            else:
                blocks.append(ParagraphBlock(text=full_text))

    return blocks


# ---------------------------------------------------------------------------
# LivePerson element builders
# ---------------------------------------------------------------------------

HEADING_SIZES: dict[int, str] = {1: "large", 2: "large", 3: "medium", 4: "medium", 5: "small", 6: "small"}
HEADING_COLORS: dict[int, str] = {1: "#000000", 2: "#333333", 3: "#333333", 4: "#555555", 5: "#555555", 6: "#777777"}


def _make_text_element(text: str, *, bold: bool = False, italic: bool = False,
                       size: str = "small", color: str = "#000000") -> dict[str, Any]:
    style: dict[str, Any] = {"bold": bold, "size": size}
    if italic:
        style["italic"] = True
    if color != "#000000":
        style["color"] = color
    elem: dict[str, Any] = {
        "type": "text",
        "text": text,
        "tooltip": text,
    }
    if any(v for k, v in style.items() if k != "size") or size != "small":
        elem["style"] = style
    return elem


def _make_button_element(title: str, url: str) -> dict[str, Any]:
    return {
        "type": "button",
        "title": title,
        "tooltip": title,
        "click": {
            "actions": [
                {"type": "link", "uri": url},
                {"type": "publishText", "text": title},
            ]
        },
    }


def _make_image_element(url: str, tooltip: str = "") -> dict[str, Any]:
    return {
        "type": "image",
        "url": url,
        "tooltip": tooltip or "image",
    }


def _inline_runs_to_elements(runs: list[TextRun], *, size: str = "small",
                              color: str = "#000000") -> list[dict[str, Any]]:
    """Convert a list of TextRuns into LP elements (text or button)."""
    elements: list[dict[str, Any]] = []
    for run in runs:
        if run.link:
            elements.append(_make_button_element(run.text, run.link))
        else:
            elements.append(_make_text_element(
                run.text, bold=run.bold, italic=run.italic, size=size, color=color,
            ))
    return elements


def _has_inline_formatting(text: str) -> bool:
    """Check if text contains inline markdown formatting."""
    return bool(re.search(r"\*\*|__|_[^_]|`[^`]|\[.*\]\(", text))


# ---------------------------------------------------------------------------
# Block -> LP element conversion
# ---------------------------------------------------------------------------

def _convert_heading(block: HeadingBlock) -> list[dict[str, Any]]:
    size = HEADING_SIZES.get(block.level, "small")
    color = HEADING_COLORS.get(block.level, "#000000")
    if _has_inline_formatting(block.text):
        runs = _parse_inline(block.text)
        return _inline_runs_to_elements(runs, size=size, color=color)
    return [_make_text_element(block.text, bold=True, size=size, color=color)]


def _convert_paragraph(block: ParagraphBlock) -> list[dict[str, Any]]:
    if _has_inline_formatting(block.text):
        runs = _parse_inline(block.text)
        return _inline_runs_to_elements(runs)
    return [_make_text_element(block.text)]


def _convert_image(block: ImageBlock) -> list[dict[str, Any]]:
    return [_make_image_element(block.url, block.alt)]


def _convert_link(block: LinkBlock) -> list[dict[str, Any]]:
    return [_make_button_element(block.text, block.url)]


def _convert_list(block: ListBlock) -> list[dict[str, Any]]:
    elements: list[dict[str, Any]] = []
    for idx, item in enumerate(block.items):
        prefix = f"{idx + 1}. " if block.ordered else "\u2022 "
        if _has_inline_formatting(item):
            runs = _parse_inline(item)
            # Prepend bullet/number to first run
            if runs:
                runs[0] = TextRun(
                    text=prefix + runs[0].text,
                    bold=runs[0].bold,
                    italic=runs[0].italic,
                    link=runs[0].link,
                )
            elements.extend(_inline_runs_to_elements(runs))
        else:
            elements.append(_make_text_element(prefix + item))
    return elements


def _convert_code_block(block: CodeBlock) -> list[dict[str, Any]]:
    return [_make_text_element(block.code, size="small")]


def _convert_blockquote(block: BlockquoteBlock) -> list[dict[str, Any]]:
    return [_make_text_element(f"\u201c{block.text}\u201d", italic=True)]


def _convert_horizontal_rule() -> list[dict[str, Any]]:
    return [_make_text_element("\u2500" * 20, color="#cccccc")]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def markdown_to_lp(markdown: str) -> dict[str, Any]:
    """Convert a markdown string to a LivePerson Structured Content JSON object.

    Returns a dict with ``type: "vertical"`` containing all converted elements.
    """
    blocks = _parse_blocks(markdown)
    elements: list[dict[str, Any]] = []

    for block in blocks:
        if isinstance(block, HeadingBlock):
            elements.extend(_convert_heading(block))
        elif isinstance(block, ParagraphBlock):
            elements.extend(_convert_paragraph(block))
        elif isinstance(block, ImageBlock):
            elements.extend(_convert_image(block))
        elif isinstance(block, LinkBlock):
            elements.extend(_convert_link(block))
        elif isinstance(block, ListBlock):
            elements.extend(_convert_list(block))
        elif isinstance(block, CodeBlock):
            elements.extend(_convert_code_block(block))
        elif isinstance(block, BlockquoteBlock):
            elements.extend(_convert_blockquote(block))
        elif isinstance(block, HorizontalRuleBlock):
            elements.extend(_convert_horizontal_rule())

    if not elements:
        elements = [_make_text_element("")]

    return {"type": "vertical", "elements": elements}


def markdown_to_lp_json(markdown: str, *, indent: int = 2) -> str:
    """Convert a markdown string to a LivePerson Structured Content JSON string."""
    return json.dumps(markdown_to_lp(markdown), indent=indent, ensure_ascii=False)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Read markdown from stdin or a file argument and print LP JSON to stdout."""
    if len(sys.argv) > 1:
        path = sys.argv[1]
        with open(path, encoding="utf-8") as f:
            md = f.read()
    else:
        md = sys.stdin.read()

    print(markdown_to_lp_json(md))


if __name__ == "__main__":
    main()
