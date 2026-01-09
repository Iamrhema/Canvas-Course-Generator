import re
from typing import List


def slugify(text: str) -> str:
    """
    Convert text into a stable, URL-safe slug.
    Used for internal module IDs.
    """
    if not text:
        return "untitled"

    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text or "untitled"


def text_to_html(text: str) -> str:
    """
    Convert plain storyboard text into simple, Canvas-safe HTML.

    Supports:
    - Bullet lists: -, *, •
    - Numbered lists: 1) 2) 3)
    - Paragraphs
    """
    if not text:
        return "<p></p>"

    raw_lines = text.strip().splitlines()
    lines = [ln.strip() for ln in raw_lines if ln.strip()]

    if not lines:
        return "<p></p>"

    # -------------------------
    # Bullet list (- item, * item, • item)
    # -------------------------
    if all(re.match(r"^(\-|\*|\•)\s+", ln) for ln in lines):
        cleaned_items: List[str] = []
        for ln in lines:
            item = re.sub(r"^(\-|\*|\•)\s+", "", ln)
            cleaned_items.append(item)

        list_items = "\n".join(f"<li>{item}</li>" for item in cleaned_items)
        return f"<ul>\n{list_items}\n</ul>"

    # -------------------------
    # Numbered list (1) item)
    # -------------------------
    if all(re.match(r"^\d+\)\s+", ln) for ln in lines):
        cleaned_items: List[str] = []
        for ln in lines:
            item = re.sub(r"^\d+\)\s+", "", ln)
            cleaned_items.append(item)

        list_items = "\n".join(f"<li>{item}</li>" for item in cleaned_items)
        return f"<ol>\n{list_items}\n</ol>"

    # -------------------------
    # Default: paragraphs
    # -------------------------
    paragraphs = "\n".join(f"<p>{ln}</p>" for ln in lines)
    return paragraphs
