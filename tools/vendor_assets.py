"""保存页面原有的 Markdown、公式组件及许可证，避免每次打开依赖 CDN。"""
import hashlib
import json
import re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests

ROOT = Path(__file__).resolve().parents[1] / "static" / "vendor"
BASE = "https://registry.npmmirror.com"


def download(item):
    url, relative = item
    with requests.Session() as session:
        session.trust_env = False
        with session.get(url, timeout=(10, 45)) as response:
            response.raise_for_status()
            content = response.content
    if not content or len(content) > 2_000_000:
        raise ValueError("组件下载内容异常")
    dest = ROOT / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return {"file": relative, "source": url, "sha256": hashlib.sha256(content).hexdigest()}


def main():
    files = [
        (BASE + "/marked/12.0.2/files/marked.min.js", "marked/marked.min.js"),
        (BASE + "/marked/12.0.2/files/LICENSE.md", "marked/LICENSE.md"),
        (BASE + "/katex/0.16.11/files/dist/katex.min.js", "katex/katex.min.js"),
        (BASE + "/katex/0.16.11/files/dist/katex.min.css", "katex/katex.min.css"),
        (BASE + "/katex/0.16.11/files/dist/contrib/auto-render.min.js", "katex/auto-render.min.js"),
        (BASE + "/katex/0.16.11/files/LICENSE", "katex/LICENSE"),
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        manifest = list(pool.map(download, files))
        css = (ROOT / "katex/katex.min.css").read_text(encoding="utf-8")
        fonts = sorted(set(re.findall(r"fonts/[^)\s]+\.woff2", css)))
        manifest += list(pool.map(download, [(BASE + "/katex/0.16.11/files/dist/" + font, "katex/" + font) for font in fonts]))
    (ROOT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已保存 {len(manifest)} 个组件、字体与许可证文件")


if __name__ == "__main__":
    main()
