"""LeetCode problem HTML → Markdown. Fixes superscripts and image loss from markdownify."""

from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup
from markdownify import markdownify as _markdownify

from lc_cli.config import BASE_URL

# markdownify drops image URLs for "inline" contexts (table cells, headings, etc.)
# unless the *immediate* parent tag is listed here — see convert_img in markdownify.
_KEEP_INLINE_IMAGES_IN = sorted(
    {
        "a",
        "abbr",
        "article",
        "aside",
        "b",
        "blockquote",
        "caption",
        "cite",
        "dd",
        "details",
        "div",
        "dt",
        "em",
        "figcaption",
        "figure",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "i",
        "label",
        "li",
        "main",
        "mark",
        "nav",
        "p",
        "section",
        "span",
        "strong",
        "sub",
        "summary",
        "sup",
        "td",
        "th",
        "u",
    }
)


def _normalize_sup_to_caret(soup: BeautifulSoup) -> None:
    # TODO: Handle `<sub>` for subscripts if problems use them; add snapshot tests for HTML→MD edge cases.
    """LeetCode uses <sup>n</sup> for exponents; markdownify would turn 10^4 into 104."""
    for sup in list(soup.find_all("sup")):
        inner = sup.get_text(strip=True)
        sup.replace_with(f"^{inner}")


def _normalize_img_urls(soup: BeautifulSoup) -> None:
    """Ensure src is a usable absolute URL (lazy attrs, srcset, site-relative paths)."""
    base = BASE_URL.rstrip("/") + "/"
    for img in list(soup.find_all("img")):
        src = (img.get("src") or "").strip()
        if not src:
            for key in ("data-src", "data-original", "data-lazy-src", "data-old-src"):
                v = (img.get(key) or "").strip()
                if v:
                    src = v
                    break
        if not src and (img.get("srcset") or "").strip():
            first = img["srcset"].split(",")[0].strip().split()
            if first:
                src = first[0]
        if not src:
            continue
        if src.startswith("//"):
            src = "https:" + src
        elif src.startswith("/"):
            src = urljoin(base, src)
        elif not src.startswith(("http://", "https://", "data:")):
            src = urljoin(base, src)
        img["src"] = src


def _prepare_html_for_markdown(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    _normalize_sup_to_caret(soup)
    _normalize_img_urls(soup)
    return str(soup)


def html_to_markdown(html: str) -> str:
    """Turn LeetCode problem HTML into readable Markdown (headings, lists, images, `code`, etc.)."""
    # TODO: Unit tests (golden files) — LeetCode HTML changes often break conversion.
    normalized = _prepare_html_for_markdown(html)
    md = _markdownify(
        normalized,
        heading_style="ATX",
        bullets="-",
        strip=["script", "style"],
        escape_misc=False,
        code_language="",
        keep_inline_images_in=_KEEP_INLINE_IMAGES_IN,
    )
    return md.strip()
