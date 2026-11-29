"""books.md -> bookshelf.svg (stdlib only).

Optional: KAKAO_REST_API_KEY env fills in missing authors via Kakao book search.
"""
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "books.md"
OUT = ROOT / "bookshelf.svg"

SECTIONS = [("다 읽은 책", "read"), ("읽는 중", "reading"), ("읽을 책", "toread")]
PALETTE = ["#2F4858", "#8C4A3F", "#3E6B48", "#A8742A", "#5B4B8A",
           "#7A3E5D", "#2E6F77", "#6B5B4E", "#9A4F2C", "#44546A"]
MAX_PER_PILE = 14
W, COL = 840, 280
FONT = "'Apple SD Gothic Neo','Noto Sans KR','Malgun Gothic',sans-serif"


def parse(text):
    piles = {key: [] for _, key in SECTIONS}
    names = {name: key for name, key in SECTIONS}
    cur = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("## "):
            cur = names.get(line[3:].strip())
        elif cur and line.startswith("- "):
            title, _, author = line[2:].partition(" / ")
            if title.strip():
                piles[cur].append({"title": title.strip(), "author": author.strip()})
    return piles


def kakao_author(title, key):
    url = "https://dapi.kakao.com/v3/search/book?" + urllib.parse.urlencode(
        {"query": title, "target": "title", "size": 1})
    req = urllib.request.Request(url, headers={"Authorization": f"KakaoAK {key}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            docs = json.load(r).get("documents", [])
        return ", ".join(docs[0]["authors"]) if docs else ""
    except Exception as e:  # never fail the build over enrichment
        print(f"kakao lookup failed for {title!r}: {e}", file=sys.stderr)
        return ""


def h(s, n):
    return int(hashlib.md5(s.encode()).hexdigest(), 16) % n


def text_w(s, size):
    w = 0
    for ch in s:
        if ord(ch) > 0x2E80:
            w += 1.0
        elif ch == " ":
            w += 0.32
        else:
            w += 0.6
    return w * size


def fit(s, size, max_w):
    if text_w(s, size) <= max_w:
        return s
    while s and text_w(s + "…", size) > max_w:
        s = s[:-1]
    return s.rstrip() + "…"


def book_svg(b, cx, y, ribbon):
    t = b["title"]
    asize = 10
    author = fit(b["author"], asize, 70) if b["author"] else ""
    for tsize in (13, 12, 11):  # shrink long titles before truncating
        need = text_w(t, tsize) + 36 + (text_w(author, asize) + 10 if author else 0)
        if need <= 262:
            break
    bw = min(262, max(200 + h(t + "w", 51), int(need) + 1))
    bh = 26 + h(t + "h", 9)
    x = cx - bw / 2 + (h(t + "x", 25) - 12) * (262 - bw) / 62
    color = PALETTE[h(t, len(PALETTE))]
    room = bw - 34 - (text_w(author, asize) + 10 if author else 0)
    title = fit(t, tsize, room)
    ty = y + bh / 2 + tsize * 0.36
    parts = [
        f'<g><title>{escape(t)}{" — " + escape(b["author"]) if b["author"] else ""}</title>',
        f'<rect x="{x:.1f}" y="{y}" width="{bw}" height="{bh}" rx="3" fill="{color}"/>',
        f'<rect x="{x + 7:.1f}" y="{y}" width="2" height="{bh}" fill="#fff" opacity=".18"/>',
        f'<rect x="{x + bw - 9:.1f}" y="{y}" width="2" height="{bh}" fill="#fff" opacity=".18"/>',
        f'<text x="{x + 16:.1f}" y="{ty:.1f}" font-size="{tsize}" font-weight="600" fill="#fff">{escape(title)}</text>',
    ]
    if author:
        parts.append(f'<text x="{x + bw - 16:.1f}" y="{ty:.1f}" font-size="{asize}" '
                     f'fill="#fff" opacity=".72" text-anchor="end">{escape(author)}</text>')
    if ribbon:
        rx = x + bw - 30
        parts.append(f'<path d="M{rx:.1f} {y} v-14 l5 4 l5 -4 v14 z" fill="#D9493B"/>')
    parts.append("</g>")
    return "".join(parts)


def render(piles):
    stacks = []
    for _, key in SECTIONS:
        books = piles[key]
        hidden = max(0, len(books) - MAX_PER_PILE)
        shown = books[hidden:]  # newest (bottom of list) sits on top
        heights = [26 + h(b["title"] + "h", 9) for b in shown]
        stacks.append((key, shown, heights, hidden))

    pile_h = max([sum(hs) + (22 if hid else 0) for _, _, hs, hid in stacks] + [60])
    shelf_y = 24 + pile_h
    H = shelf_y + 52
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
        "<style>.lbl{fill:#57606a}.cnt{fill:#8c959f}.shelf{fill:#d0d7de}.empty{stroke:#d0d7de}"
        "@media (prefers-color-scheme:dark){.lbl{fill:#c9d1d9}.cnt{fill:#7d8590}.shelf{fill:#30363d}.empty{stroke:#30363d}}</style>",
    ]
    for i, (key, shown, heights, hidden) in enumerate(stacks):
        cx = COL * i + COL / 2
        y = shelf_y
        for b, bh in zip(shown, heights):
            y -= bh
            out.append(book_svg(b, cx, y, ribbon=(key == "reading")))
        if not shown:
            out.append(f'<rect class="empty" x="{cx - 100}" y="{shelf_y - 30}" width="200" height="30" rx="3" '
                       f'fill="none" stroke-dasharray="4 4"/>')
        if hidden:
            out.append(f'<text class="cnt" x="{cx}" y="{y - 8}" font-size="11" text-anchor="middle">+ {hidden}권 더</text>')
        name = SECTIONS[i][0]
        total = len(shown) + hidden
        out.append(f'<text class="lbl" x="{cx}" y="{shelf_y + 30}" font-size="14" font-weight="700" '
                   f'text-anchor="middle">{name}<tspan class="cnt" font-weight="400" dx="6">{total}권</tspan></text>')
    out.append(f'<rect class="shelf" x="0" y="{shelf_y}" width="{W}" height="4" rx="2"/>')
    out.append("</svg>")
    return "\n".join(out)


def main():
    piles = parse(SRC.read_text(encoding="utf-8"))
    key = os.environ.get("KAKAO_REST_API_KEY")
    if key:
        for books in piles.values():
            for b in books:
                if not b["author"]:
                    b["author"] = kakao_author(b["title"], key)
    OUT.write_text(render(piles) + "\n", encoding="utf-8")
    print(f"wrote {OUT.name}: " + ", ".join(f"{k}={len(v)}" for k, v in piles.items()))


if __name__ == "__main__":
    main()
