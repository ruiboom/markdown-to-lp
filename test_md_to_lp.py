"""Tests for md_to_lp – Markdown to LivePerson Structured Content converter."""

import json
import unittest

from md_to_lp import (
    TextRun,
    _parse_blocks,
    _parse_inline,
    markdown_to_lp,
    markdown_to_lp_json,
    HeadingBlock,
    ParagraphBlock,
    ImageBlock,
    LinkBlock,
    ListBlock,
    CodeBlock,
    BlockquoteBlock,
    HorizontalRuleBlock,
)


# ── Inline parsing ────────────────────────────────────────────────────────


class TestParseInline(unittest.TestCase):
    def test_plain_text(self):
        runs = _parse_inline("hello world")
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0].text, "hello world")
        self.assertFalse(runs[0].bold)

    def test_bold(self):
        runs = _parse_inline("**bold text**")
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0].text, "bold text")
        self.assertTrue(runs[0].bold)

    def test_italic(self):
        runs = _parse_inline("*italic text*")
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0].text, "italic text")
        self.assertTrue(runs[0].italic)

    def test_bold_italic(self):
        runs = _parse_inline("***both***")
        self.assertEqual(len(runs), 1)
        self.assertTrue(runs[0].bold)
        self.assertTrue(runs[0].italic)

    def test_inline_code(self):
        runs = _parse_inline("`code`")
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0].text, "code")

    def test_link(self):
        runs = _parse_inline("[click me](https://example.com)")
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0].text, "click me")
        self.assertEqual(runs[0].link, "https://example.com")

    def test_mixed_inline(self):
        runs = _parse_inline("Hello **world** and *italic*")
        self.assertTrue(len(runs) >= 3)
        bold_runs = [r for r in runs if r.bold]
        italic_runs = [r for r in runs if r.italic]
        self.assertEqual(len(bold_runs), 1)
        self.assertEqual(bold_runs[0].text, "world")
        self.assertEqual(len(italic_runs), 1)
        self.assertEqual(italic_runs[0].text, "italic")


# ── Block parsing ─────────────────────────────────────────────────────────


class TestParseBlocks(unittest.TestCase):
    def test_heading(self):
        blocks = _parse_blocks("# Title")
        self.assertEqual(len(blocks), 1)
        self.assertIsInstance(blocks[0], HeadingBlock)
        self.assertEqual(blocks[0].level, 1)
        self.assertEqual(blocks[0].text, "Title")

    def test_h2_through_h6(self):
        for level in range(2, 7):
            md = "#" * level + " Heading"
            blocks = _parse_blocks(md)
            self.assertIsInstance(blocks[0], HeadingBlock)
            self.assertEqual(blocks[0].level, level)

    def test_paragraph(self):
        blocks = _parse_blocks("Just a paragraph.")
        self.assertEqual(len(blocks), 1)
        self.assertIsInstance(blocks[0], ParagraphBlock)
        self.assertEqual(blocks[0].text, "Just a paragraph.")

    def test_image(self):
        blocks = _parse_blocks("![alt text](https://img.png)")
        self.assertEqual(len(blocks), 1)
        self.assertIsInstance(blocks[0], ImageBlock)
        self.assertEqual(blocks[0].url, "https://img.png")
        self.assertEqual(blocks[0].alt, "alt text")

    def test_standalone_link(self):
        blocks = _parse_blocks("[Go](https://example.com)")
        self.assertEqual(len(blocks), 1)
        self.assertIsInstance(blocks[0], LinkBlock)

    def test_unordered_list(self):
        md = "- one\n- two\n- three"
        blocks = _parse_blocks(md)
        self.assertEqual(len(blocks), 1)
        self.assertIsInstance(blocks[0], ListBlock)
        self.assertFalse(blocks[0].ordered)
        self.assertEqual(len(blocks[0].items), 3)

    def test_ordered_list(self):
        md = "1. first\n2. second"
        blocks = _parse_blocks(md)
        self.assertEqual(len(blocks), 1)
        self.assertIsInstance(blocks[0], ListBlock)
        self.assertTrue(blocks[0].ordered)
        self.assertEqual(len(blocks[0].items), 2)

    def test_code_block(self):
        md = "```python\nprint('hi')\n```"
        blocks = _parse_blocks(md)
        self.assertEqual(len(blocks), 1)
        self.assertIsInstance(blocks[0], CodeBlock)
        self.assertEqual(blocks[0].language, "python")
        self.assertEqual(blocks[0].code, "print('hi')")

    def test_blockquote(self):
        md = "> Something wise"
        blocks = _parse_blocks(md)
        self.assertEqual(len(blocks), 1)
        self.assertIsInstance(blocks[0], BlockquoteBlock)
        self.assertEqual(blocks[0].text, "Something wise")

    def test_horizontal_rule(self):
        for rule in ["---", "***", "___"]:
            blocks = _parse_blocks(rule)
            self.assertIsInstance(blocks[0], HorizontalRuleBlock, f"Failed for: {rule}")

    def test_multiple_blocks(self):
        md = "# Title\n\nA paragraph.\n\n- item 1\n- item 2\n\n---\n\n> quote"
        blocks = _parse_blocks(md)
        self.assertEqual(len(blocks), 5)
        self.assertIsInstance(blocks[0], HeadingBlock)
        self.assertIsInstance(blocks[1], ParagraphBlock)
        self.assertIsInstance(blocks[2], ListBlock)
        self.assertIsInstance(blocks[3], HorizontalRuleBlock)
        self.assertIsInstance(blocks[4], BlockquoteBlock)


# ── LP conversion ─────────────────────────────────────────────────────────


class TestMarkdownToLP(unittest.TestCase):
    def test_empty_input(self):
        result = markdown_to_lp("")
        self.assertEqual(result["type"], "vertical")
        self.assertTrue(len(result["elements"]) >= 1)

    def test_heading_produces_bold_large_text(self):
        result = markdown_to_lp("# Hello")
        elems = result["elements"]
        self.assertEqual(len(elems), 1)
        self.assertEqual(elems[0]["type"], "text")
        self.assertEqual(elems[0]["text"], "Hello")
        self.assertTrue(elems[0]["style"]["bold"])
        self.assertEqual(elems[0]["style"]["size"], "large")

    def test_paragraph_produces_text_element(self):
        result = markdown_to_lp("Just some text.")
        elems = result["elements"]
        self.assertEqual(len(elems), 1)
        self.assertEqual(elems[0]["type"], "text")
        self.assertEqual(elems[0]["text"], "Just some text.")

    def test_image_produces_image_element(self):
        result = markdown_to_lp("![photo](https://img.jpg)")
        elems = result["elements"]
        self.assertEqual(len(elems), 1)
        self.assertEqual(elems[0]["type"], "image")
        self.assertEqual(elems[0]["url"], "https://img.jpg")
        self.assertEqual(elems[0]["tooltip"], "photo")

    def test_link_produces_button_element(self):
        result = markdown_to_lp("[Click here](https://example.com)")
        elems = result["elements"]
        self.assertEqual(len(elems), 1)
        self.assertEqual(elems[0]["type"], "button")
        self.assertEqual(elems[0]["title"], "Click here")
        actions = elems[0]["click"]["actions"]
        self.assertTrue(any(a["type"] == "link" for a in actions))
        self.assertTrue(any(a["type"] == "publishText" for a in actions))

    def test_unordered_list_produces_bullet_text(self):
        result = markdown_to_lp("- apple\n- banana")
        elems = result["elements"]
        self.assertEqual(len(elems), 2)
        self.assertTrue(elems[0]["text"].startswith("\u2022"))
        self.assertIn("apple", elems[0]["text"])

    def test_ordered_list_produces_numbered_text(self):
        result = markdown_to_lp("1. first\n2. second")
        elems = result["elements"]
        self.assertEqual(len(elems), 2)
        self.assertTrue(elems[0]["text"].startswith("1."))
        self.assertIn("first", elems[0]["text"])

    def test_code_block_produces_text(self):
        result = markdown_to_lp("```\ncode here\n```")
        elems = result["elements"]
        self.assertEqual(len(elems), 1)
        self.assertEqual(elems[0]["type"], "text")
        self.assertIn("code here", elems[0]["text"])

    def test_blockquote_produces_italic_text(self):
        result = markdown_to_lp("> wise words")
        elems = result["elements"]
        self.assertEqual(len(elems), 1)
        self.assertEqual(elems[0]["type"], "text")
        self.assertIn("wise words", elems[0]["text"])
        self.assertTrue(elems[0].get("style", {}).get("italic", False))

    def test_horizontal_rule_produces_separator(self):
        result = markdown_to_lp("---")
        elems = result["elements"]
        self.assertEqual(len(elems), 1)
        self.assertEqual(elems[0]["type"], "text")
        self.assertIn("\u2500", elems[0]["text"])

    def test_bold_inline_in_paragraph(self):
        result = markdown_to_lp("Hello **world**")
        elems = result["elements"]
        bold_elems = [e for e in elems if e.get("style", {}).get("bold")]
        self.assertTrue(len(bold_elems) >= 1)
        self.assertEqual(bold_elems[0]["text"], "world")

    def test_inline_link_in_paragraph(self):
        result = markdown_to_lp("See [docs](https://docs.com) for info")
        elems = result["elements"]
        buttons = [e for e in elems if e["type"] == "button"]
        self.assertEqual(len(buttons), 1)
        self.assertEqual(buttons[0]["title"], "docs")

    def test_json_output_is_valid(self):
        md = "# Title\n\nParagraph with **bold** and [link](https://x.com)\n\n- list item\n\n![img](https://img.png)"
        json_str = markdown_to_lp_json(md)
        parsed = json.loads(json_str)
        self.assertEqual(parsed["type"], "vertical")
        self.assertIsInstance(parsed["elements"], list)
        self.assertTrue(len(parsed["elements"]) > 0)

    def test_full_document(self):
        md = """# Welcome

This is a **demo** of the converter.

![Banner](https://example.com/banner.png)

## Features

- Fast conversion
- Clean output
- **Bold** items supported

[Learn more](https://example.com)

---

> Built with care.

```python
print("hello")
```
"""
        result = markdown_to_lp(md)
        self.assertEqual(result["type"], "vertical")
        types = {e["type"] for e in result["elements"]}
        self.assertIn("text", types)
        self.assertIn("image", types)
        self.assertIn("button", types)


if __name__ == "__main__":
    unittest.main()
