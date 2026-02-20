# Markdown to LivePerson Structured Content Converter

## Project Overview
A Python script that converts Markdown text into LivePerson Structured Content JSON format.

## Tech Stack
- Python 3.10+
- No external dependencies beyond the standard library (unless parsing requires a markdown library)

## LivePerson Structured Content
- Output must conform to the LivePerson Structured Content schema
- Supported elements: text, button, image, map, and card layouts
- JSON output should be valid and ready to send via the LivePerson Messaging API

## Markdown Mapping
- Headings, paragraphs, bold/italic -> text elements with appropriate styling
- Links -> button elements (or text with click actions)
- Images -> image elements
- Lists -> vertical layout of text elements
- Horizontal rules -> separator elements

## Conventions
- Keep the script in a single `md_to_lp.py` file unless complexity warrants splitting
- Include a `test_md_to_lp.py` for unit tests
- Use type hints throughout
- Follow PEP 8 style
