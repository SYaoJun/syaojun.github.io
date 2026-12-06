#!/usr/bin/env python3
"""Import feynman courseware decks into slides/ and regenerate the Teaching catalog.

Copies selected Markdown files (and the images they reference) from the local
feynman repository, injects a `title` into each front matter, then writes
_data/slides.yml. Run tools/slides-builder/build_slides.py afterwards to compile
the decks.

Usage:
  python3 tools/import_feynman.py
  python3 tools/import_feynman.py --feynman-root /path/to/feynman
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import textwrap
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_slides import extract_deck_title, OP_FRONT_MATTER  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SLIDES_DIR = ROOT / "slides"
CATALOG_PATH = ROOT / "_data" / "slides.yml"

# 分类顺序即 Teaching 页面上的分区顺序；条目顺序即表格行顺序。
SELECTION: list[tuple[str, list[str]]] = [
    ("Database Systems", [
        "db/extandible_hash_table.md",
        "db/hyperloglog.md",
        "db/leanstore.md",
        "db/leveldb.md",
        "db/mvcc.md",
        "db/pg_debug_for_buffer_pool.md",
        "db/rdma.md",
        "db/zvec.md",
        "c/redis_sds.md",
    ]),
    ("Operating Systems", [
        "system/aio.md",
        "system/fs.md",
        "system/process.md",
        "system/sem.md",
        "system/lab1.md",
    ]),
    ("Storage Systems", [
        "system/storage_system.md",
        "ppt/ssd-technology.md",
        "ppt/nvme-protocol.md",
        "ppt/gpu-direct-ssd.md",
    ]),
    ("Computer Architecture", [
        "ppt/cpu-microarchitecture.md",
    ]),
    ("Embedded Systems", [
        "ppt/embedded-systems.md",
    ]),
    ("Distributed Systems", [
        "ds/basic_paxos.md",
    ]),
    ("Data Structures & Algorithms", [
        "ds/algorithm_interview.md",
    ]),
    ("C Programming", [
        "c/c_function_pointer.md",
        "c/c_pointer_and_struct.md",
        "c/c_string.md",
        "c/c_sync_disk.md",
        "c/fork.md",
        "c/popen_system.md",
        "c/ucx.md",
    ]),
    ("C++", [
        "cpp/basic.md",
        "cpp/catch2.md",
        "cpp/cmake_basic.md",
        "cpp/cmake_start.md",
        "cpp/condition_variable.md",
        "cpp/coverage.md",
        "cpp/cpp_program.md",
        "cpp/enum.md",
        "cpp/gmock.md",
        "cpp/perf.md",
    ]),
    ("Software Tools", [
        "softwaretools/cmake.md",
        "softwaretools/coverage.md",
        "softwaretools/git.md",
        "softwaretools/gtest.md",
        "softwaretools/makefile_and_ninja.md",
        "softwaretools/perf.md",
        "softwaretools/sanitizer_and_clang.md",
        "softwaretools/vcpkg_pkg_config.md",
        "tools/conan_vcpkg.md",
        "tools/mdbook.md",
    ]),
    ("Courses", [
        "course/comp2521.md",
        "course/csse2310.md",
    ]),
    ("Paper Notes", [
        "paper/iccv_2025.md",
        "paper/iclr_2025.md",
    ]),
    ("English", [
        "english/grammar.md",
    ]),
]

# 与首页主题不匹配、或从首个标题看不出主题的条目在这里人工命名。
TITLE_OVERRIDES = {
    "db/zvec.md": "Zvec 向量数据库",
    "c/fork.md": "fork() 的常见误解",
    "c/popen_system.md": "system()、popen() 与进程创建",
    "cpp/enum.md": "C++ 枚举与命名空间",
    "system/sem.md": "实用系统编程-信号与系统调用",
    "ds/algorithm_interview.md": "当面试官让你手撕《接雨水》时，你该如何应对？",
    "softwaretools/vcpkg_pkg_config.md": "C/C++ 包管理：vcpkg 与 pkg-config",
    "tools/conan_vcpkg.md": "C/C++ 包管理：Conan 与 vcpkg",
    "system/lab1.md": "Lab1：getopt 与文件读取",
}

IMAGE_PATTERNS = (
    re.compile(r"!\[[^\]]*\]\(([^)\s]+)"),
    re.compile(r"<img[^>]+src=[\'\"]([^\'\"]+)[\'\"]"),
)


def deck_slug(rel: Path) -> str:
    return "-".join(rel.with_suffix("").parts)


def image_refs(text: str) -> list[str]:
    refs: list[str] = []
    for pattern in IMAGE_PATTERNS:
        refs.extend(pattern.findall(text))
    if OP_FRONT_MATTER in text:
        raw = text.split(OP_FRONT_MATTER, 1)[0]
        try:
            meta = yaml.safe_load(raw) or {}
        except Exception:
            meta = {}
        for department in meta.get("departments") or []:
            if department.get("img"):
                refs.append(department["img"])
    return [ref for ref in dict.fromkeys(refs) if not ref.startswith(("http://", "https://", "data:"))]


def copy_image(ref: str, md_rel: Path, feynman_root: Path) -> bool:
    if ref in {"图片的路径或者网址"}:
        return True
    source = feynman_root / md_rel.parent / ref
    if not source.exists():
        fallback = feynman_root / "img" / Path(ref).name
        if fallback.exists():
            source = fallback
        else:
            print("  ! image not found: {} (referenced by {})".format(ref, md_rel))
            return False
    target = SLIDES_DIR / md_rel.parent / ref
    target = Path(re.sub(r"/\./", "/", str(target)))
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    return True


def strip_image_references(text: str, refs: list[str]) -> str:
    """删掉指向已缺失图片的图片引用，避免页面上出现碎裂图标。"""
    for ref in refs:
        escaped = re.escape(ref)
        text = re.sub(r'<img[^>]+src=[\'\"]' + escaped + r'[\'\"][^>]*>', "", text)
        text = re.sub(r'!\[[^\]]*\]\(' + escaped + r'[^)]*\)', "", text)
    return text


def inject_title(text: str, title: str) -> str:
    line = yaml.safe_dump({"title": title}, allow_unicode=True, sort_keys=False).strip()
    if OP_FRONT_MATTER in text:
        raw, rest = text.split(OP_FRONT_MATTER, 1)
        # 原始 front matter 整体缩进了两个空格，插入顶层 title 需要先整体左移。
        raw = textwrap.dedent(raw.strip("\n"))
        return line + "\n" + raw + OP_FRONT_MATTER + rest
    return line + OP_FRONT_MATTER + "\n" + text


def import_deck(domain: str, rel_name: str, feynman_root: Path) -> dict:
    source = feynman_root / rel_name
    md_rel = Path(rel_name)
    if not source.exists():
        raise FileNotFoundError(source)

    text = source.read_text(encoding="utf-8")
    meta = {}
    if OP_FRONT_MATTER in text:
        try:
            meta = yaml.safe_load(text.split(OP_FRONT_MATTER, 1)[0]) or {}
        except Exception:
            meta = {}

    title = TITLE_OVERRIDES.get(rel_name) or extract_deck_title(source, meta)
    date = str((meta.get("author") or {}).get("date") or "").strip()

    for ref in image_refs(text):
        if not copy_image(ref, md_rel, feynman_root):
            text = strip_image_references(text, [ref])

    target = SLIDES_DIR / md_rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(inject_title(text, title), encoding="utf-8")

    return {
        "title": title,
        "domain": domain,
        "slides": "/teaching/{}.html".format(deck_slug(md_rel)),
        "video": "",
        "blog": "",
        "code": "",
        "date": date,
    }


def load_existing_items() -> list[dict]:
    if not CATALOG_PATH.exists():
        return []
    try:
        data = yaml.safe_load(CATALOG_PATH.read_text(encoding="utf-8")) or []
    except Exception:
        return []
    items = []
    for entry in data:
        if "items" in entry:
            # 旧版按领域分组的结构，保留兼容。
            domain = entry.get("domain", "")
            for item in entry.get("items") or []:
                if item.get("slides"):
                    items.append(dict(item, domain=item.get("domain") or domain))
        elif entry.get("slides"):
            items.append(entry)
    return items


def build_catalog(generated: list[dict], existing: list[dict]) -> list[dict]:
    """扁平列表：导入的条目在前，手工维护的条目保留在末尾。

    同一份 deck 重新导入时沿用已有的 video / blog / code，避免覆盖回填数据；
    date 以 markdown front matter 为准，缺失时回退到旧值。
    """
    previous = {item["slides"]: item for item in existing}
    merged = []
    for item in generated:
        old = previous.get(item["slides"]) or {}
        item["video"] = old.get("video") or ""
        item["blog"] = old.get("blog") or ""
        item["code"] = old.get("code") or ""
        item["date"] = item.get("date") or old.get("date") or ""
        merged.append(item)

    imported = {item["slides"] for item in generated}
    kept = [item for item in existing if item["slides"] not in imported]
    return merged + kept


def main() -> int:
    parser = argparse.ArgumentParser(description="Import feynman decks into slides/.")
    parser.add_argument("--feynman-root", default="/Users/yaojun/feynman")
    args = parser.parse_args()

    feynman_root = Path(args.feynman_root).expanduser().resolve()
    if not feynman_root.exists():
        print("! feynman root not found: {}".format(feynman_root))
        return 1

    generated: list[dict] = []
    for domain, rel_names in SELECTION:
        print(domain)
        for rel_name in rel_names:
            item = import_deck(domain, rel_name, feynman_root)
            generated.append(item)
            print("  + {} -> {}  ({})".format(rel_name, item["slides"], item["title"]))

    existing = load_existing_items()
    catalog = build_catalog(generated, existing)

    header = (
        "# Teaching catalog: flat item list.\n"
        "# /teaching.html renders it as a timeline (newest first), /category.html\n"
        "# groups it by `domain`. Generated by tools/import_feynman.py from the\n"
        "# feynman repository; re-run the importer instead of editing imported rows\n"
        "# by hand. `date` accepts YYYY-MM-DD and is sorted as a string; empty values\n"
        "# render as — and list at the end of the timeline.\n\n"
    )
    CATALOG_PATH.write_text(
        header
        + yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False, width=120),
        encoding="utf-8",
    )
    total = len(generated)
    print("\nImported {} decks into {}".format(total, SLIDES_DIR))
    print("Wrote {}".format(CATALOG_PATH))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
