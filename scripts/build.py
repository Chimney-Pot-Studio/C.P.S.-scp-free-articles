#!/usr/bin/env python3
"""
Cra 文档仓库构建器
- 扫描 Main-Documents/ 、Story-like-Document/ 下的 .md
- 解析 front matter（--- 包裹的 key: value 区块）
- 用 pandoc 把正文编译成 HTML，包进统一模板
- 输出到 compiled/<dir>/<stem>.html 与 compiled/index.json

约定 front matter（全部可选，但 id/title 建议填）：
    ---
    id: scp-free-001          # 主文档建议 scp-free-001..999，叙事文档可留空
    title: 标题                # 显示名（网页标题、列表标题）
    author: 作者
    date: 2026-12-24           # 叙事文档按日期排序用
    tags: 异常,科幻            # 逗号分隔
    ---
正文为 markdown。
"""

import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR_MAIN = ROOT / "Main-Documents"
DIR_STORY = ROOT / "Story-like-Document"
OUT = ROOT / "compiled"

FRONT_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def parse_front_matter(text):
    m = FRONT_RE.match(text)
    meta = {}
    if not m:
        body = text
    else:
        body = text[m.end():]
        for line in m.group(1).splitlines():
            line = line.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            key, value = line.split(":", 1)
            key = key.strip().lower()
            value = value.strip().strip('"').strip("'")
            if key == "tags":
                meta[key] = [t.strip() for t in value.split(",") if t.strip()]
            else:
                meta[key] = value
    return meta, body


def compile_one(src, dst):
    src_text = src.read_text(encoding="utf-8")
    meta, body = parse_front_matter(src_text)
    title = meta.get("title") or src.stem

    # pandoc：markdown -> html5 片段，再包进统一页面模板
    proc = subprocess.run(
        ["pandoc", "-f", "gfm+smart", "-t", "html5", "--no-highlight"],
        input=body, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        print(f"::error file={src}::pandoc failed: {proc.stderr.strip()}", file=sys.stderr)
        return None

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} - SCP-Free</title>
<style>
  :root {{ --bg:#0f0f14; --panel:#1a1a22; --text:#e8e8ec; --muted:#8a8a99; --accent:#c0392b; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:Georgia, 'Times New Roman', serif; background:var(--bg); color:var(--text); line-height:1.8; }}
  article {{ max-width:860px; margin:0 auto; padding:3rem 1.2rem 5rem; }}
  h1 {{ font-size:2rem; border-bottom:2px solid var(--accent); padding-bottom:.4rem; }}
  h2, h3 {{ color:#fff; }}
  code, pre {{ font-family:Consolas, 'Courier New', monospace; }}
  pre {{ background:#11161d; padding:.8em 1em; border-radius:6px; overflow-x:auto; border:1px solid #2a2a35; }}
  code {{ background:#1e1e28; padding:.1em .4em; border-radius:3px; }}
  blockquote {{ border-left:4px solid var(--accent); margin:1em 0; padding:.2em 1em; color:var(--muted); background:var(--panel); border-radius:4px; }}
  a {{ color:#e0644c; }}
  .doc-meta {{ color:var(--muted); font-size:.85rem; margin-bottom:1.5rem; border-bottom:1px solid #2a2a35; padding-bottom:.6rem; }}
</style>
</head>
<body>
<article>
  <h1>{title}</h1>
  <div class="doc-meta">{meta.get('id','')}{' · ' + meta.get('author','') if meta.get('author') else ''}{' · ' + meta.get('date','') if meta.get('date') else ''}</div>
  {proc.stdout}
</article>
</body>
</html>
"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(page, encoding="utf-8")
    print(f"built: {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")
    return {
        "id": meta.get("id", ""),
        "title": title,
        "author": meta.get("author", ""),
        "date": meta.get("date", ""),
        "tags": meta.get("tags", []),
        "file": str(dst.relative_to(ROOT)).replace("\\", "/"),
    }


def main():
    index = {"main": [], "story": [], "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}

    for root_dir, key in ((DIR_MAIN, "main"), (DIR_STORY, "story")):
        if not root_dir.exists():
            continue
        for md in sorted(root_dir.glob("*.md")):
            html = OUT / root_dir.name / (md.stem + ".html")
            meta = compile_one(md, html)
            if meta:
                index[key].append(meta)

    # 主文档按 id 排序，叙事文档默认按日期倒序
    def main_key(e):
        m = re.search(r"(\d+)", e.get("id", "") or e.get("title", ""))
        return int(m.group(1)) if m else 999999
    def story_key(e):
        return e.get("date") or ""

    index["main"].sort(key=main_key)
    index["story"].sort(key=story_key, reverse=True)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"index.json: main={len(index['main'])} story={len(index['story'])}")


if __name__ == "__main__":
    main()
