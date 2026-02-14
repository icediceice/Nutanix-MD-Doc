#!/usr/bin/env python3
import argparse
import glob
import html
import os
import re
import shutil
from datetime import datetime, timezone


SITE_DIR_RE = re.compile(r"^(?P<product>[a-z0-9]+)-(?P<version>.+)-site$")


def parse_version_key(v: str):
    # Best-effort "natural" sort for versions like 2.17, 2.17.1.
    parts = re.split(r"[.\-_]", v)
    key = []
    for p in parts:
        if p.isdigit():
            key.append((0, int(p)))
        else:
            key.append((1, p.lower()))
    return key


def copy_tree(src: str, dst: str):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def write_text(path: str, content: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def main():
    ap = argparse.ArgumentParser(description="Build GitHub Pages publish dir from *-site folders.")
    ap.add_argument("--output", default="public", help="Output directory to publish (default: public/).")
    ap.add_argument(
        "--site-glob",
        default="*-site",
        help="Glob for site directories at repo root (default: *-site).",
    )
    args = ap.parse_args()

    repo_root = os.getcwd()
    out_root = os.path.abspath(args.output)

    candidates = []
    for p in sorted(glob.glob(os.path.join(repo_root, args.site_glob))):
        if not os.path.isdir(p):
            continue
        base = os.path.basename(p)
        m = SITE_DIR_RE.match(base)
        if not m:
            continue
        candidates.append(
            {
                "src": p,
                "base": base,
                "product": m.group("product"),
                "version": m.group("version"),
            }
        )

    if not candidates:
        raise SystemExit(f"No site directories matched {args.site_glob!r} (expected e.g. nkp-2.17-site/).")

    # Clean output root.
    if os.path.exists(out_root):
        shutil.rmtree(out_root)
    os.makedirs(out_root, exist_ok=True)

    # Ensure Jekyll doesn't interfere with underscore-containing paths.
    open(os.path.join(out_root, ".nojekyll"), "w", encoding="utf-8").close()

    # Copy each site into a versioned path: public/<product>/<version>/...
    published = []
    for c in candidates:
        dst = os.path.join(out_root, c["product"], c["version"])
        copy_tree(c["src"], dst)
        published.append({**c, "dst_rel": f"{c['product']}/{c['version']}/"})

    # Build root index.html listing all versions found.
    # Group by product, sort versions descending.
    by_product = {}
    for p in published:
        by_product.setdefault(p["product"], []).append(p)

    for prod in by_product:
        by_product[prod].sort(key=lambda x: parse_version_key(x["version"]), reverse=True)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    sections = []
    for prod, entries in sorted(by_product.items()):
        items = "\n".join(
            f'      <li><a href="{html.escape(e["dst_rel"])}">{html.escape(prod.upper())} {html.escape(e["version"])}</a></li>'
            for e in entries
        )
        sections.append(
            f"""    <section>
      <h2>{html.escape(prod.upper())}</h2>
      <ul>
{items}
      </ul>
    </section>"""
        )

    index_html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Documentation</title>
    <style>
      :root {{
        --bg: #0b0f14;
        --panel: #111826;
        --text: #e6edf3;
        --muted: #9db0c3;
        --link: #7dd3fc;
        --border: rgba(255,255,255,0.08);
      }}
      html, body {{ height: 100%; }}
      body {{
        margin: 0;
        font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial;
        background: radial-gradient(1200px 600px at 20% 0%, #10203a 0%, var(--bg) 60%);
        color: var(--text);
      }}
      .wrap {{ max-width: 960px; margin: 0 auto; padding: 32px 18px 48px; }}
      header {{
        border: 1px solid var(--border);
        background: rgba(17, 24, 38, 0.7);
        backdrop-filter: blur(6px);
        padding: 18px 18px;
        border-radius: 14px;
      }}
      h1 {{ margin: 0 0 6px; font-size: 22px; letter-spacing: 0.2px; }}
      .sub {{ margin: 0; color: var(--muted); font-size: 13px; }}
      section {{
        margin-top: 18px;
        border: 1px solid var(--border);
        background: rgba(17, 24, 38, 0.55);
        padding: 14px 16px;
        border-radius: 14px;
      }}
      h2 {{ margin: 0 0 10px; font-size: 16px; color: var(--muted); font-weight: 600; }}
      ul {{ margin: 0; padding-left: 18px; }}
      li {{ margin: 6px 0; }}
      a {{ color: var(--link); text-decoration: none; }}
      a:hover {{ text-decoration: underline; }}
      footer {{ margin-top: 22px; color: var(--muted); font-size: 12px; }}
      code {{ color: #c9d1d9; }}
    </style>
  </head>
  <body>
    <div class="wrap">
      <header>
        <h1>Documentation</h1>
        <p class="sub">Generated: <code>{html.escape(generated_at)}</code></p>
      </header>
{os.linesep.join(sections)}
      <footer>
        <div>Publishing source: repository contents (GitHub Pages)</div>
      </footer>
    </div>
  </body>
</html>
"""
    write_text(os.path.join(out_root, "index.html"), index_html)


if __name__ == "__main__":
    main()

