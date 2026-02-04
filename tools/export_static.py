import argparse
import json
import os
import shutil
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import app, Gallery, Timeline, WeChat  # noqa: E402
from app import _timeline_sort_key  # noqa: E402


def _rewrite_asset_url(url: str) -> str:
    if not url:
        return url
    if url.startswith("/"):
        return url.lstrip("/")
    return url


def export_static(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.join(out_dir, "static"), exist_ok=True)

    with app.app_context():
        timeline = [item.to_dict() for item in Timeline.query.all()]
        gallery = [item.to_dict() for item in Gallery.query.all()]
        wechat = [item.to_dict() for item in WeChat.query.all()]

    timeline.sort(key=lambda x: _timeline_sort_key(x, "desc"))

    for item in gallery:
        item["url"] = _rewrite_asset_url(item.get("url", ""))

    for item in wechat:
        item["cover_image"] = _rewrite_asset_url(item.get("cover_image", ""))
        item["url"] = item.get("url", "")

    data = {"timeline": timeline, "gallery": gallery, "wechat": wechat}
    with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    template_index = os.path.join(PROJECT_ROOT, "templates", "index.html")
    shutil.copyfile(template_index, os.path.join(out_dir, "index.html"))

    src_uploads = os.path.join(PROJECT_ROOT, "static", "uploads")
    dst_uploads = os.path.join(out_dir, "static", "uploads")
    if os.path.isdir(src_uploads):
        os.makedirs(os.path.join(out_dir, "static"), exist_ok=True)
        if os.path.isdir(dst_uploads):
            shutil.rmtree(dst_uploads)
        shutil.copytree(src_uploads, dst_uploads)

    os.makedirs(os.path.join(out_dir, "admin"), exist_ok=True)
    admin_src = os.path.join(PROJECT_ROOT, "docs", "admin", "index.html")
    admin_dst = os.path.join(out_dir, "admin", "index.html")
    if os.path.abspath(admin_src) != os.path.abspath(admin_dst):
        shutil.copyfile(admin_src, admin_dst)

    with open(os.path.join(out_dir, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default=os.path.join("docs"), help="Output directory for GitHub Pages")
    args = parser.parse_args()
    export_static(args.out_dir)
    print(f"Exported static site to: {args.out_dir}")


if __name__ == "__main__":
    main()
