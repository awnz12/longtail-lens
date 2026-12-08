#!/usr/bin/env python3
"""Minimal markdown -> styled HTML for screenshot purposes only.
Handles the subset used by Long-Tail Lens memo/brief markdown:
#, ##, ### headings, > blockquote, **bold**, *italic*, `code`,
- lists, tables, ---, [text](url), paragraphs. Verdict lines get a
colour banner so the screenshot tells the story at a glance.
"""
import html
import re
import sys

CSS = """
body{font-family:'DejaVu Sans',system-ui,sans-serif;max-width:840px;margin:0 auto;
padding:28px 36px 36px;line-height:1.55;color:#16213a;font-size:15.5px;background:#fff}
h1{font-size:25px;margin:0 0 14px;border-bottom:3px solid #16213a;padding-bottom:8px}
h2{font-size:19px;margin:24px 0 8px;color:#0d2b52}
h3{font-size:16px;margin:18px 0 6px;color:#0d2b52}
p{margin:8px 0}
ul{margin:6px 0 10px;padding-left:22px}
li{margin:3px 0}
code{font-family:'DejaVu Sans Mono',monospace;font-size:12.5px;background:#eef1f6;
padding:1px 4px;border-radius:4px;word-break:break-all}
blockquote{background:#eaf3ff;border-left:4px solid #2f6fd0;margin:12px 0;
padding:10px 14px;border-radius:0 6px 6px 0}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:14.5px}
th,td{border:1px solid #c6cede;padding:6px 9px;text-align:left;vertical-align:top}
th{background:#eef1f6}
hr{border:none;border-top:1px solid #c6cede;margin:20px 0}
.verdict{border-radius:8px;padding:12px 16px;margin:14px 0;font-size:16.5px}
.verdict.extreme{background:#fdecec;border:1.5px solid #d33}
.verdict.moderate{background:#fff6e0;border:1.5px solid #d9a400}
.verdict.high{background:#fdeee0;border:1.5px solid #e07b24}
.verdict.low{background:#e7f7e7;border:1.5px solid #3a3}
.footer{color:#555;font-size:13.5px}
"""


def inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def convert(md: str) -> str:
    lines = md.splitlines()
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("### "):
            out.append(f"<h3>{inline(stripped[4:])}</h3>")
            i += 1
        elif stripped.startswith("## "):
            out.append(f"<h2>{inline(stripped[3:])}</h2>")
            i += 1
        elif stripped.startswith("# "):
            out.append(f"<h1>{inline(stripped[2:])}</h1>")
            i += 1
        elif stripped == "---":
            out.append("<hr>")
            i += 1
        elif stripped.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(f"<blockquote>{inline(' '.join(buf))}</blockquote>")
        elif stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            cells = [
                [c.strip() for c in r.strip("|").split("|")] for r in rows
            ]
            head, body = cells[0], cells[2:] if len(cells) > 2 else []
            t = ["<table><tr>"]
            t += [f"<th>{inline(c)}</th>" for c in head]
            t.append("</tr>")
            for row in body:
                t.append("<tr>")
                t += [f"<td>{inline(c)}</td>" for c in row]
                t.append("</tr>")
            t.append("</table>")
            out.append("".join(t))
        elif stripped.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(lines[i].strip()[2:])
                i += 1
            verdict = next((it for it in items if "**Verdict:**" in it), None)
            if verdict and len(items) <= 4:
                band = "moderate"
                for b in ("EXTREME", "MODERATE", "HIGH", "LOW"):
                    if b in verdict:
                        band = b.lower()
                        break
                rest = [it for it in items if it is not verdict]
                if rest:
                    out.append(
                        "<ul>" + "".join(f"<li>{inline(it)}</li>" for it in rest) + "</ul>"
                    )
                out.append(f'<div class="verdict {band}">{inline(verdict)}</div>')
            else:
                out.append(
                    "<ul>" + "".join(f"<li>{inline(it)}</li>" for it in items) + "</ul>"
                )
        else:
            buf = [stripped]
            i += 1
            while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(
                ("#", "- ", "|", ">", "---")
            ):
                buf.append(lines[i].strip())
                i += 1
            cls = ' class="footer"' if buf[0].startswith("*Long-Tail") else ""
            out.append(f"<p{cls}>{inline(' '.join(buf))}</p>")
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f"<style>{CSS}</style></head><body>{''.join(out)}</body></html>"
    )


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, encoding="utf-8") as f:
        md = f.read()
    with open(dst, "w", encoding="utf-8") as f:
        f.write(convert(md))
    print(f"wrote {dst}")
