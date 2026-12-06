#!/usr/bin/env python3
"""Compile Markdown sources into Reveal.js slides for the Teaching section.

Ported from feynman (jyyslide-md), the generator used for
https://github.com/zweix123/jyyslide-md.

Markdown conventions:
  ---    horizontal slide (new chapter)
  ----   vertical slide inside the current chapter
  --     fragment (progressive reveal)
  ++++   auto-animate steps
  +++++  front-matter separator (YAML before it)

Usage:
  python3 tools/build_slides.py                 # build every slides/*.md
  python3 tools/build_slides.py slides/foo.md   # build one deck
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import xml.etree.ElementTree as etree
from pathlib import Path
from urllib.parse import urlparse

import yaml
from jinja2 import Template
from markdown import Extension, markdown
from markdown.blockprocessors import BlockProcessor
from pyquery import PyQuery

ROOT = Path(__file__).resolve().parent.parent
SLIDES_DIR = ROOT / "slides"
TEACHING_DIR = ROOT / "teaching"
TOOLS_DIR = Path(__file__).resolve().parent
STATIC_SRC = TOOLS_DIR / "static"
STATIC_DST = TEACHING_DIR / "static"
TEMPLATE_PATH = TOOLS_DIR / "slides_template.html"
AUTHOR_TEMPLATE_PATH = TOOLS_DIR / "author_template.html"

OP_FIRST_SECTION = "\n---\n"
OP_SECOND_SECTION = "\n----\n"
OP_ANIMATE_SECTION = "\n++++\n"
OP_FRAGMENT = "\n--\n"
OP_FRONT_MATTER = "\n+++++\n"


# ---------------------------------------------------------------------------
# Markdown -> HTML (same extensions / classes as feynman)
# ---------------------------------------------------------------------------
class BoxBlockProcessor(BlockProcessor):
    first = True

    def run(self, parent, blocks):
        if self.first:
            self.first = False
            element = etree.SubElement(parent, "div")
            self.parser.parseBlocks(element, blocks)
            for _ in range(0, len(blocks)):
                blocks.pop(0)
            return True
        return False


class BoxExtension(Extension):
    def extendMarkdown(self, md):
        md.parser.blockprocessors.register(BoxBlockProcessor(md.parser), "box", 175)


# Markdown would eat the escapes inside formulas (`\_` -> `_`, `\[` -> `[`),
# and KaTeX rejects `_` inside \text{} and never sees `\[ ... \]` as math at all.
# Cut the formulas out before Markdown runs, put them back verbatim afterwards.
MATH_PATTERN = re.compile(r"\$\$.+?\$\$|\\\[.+?\\\]|\\\(.+?\\\)", re.S)
CODE_FENCE_PATTERN = re.compile(r"(?ms)^[ \t]*```.*?^[ \t]*```[ \t]*$")
MATH_PLACEHOLDER = "MATHPLACEHOLDER{}END"


def protect_math(text: str) -> tuple[str, list[str]]:
    stash: list[str] = []

    def stash_match(match: re.Match) -> str:
        stash.append(match.group(0))
        return MATH_PLACEHOLDER.format(len(stash) - 1)

    # A `$` inside a fenced block is shell, not math.
    chunks: list[str] = []
    last = 0
    for fence in CODE_FENCE_PATTERN.finditer(text):
        chunks.append(MATH_PATTERN.sub(stash_match, text[last:fence.start()]))
        chunks.append(fence.group(0))
        last = fence.end()
    chunks.append(MATH_PATTERN.sub(stash_match, text[last:]))
    return "".join(chunks), stash


def restore_math(html: str, stash: list[str]) -> str:
    for index, formula in enumerate(stash):
        escaped = formula.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        html = html.replace(MATH_PLACEHOLDER.format(index), escaped)
    return html


def md_to_html(text: str) -> str:
    protected, stash = protect_math(text)
    html = markdown(
        protected,
        extensions=[
            BoxExtension(),
            "meta",
            "fenced_code",
            "codehilite",
            "extra",
            "attr_list",
            "tables",
            "toc",
        ],
    )
    return restore_math(html, stash)


def process_html_elements(fragment_html: str) -> str:
    page = PyQuery("<html><body>{}</body></html>".format(fragment_html))

    # Title slides (h1) are centered vertically.
    for item in page("h1").parent():
        element = PyQuery(item)
        element.wrap("<div style='width:100%'></div>")
        element.wrap("<div class='center middle'></div>")

    class_data = {
        "ul": "list-disc font-serif",
        "li": "ml-8",
        "h2": "text-xl mt-2 pb-2 font-sans",
        "h1": "text-2xl mt-2 font-sans",
        "p": "font-serif my-1",
        "pre": "bg-gray-100 overflow-x-auto rounded p-2 mb-2 mt-2",
    }
    for tag, classes in class_data.items():
        for item in page(tag):
            PyQuery(item).add_class(classes)

    return "".join(str(PyQuery(child)) for child in page("body").children())


# ---------------------------------------------------------------------------
# Slide splitting
# ---------------------------------------------------------------------------
def process_terminal(semi_html: str, state: dict) -> str:
    semi_html += state["author_html"]
    state["author_html"] = ""
    return process_html_elements("<div>" + semi_html + "</div>")


def vertical_to_fragment(vertical: str) -> str:
    fragments = vertical.split(OP_FRAGMENT)
    fragment_list = [md_to_html(fragments[0])]
    for index, fragment in enumerate(fragments[1:], start=1):
        fragment_list.append(
            "<div class='fragment' data-fragment-index='{}'>{}</div>".format(
                index, md_to_html(fragment)
            )
        )
    return "".join(fragment_list)


def vertical_to_animate(vertical: str) -> str:
    return "".join(md_to_html(part) for part in vertical.split(OP_ANIMATE_SECTION))


def horizontal_to_vertical(horizontal: str, state: dict) -> str:
    sections = []
    for part in horizontal.split(OP_SECOND_SECTION):
        if part.isspace():
            continue
        if OP_ANIMATE_SECTION in part:
            for step in part.split(OP_ANIMATE_SECTION):
                if step.isspace():
                    continue
                sections.append(
                    "<section data-auto-animate>{}</section>".format(
                        process_terminal(vertical_to_animate(step), state)
                    )
                )
        elif OP_FRAGMENT in part:
            sections.append(
                "<section>{}</section>".format(
                    process_terminal(vertical_to_fragment(part), state)
                )
            )
        else:
            sections.append(
                "<section>{}</section>".format(
                    process_terminal(md_to_html(part), state)
                )
            )
    return "".join(sections)


def build_body(content: str, state: dict) -> str:
    sections = []
    for horizontal in content.split(OP_FIRST_SECTION):
        if horizontal.isspace():
            continue
        sections.append(
            "<section>{}</section>".format(horizontal_to_vertical(horizontal, state))
        )
    return "".join(sections)


def extract_section_titles(content: str) -> list[str]:
    titles = []
    for index, section in enumerate(content.split(OP_FIRST_SECTION)):
        if section.isspace():
            continue
        match = re.search(r"^#{1,2}\s+(.+)$", section, re.MULTILINE)
        titles.append(match.group(1).strip() if match else "第 {} 节".format(index + 1))
    return titles


def extract_deck_title(md_path: Path, meta: dict) -> str:
    """Front matter title first, then the first heading of the deck."""
    if meta.get("title"):
        return str(meta["title"]).strip()

    content = md_path.read_text(encoding="utf-8")
    body = content.split(OP_FRONT_MATTER, 1)[1] if OP_FRONT_MATTER in content else content
    body = re.sub(r"<style[\s\S]*?</style>|<script[\s\S]*?</script>", "", body)
    body = re.sub(r"(?ms)^```.*?^```\s*$", "", body)

    candidates = []
    for pattern in (r"(?m)^#\s+(.+)$", r"<h1[^>]*>(.*?)</h1>", r"(?m)^##\s+(.+)$"):
        match = re.search(pattern, body)
        if match:
            candidates.append((match.start(), match.group(1)))
    if candidates:
        _, raw_title = min(candidates, key=lambda item: item[0])
        # 只清理真正的 HTML 标签，保留标题里的“<接雨水>”这类文本。
        title = re.sub(r"</?[A-Za-z][A-Za-z0-9]*(\s[^>]*)?>", "", raw_title).strip()
        if title:
            return title
    return md_path.stem


def deck_slug(md_path: Path) -> str:
    """slides/db/mvcc.md -> db-mvcc; slides/foo.md -> foo."""
    return "-".join(md_path.relative_to(SLIDES_DIR).with_suffix("").parts)



# ---------------------------------------------------------------------------
# Images (copied into teaching/static/img and referenced relatively)
# ---------------------------------------------------------------------------
def is_url(link: str) -> bool:
    parsed = urlparse(link)
    return bool(parsed.scheme and parsed.netloc)


def copy_image(link: str, md_path: Path, images_dir: Path) -> str | None:
    link = link.strip()
    if not link:
        return None

    suffix = Path(link.split("?")[0].split("#")[0]).suffix or ".png"

    try:
        if is_url(link):
            import requests

            response = requests.get(link, timeout=30)
            response.raise_for_status()
            data = response.content
        else:
            source = Path(link) if Path(link).is_absolute() else md_path.parent / link
            if not source.exists():
                print("  ! image not found: {}".format(link))
                return None
            data = source.read_bytes()
    except Exception as error:  # network / IO problems should not abort a build
        print("  ! failed to copy image {}: {}".format(link, error))
        return None

    # 用内容哈希命名：同一张图重复编译文件名不变，不会堆积旧副本。
    filename = hashlib.sha1(data).hexdigest()[:16] + suffix
    (images_dir / filename).write_bytes(data)
    return "./static/img/{}".format(filename)


def rewrite_images(content: str, md_path: Path, images_dir: Path) -> str:
    pattern = re.compile(r"!\[.*?\]\((.*?)\)|<img.*?src=[\'\"](.*?)[\'\"].*?>")

    def replace(match: re.Match) -> str:
        target = match.group(0)
        if target.endswith(")"):
            split_at = target.index("(") + 1
            prefix, link, suffix = target[:split_at], target[split_at:-1], target[-1]
        else:
            link_match = re.search(r"src=[\'\"]([^\'\"]+)[\'\"]", target)
            if not link_match:
                return target
            link = link_match.group(1)
            prefix, suffix = target.split(link)
        new_link = copy_image(link, md_path, images_dir)
        return prefix + (new_link or link) + suffix

    return pattern.sub(replace, content)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def split_front_matter(content: str) -> tuple[dict, str]:
    if OP_FRONT_MATTER not in content:
        return {}, content
    raw_meta, body = content.split(OP_FRONT_MATTER, 1)
    try:
        meta = json.loads(raw_meta)
    except Exception:
        meta = yaml.safe_load(raw_meta) or {}
    return meta, body


def prepare_static() -> Path:
    TEACHING_DIR.mkdir(exist_ok=True)
    images_dir = STATIC_DST / "img"
    images_dir.mkdir(parents=True, exist_ok=True)

    for name in ("css", "reveal", "katex", "jyy"):
        source = STATIC_SRC / name
        target = STATIC_DST / name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)

    favicon = SLIDES_DIR / "img" / "head.jpg"
    if not favicon.exists():
        favicon = STATIC_SRC / "img" / "favicon.png"
    if favicon.exists():
        suffix = favicon.suffix or ".png"
        shutil.copyfile(favicon, images_dir / ("favicon" + suffix))

    return images_dir


def build_deck(md_path: Path, images_dir: Path, template_source: str, author_source: str) -> None:
    content = md_path.read_text(encoding="utf-8")
    meta, body_markdown = split_front_matter(content)

    author = meta.get("author") or {}
    departments = meta.get("departments") or []
    for department in departments:
        image = department.get("img")
        if image:
            department["img"] = copy_image(image, md_path, images_dir) or ""
        department["name"] = str(department.get("name", "")).replace(" ", "&#12288;")

    author_html = ""
    if author or departments:
        author_html = Template(author_source).render(
            author=author, departments=departments
        )

    body_markdown = rewrite_images(body_markdown, md_path, images_dir)
    state = {"author_html": author_html}

    title = extract_deck_title(md_path, meta)
    bilibili = str(meta.get("bilibili") or "").strip()
    body_html = build_body(body_markdown, state)

    page = Template(template_source).render(
        title=title,
        body=body_html,
        sections=extract_section_titles(body_markdown),
        bilibili=bilibili,
    )

    output = TEACHING_DIR / (deck_slug(md_path) + ".html")
    output.write_text(page, encoding="utf-8")
    print("  -> {}".format(output.relative_to(ROOT)))


def clean_unused_images(images_dir: Path) -> None:
    """删除已在任何生成页面中不再引用的旧图片。"""
    referenced = set()
    pattern = re.compile(r"static/img/([A-Za-z0-9._-]+)")
    for page in TEACHING_DIR.glob("*.html"):
        referenced.update(pattern.findall(page.read_text(encoding="utf-8")))

    for image in images_dir.iterdir():
        if image.is_file() and image.name not in referenced:
            image.unlink()
            print("  - removed unused image {}".format(image.name))


def clean_stale_decks(expected: set[str]) -> None:
    """删除本次全量编译后不再存在的旧 deck 页面。"""
    for page in TEACHING_DIR.glob("*.html"):
        if page.name not in expected:
            page.unlink()
            print("  - removed stale deck {}".format(page.name))


def resolve_markdown_file(raw: str) -> Path:
    path = Path(raw)
    if not path.is_absolute():
        path = (ROOT / path).resolve() if (ROOT / path).exists() else path.resolve()
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Teaching slides from Markdown.")
    parser.add_argument(
        "files",
        nargs="*",
        help="Markdown files to build (default: all slides/*.md)",
    )
    args = parser.parse_args()

    if args.files:
        md_files = [resolve_markdown_file(item) for item in args.files]
    else:
        md_files = sorted(SLIDES_DIR.rglob("*.md"))

    if not md_files:
        print("No Markdown files found in {}".format(SLIDES_DIR))
        return 1

    template_source = TEMPLATE_PATH.read_text(encoding="utf-8")
    author_source = AUTHOR_TEMPLATE_PATH.read_text(encoding="utf-8")
    images_dir = prepare_static()

    for md_path in md_files:
        if not md_path.exists():
            print("! file not found: {}".format(md_path))
            return 1
        print("Building {}".format(md_path))
        build_deck(md_path, images_dir, template_source, author_source)

    if not args.files:
        clean_stale_decks({deck_slug(md_path) + ".html" for md_path in md_files})
    clean_unused_images(images_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
