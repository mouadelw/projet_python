"""Nettoyage du HTML des emails (contenu non fiable).

Le HTML est affiché dans une iframe `sandbox=""`, mais on le nettoie tout de
même : suppression des scripts, formulaires, iframes, gestionnaires
d'événements, URL javascript:, images de tracking, etc.
"""

from __future__ import annotations

import html as html_lib
import re

from bs4 import BeautifulSoup, Comment

_DANGEROUS_TAGS = {
    "script", "style", "iframe", "frame", "frameset", "object", "embed",
    "applet", "form", "input", "button", "select", "textarea", "link", "meta",
    "base", "svg", "math", "video", "audio", "source", "track", "canvas",
    "template", "noscript",
}
_ALLOWED_SCHEMES = ("http://", "https://", "mailto:", "tel:")
_BAD_CSS_RE = re.compile(r"url\s*\(|expression\s*\(|@import|behavior\s*:", re.I)
_MAX_HTML_LENGTH = 600_000


def _safe_href(value: str) -> str:
    value = (value or "").strip()
    if value.lower().startswith(_ALLOWED_SCHEMES):
        return value
    return ""


def sanitize_html(raw_html: str, allow_images: bool = False) -> str:
    """Retourne un fragment HTML sûr, sans scripts ni contenus actifs."""
    if not raw_html:
        return ""
    raw_html = str(raw_html)[:_MAX_HTML_LENGTH]

    try:
        soup = BeautifulSoup(raw_html, "html.parser")
    except Exception:
        return html_lib.escape(raw_html)

    for tag in soup.find_all(list(_DANGEROUS_TAGS)):
        tag.decompose()

    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()

    for tag in soup.find_all(True):
        attrs = dict(tag.attrs)
        for attr_name, attr_value in list(attrs.items()):
            name = attr_name.lower()
            value = " ".join(attr_value) if isinstance(attr_value, list) else str(attr_value)

            if name.startswith("on") or name in {"srcdoc", "formaction", "xlink:href", "background"}:
                del tag.attrs[attr_name]
                continue
            if name == "style" and _BAD_CSS_RE.search(value):
                del tag.attrs[attr_name]
                continue
            if name in {"href", "src"}:
                safe = _safe_href(value)
                if safe:
                    tag.attrs[attr_name] = safe
                else:
                    del tag.attrs[attr_name]
            if name in {"srcset", "action", "poster"}:
                del tag.attrs[attr_name]

        if tag.name == "a":
            tag.attrs["rel"] = "noopener noreferrer nofollow"
            tag.attrs["target"] = "_blank"

        if tag.name == "img":
            if allow_images and tag.get("src", "").startswith(("https://", "http://")):
                tag.attrs["referrerpolicy"] = "no-referrer"
                tag.attrs["loading"] = "lazy"
            else:
                alt = tag.get("alt", "")
                tag.replace_with(f"[image{': ' + alt if alt else ''}]")

    body = soup.body
    content = "".join(str(child) for child in body.children) if body else str(soup)
    return content.strip()


def html_to_text(raw_html: str) -> str:
    """Extrait un texte lisible d'un email HTML."""
    if not raw_html:
        return ""
    try:
        soup = BeautifulSoup(raw_html, "html.parser")
    except Exception:
        return raw_html
    for tag in soup.find_all(["script", "style", "head", "noscript", "template"]):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for block in soup.find_all(["p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6"]):
        block.append("\n")
    text = soup.get_text(" ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    return text.strip()


def text_to_html(text: str) -> str:
    escaped = html_lib.escape(text or "")
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", escaped) if p.strip()]
    return "".join(f"<p>{p.replace(chr(10), '<br>')}</p>" for p in paragraphs)


def make_snippet(text: str, max_length: int = 220) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= max_length:
        return text
    return text[: max_length - 1].rstrip() + "…"


def email_html_document(fragment: str, dark: bool = False) -> str:
    """Document complet pour une iframe sandboxée."""
    bg = "#0f172a" if dark else "#ffffff"
    fg = "#e2e8f0" if dark else "#1e293b"
    muted = "#94a3b8" if dark else "#64748b"
    link = "#60a5fa" if dark else "#2563eb"
    border = "#1e293b" if dark else "#e2e8f0"
    safe_fragment = sanitize_html(fragment)
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; background: {bg}; color: {fg}; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
          font-size: 14px; line-height: 1.65; padding: 18px; word-break: break-word; }}
  a {{ color: {link}; }}
  img {{ max-width: 100%; height: auto; border-radius: 6px; }}
  table {{ max-width: 100%; border-collapse: collapse; }}
  td, th {{ padding: 6px 10px; border: 1px solid {border}; }}
  blockquote {{ margin: 10px 0; padding: 8px 14px; border-left: 3px solid {link}; color: {muted}; }}
  pre {{ white-space: pre-wrap; background: {border}; padding: 10px; border-radius: 6px; }}
  hr {{ border: 0; border-top: 1px solid {border}; }}
</style></head><body>{safe_fragment}</body></html>"""
