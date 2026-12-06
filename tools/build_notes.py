#!/usr/bin/env python3
"""Generate text versions (Jekyll posts) for every deck that has a video.

Each deck listed in _data/slides.yml with a non-empty `video` gets a linear
"notes" post: slides are unfolded into readable sections, images are copied
through the same pipeline as build_slides.py, and the post URL is written
back into the deck's `blog` field.

Usage:
  python3 tools/build_notes.py            # generate all notes posts
  python3 tools/build_notes.py --dry-run  # report without writing
"""

from __future__ import annotations

import argparse
import html as html_lib
import re
import sys
from pathlib import Path

import yaml
from markdown import markdown
from pyquery import PyQuery

sys.path.insert(0, str(Path(__file__).resolve().parent / "slides-builder"))
import build_slides as deck  # noqa: E402

deck.configure(Path(__file__).resolve().parent.parent)

ROOT = deck.ROOT
POSTS_DIR = ROOT / "_posts"
CATALOG = ROOT / "_data" / "slides.yml"
IMAGES_DIR = deck.STATIC_DST / "img"

# Slide separators inside one chapter (the chapter split is done by
# build_slides.OP_FIRST_SECTION before these are applied).
SUB_SLIDE_RE = re.compile(r"(?m)^-{4,}[ \t]*$")
ANIMATE_RE = re.compile(r"(?m)^\+{4,}[ \t]*$")
FRAGMENT_RE = re.compile(r"(?m)^--[ \t]*$")
HEADING_RE = re.compile(r"(?m)^#{1,2}[ \t]+(.+?)[ \t]*$")
HTML_HEADING_RE = re.compile(r"<h[12][^>]*>([\s\S]*?)</h[12]>", re.I)
TAG_RE = re.compile(r"<[^>]+>")
SLUG_RE = re.compile(r"(?m)^  slides: /teaching/(.+)\.html$")
BLOG_RE = re.compile(r"(?m)^  blog: .*$")
NOTE_SLUG_RE = re.compile(r"(?m)^note_slug:\s*(\S+)\s*$")


# ---------------------------------------------------------------------------
# Markdown -> readable article HTML
# ---------------------------------------------------------------------------
def strip_non_content(text: str) -> str:
    """Drop style/script blocks and convert the deck's <red> emphasis."""
    text = re.sub(r"<style[\s\S]*?</style>", "", text, flags=re.I)
    text = re.sub(r"<script[\s\S]*?</script>", "", text, flags=re.I)
    return re.sub(r"<red>([\s\S]*?)</red>", r"<strong>\1</strong>", text)


def clean_title(raw: str) -> str:
    text = TAG_RE.sub("", raw)
    text = re.sub(r"[*_`]+", "", text)
    return " ".join(text.split())


def chapter_title(chapter: str) -> str:
    body = strip_non_content(chapter)
    match = HEADING_RE.search(body) or HTML_HEADING_RE.search(body)
    return clean_title(match.group(1)) if match else ""


def render_block(text: str, md_path: Path, drop_heading: str = "") -> str:
    text = strip_non_content(text)
    if not text.strip():
        return ""

    text = deck.rewrite_images(text, md_path, IMAGES_DIR)
    rendered = markdown(text, extensions=["extra", "sane_lists"])
    page = PyQuery("<div>{}</div>".format(rendered))

    if drop_heading:
        for selector in ("h1", "h2"):
            elements = page(selector)
            if not elements:
                continue
            if clean_title(PyQuery(elements[0]).text()) == drop_heading:
                elements[0].getparent().remove(elements[0])
            break

    # Slide headings are demoted: the post title is h1, chapters are h2.
    # Deepest level first, otherwise a fresh h3 would be demoted again.
    for level, target in ((3, "h5"), (2, "h4"), (1, "h3")):
        for element in page("h{}".format(level)):
            element.tag = target
            element.attrib.pop("style", None)
    # Fixed slide sizes break the article layout; CSS handles scaling.
    for element in page("img"):
        element.attrib.pop("width", None)
        element.attrib.pop("height", None)

    rendered = page("div").eq(0).html() or ""
    # build_slides copies images next to the deck pages; link them absolutely.
    def liquid_src(match: re.Match) -> str:
        return "src=\"{{ '/teaching/static/img/" + match.group(1) + "' | relative_url }}\""

    return re.sub(r'src="\./static/img/([^"]+)"', liquid_src, rendered)


def build_article(md_path: Path) -> list[str]:
    content = md_path.read_text(encoding="utf-8")
    _, body = deck.split_front_matter(content)
    parts: list[str] = []

    for chapter in body.split(deck.OP_FIRST_SECTION):
        if not chapter.strip():
            continue
        title = chapter_title(chapter)
        if title:
            parts.append("<h2>{}</h2>".format(html_lib.escape(title)))

        first_block = True
        for sub_slide in SUB_SLIDE_RE.split(chapter):
            for step in ANIMATE_RE.split(sub_slide):
                for fragment in FRAGMENT_RE.split(step):
                    block = render_block(
                        fragment,
                        md_path,
                        drop_heading=title if first_block else "",
                    )
                    if block:
                        parts.append('<div class="note-slide">\n{}\n</div>'.format(block))
                        first_block = False
    return parts


# ---------------------------------------------------------------------------
# Posts
# ---------------------------------------------------------------------------
def post_url(date: str, slug: str) -> str:
    year, month, day = date.split("-")
    return "/{}/{}/{}/{}.html".format(year, month, day, slug)


def write_post(item: dict, slug: str, md_path: Path, dry_run: bool) -> str:
    date = str(item["date"]).strip()
    title = str(item["title"]).strip()
    video = str(item["video"]).strip()
    slides_url = str(item["slides"]).strip()

    body = build_article(md_path)
    source = (
        '<div class="note-source">\n'
        "  <strong>视频文字版</strong> &middot;\n"
        "  <a href=\"{{{{ '{slides}' | relative_url }}}}\">配套幻灯片</a> &middot;\n"
        '  <a href="{video}" target="_blank" rel="noopener">Bilibili 视频</a>\n'
        "</div>"
    ).format(slides=slides_url, video=video)

    front_matter = "\n".join(
        [
            "---",
            "layout: post",
            'title: "{}"'.format(title.replace('"', '\\"')),
            "date: {}".format(date),
            'description: "{}"'.format(("视频文字版：" + title).replace('"', '\\"')),
            "note_slug: {}".format(slug),
            "---",
            "",
        ]
    )
    text = front_matter + "\n" + source + "\n\n" + "\n\n".join(body) + "\n"

    target = POSTS_DIR / "{}-{}.md".format(date, slug)
    if dry_run:
        print("  would write {} ({} blocks)".format(target.relative_to(ROOT), len(body)))
    else:
        POSTS_DIR.mkdir(exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print("  -> {} ({} blocks)".format(target.relative_to(ROOT), len(body)))
    return post_url(date, slug)


def update_catalog(blog_urls: dict[str, str], dry_run: bool) -> int:
    text = CATALOG.read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^(?=- title:)", text)
    changed = 0
    for index, block in enumerate(blocks):
        match = SLUG_RE.search(block)
        if not match:
            continue
        url = blog_urls.get(match.group(1))
        if url and ("  blog: " + url) not in block:
            blocks[index] = BLOG_RE.sub("  blog: " + url, block)
            changed += 1
    if changed and not dry_run:
        CATALOG.write_text("".join(blocks), encoding="utf-8")
    return changed


def stale_posts(expected: set[str]) -> list[Path]:
    stale = []
    for post in POSTS_DIR.glob("*.md"):
        match = NOTE_SLUG_RE.search(post.read_text(encoding="utf-8"))
        if match and match.group(1) not in expected:
            stale.append(post)
    return stale


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate text versions of decks.")
    parser.add_argument("--dry-run", action="store_true", help="Only report what would change")
    args = parser.parse_args()

    catalog = yaml.safe_load(CATALOG.read_text(encoding="utf-8")) or []
    paths = {deck.deck_slug(path): path for path in deck.SLIDES_DIR.rglob("*.md")}

    blog_urls: dict[str, str] = {}
    missing: list[str] = []
    for item in catalog:
        if not str(item.get("video") or "").strip():
            continue
        slug = item["slides"].rsplit("/", 1)[-1][: -len(".html")]
        md_path = paths.get(slug)
        if md_path is None:
            missing.append(slug)
            continue
        print("Building {}".format(md_path.relative_to(ROOT)))
        blog_urls[slug] = write_post(item, slug, md_path, args.dry_run)

    changed = update_catalog(blog_urls, args.dry_run)
    print("\nnotes posts: {} | catalog rows updated: {}".format(len(blog_urls), changed))
    if missing:
        print("! no markdown source for: {}".format(", ".join(missing)))
    for post in stale_posts(set(blog_urls)):
        print("! stale post (no longer has a video): {}".format(post.relative_to(ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
