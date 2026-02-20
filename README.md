# markdown-to-lp

A Python script that converts Markdown into [LivePerson Structured Content](https://developers.liveperson.com/getting-started-with-rich-messaging-introduction.html) JSON, ready to send via the LivePerson Messaging API.

## Requirements

- Python 3.10+
- No external dependencies

## Usage

### CLI

```bash
# From a file
python3 md_to_lp.py document.md

# From stdin
echo "# Hello **world**" | python3 md_to_lp.py
```

### As a library

```python
from md_to_lp import markdown_to_lp, markdown_to_lp_json

# Returns a dict
result = markdown_to_lp("# Hello **world**")

# Returns a JSON string
json_str = markdown_to_lp_json("# Hello **world**")
```

## Supported Markdown

| Markdown              | LivePerson Element                                |
|-----------------------|---------------------------------------------------|
| `# Heading` (h1–h6)  | `text` — bold, sized `large`/`medium`/`small`     |
| Paragraphs            | `text`                                            |
| `**bold**`, `*italic*`| `text` with `style.bold` / `style.italic`         |
| `[text](url)`         | `button` with `link` + `publishText` actions      |
| `![alt](url)`         | `image`                                           |
| `- item` / `1. item`  | `text` with bullet/number prefix                  |
| `` `code` ``          | `text`                                            |
| ` ``` code block ``` `| `text`                                            |
| `> blockquote`        | `text` — italic, wrapped in curly quotes          |
| `---`                 | `text` — decorative horizontal line               |

## Example

Input:

```markdown
# Welcome

Check out our **new** product!

![Product](https://example.com/product.png)

[Buy now](https://example.com/buy)
```

Output:

```json
{
  "type": "vertical",
  "elements": [
    {
      "type": "text",
      "text": "Welcome",
      "tooltip": "Welcome",
      "style": { "bold": true, "size": "large" }
    },
    {
      "type": "text",
      "text": "Check out our ",
      "tooltip": "Check out our "
    },
    {
      "type": "text",
      "text": "new",
      "tooltip": "new",
      "style": { "bold": true, "size": "small" }
    },
    {
      "type": "text",
      "text": " product!",
      "tooltip": " product!"
    },
    {
      "type": "image",
      "url": "https://example.com/product.png",
      "tooltip": "Product"
    },
    {
      "type": "button",
      "title": "Buy now",
      "tooltip": "Buy now",
      "click": {
        "actions": [
          { "type": "link", "uri": "https://example.com/buy" },
          { "type": "publishText", "text": "Buy now" }
        ]
      }
    }
  ]
}
```

## Tests

```bash
python3 -m unittest test_md_to_lp -v
```
