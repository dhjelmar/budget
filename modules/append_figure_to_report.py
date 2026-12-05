import base64
from pathlib import Path


# def append_figure_to_markdown(
#     md_path: str | Path,
#     img_path: str | Path,
#     heading: str | None = None,
#     alt_text: str | None = None,
#     embed_base64: bool = True,
# ) -> Path:
#   """Append a Markdown heading and image link (base64-embedded by default)."""
#   out_file = Path(md_path)
#   img_file = Path(img_path)
#   out_file.parent.mkdir(parents=True, exist_ok=True)

#   label = alt_text or img_file.stem.replace("_", " ").strip()
#   section_heading = heading or label

#   if embed_base64:
#     b64_data = base64.b64encode(img_file.read_bytes()).decode("ascii")
#     src = f"data:image/png;base64,{b64_data}"
#   else:
#     try:
#       src = img_file.resolve().relative_to(out_file.parent.resolve()).as_posix()
#     except ValueError:
#       src = img_file.resolve().as_posix()

#   block = f"## {section_heading}\n\n![{label}]({src})\n\n"
#   with out_file.open("a", encoding="utf-8") as f:
#     f.write(block)

#   return out_file

import base64
from pathlib import Path


_HTML_HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>
    :root {{
      --bg: #ffffff;
      --fg: #1c1e21;
      --muted: #57606a;
      --border: #d0d7de;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #0d1117;
        --fg: #e6edf3;
        --muted: #8b949e;
        --border: #30363d;
      }}
    }}
    body {{
      margin: 0;
      padding: 1.25rem;
      background: var(--bg);
      color: var(--fg);
      font-family: system-ui, -apple-system, sans-serif;
      line-height: 1.6;
    }}
    main {{
      max-width: 72ch;
      margin: 0 auto;
    }}
    section.figure-block {{
      margin: 1.75rem 0;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    section.figure-block h2 {{
      line-height: 1.25;
      margin: 0 0 0.75rem;
      break-after: avoid;
      page-break-after: avoid;
    }}
    section.figure-block img {{
      display: block;
      max-width: 100%;
      height: auto;
      margin: 0 auto;
      border-radius: 6px;
      border: 1px solid var(--border);
    }}
  </style>
</head>
<body>
  <main>
"""

_HTML_FOOT = """  </main>
</body>
</html>
"""


def _mime_type_for_suffix(suffix: str) -> str:
  ext = suffix.lower().lstrip(".")
  if ext in {"jpg", "jpeg"}:
    return "image/jpeg"
  if ext == "svg":
    return "image/svg+xml"
  return f"image/{ext or 'png'}"


def append_figure_to_report(
    out_path: str | Path,
    img_path: str | Path,
    heading: str | None = None,
    alt_text: str | None = None,
    embed_base64: bool = True,
    fmt: str = "markdown",
    title: str | None = None,
) -> Path:
  """Append a heading and figure to a Markdown or standalone HTML report."""
  fmt_norm = fmt.lower().strip()
  if fmt_norm in {"md", "markdown"}:
    fmt_norm = "markdown"
  elif fmt_norm == "html":
    fmt_norm = "html"
  else:
    raise ValueError(f"Unsupported format '{fmt}'. Expected 'markdown' or 'html'.")

  target_file = Path(out_path)
  img_file = Path(img_path)
  target_file.parent.mkdir(parents=True, exist_ok=True)

  label = alt_text or img_file.stem.replace("_", " ").strip()
  section_heading = heading or label

  if embed_base64:
    mime = _mime_type_for_suffix(img_file.suffix)
    b64_data = base64.b64encode(img_file.read_bytes()).decode("ascii")
    src = f"data:{mime};base64,{b64_data}"
  else:
    try:
      src = img_file.resolve().relative_to(target_file.parent.resolve()).as_posix()
    except ValueError:
      src = img_file.resolve().as_posix()

  if fmt_norm == "markdown":
    block = f"## {section_heading}\n\n![{label}]({src})\n\n"
    with target_file.open("a", encoding="utf-8") as f:
      f.write(block)
    return target_file

  # HTML mode: initialize wrapper on first write, append <section> blocks, close cleanly
  doc_title = title or target_file.stem.replace("_", " ").strip() or "Report"
  section_block = (
      f'    <section class="figure-block">\n'
      f"      <h2>{section_heading}</h2>\n"
      f'      <img src="{src}" alt="{label}">\n'
      f"    </section>\n"
  )

  if not target_file.exists() or target_file.stat().st_size == 0:
    content = _HTML_HEAD.format(title=doc_title) + section_block + _HTML_FOOT
    target_file.write_text(content, encoding="utf-8")
  else:
    existing = target_file.read_text(encoding="utf-8")
    marker = "  </main>"
    if marker in existing:
      updated = existing.replace(marker, section_block + marker, 1)
    else:
      updated = existing + section_block
    target_file.write_text(updated, encoding="utf-8")

  return target_file