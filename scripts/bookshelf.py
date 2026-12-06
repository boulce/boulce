"""books.md -> bookshelf.svg (stdlib only)."""
import hashlib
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


def wrap(s, size, max_w):
    """Word-wrap s to lines no wider than max_w; split a word only if it alone is too wide."""
    lines, cur = [], ""
    for word in s.split():
        cand = f"{cur} {word}" if cur else word
        if text_w(cand, size) <= max_w:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        while text_w(word, size) > max_w:
            i = len(word)
            while i > 1 and text_w(word[:i], size) > max_w:
                i -= 1
            lines.append(word[:i])
            word = word[i:]
        cur = word
    if cur:
        lines.append(cur)
    return lines


def balanced(s, size, max_w):
    """Same line count as greedy wrap, but with lines as even as possible."""
    lines = wrap(s, size, max_w)
    w = max_w
    longest = max(text_w(word, size) for word in s.split())
    while w - 4 >= longest and len(wrap(s, size, w - 4)) == len(lines):
        w -= 4
        lines = wrap(s, size, w)
    return lines


TSIZE, TLINE = 13, 16
ASIZE, ALINE = 10, 12
MAX_BW, AUTHOR_W = 262, 84


def layout(b):
    t = b["title"]
    alines = balanced(b["author"], ASIZE, AUTHOR_W) if b["author"] else []
    acol = max((text_w(l, ASIZE) for l in alines), default=0)
    agap = acol + 10 if alines else 0
    one_line = text_w(t, TSIZE) + 36 + agap
    if one_line <= MAX_BW:
        bw = min(MAX_BW, max(200 + h(t + "w", 51), int(one_line) + 1))
        tlines = [t]
    else:
        bw = MAX_BW
        tlines = balanced(t, TSIZE, bw - 36 - agap)
    bh = max(26 + h(t + "h", 9), len(tlines) * TLINE + 12, len(alines) * ALINE + 12)
    return {"bw": bw, "bh": bh, "tlines": tlines, "alines": alines}


def book_svg(b, lay, cx, y, ribbon):
    t = b["title"]
    bw, bh = lay["bw"], lay["bh"]
    x = cx - bw / 2 + (h(t + "x", 25) - 12) * (MAX_BW - bw) / 62
    color = PALETTE[h(t, len(PALETTE))]
    ty = y + (bh - len(lay["tlines"]) * TLINE) / 2 + TLINE * 0.78
    ay = y + (bh - len(lay["alines"]) * ALINE) / 2 + ALINE * 0.8
    tspans = "".join(f'<tspan x="{x + 16:.1f}" dy="{0 if i == 0 else TLINE}">{escape(l)}</tspan>'
                     for i, l in enumerate(lay["tlines"]))
    parts = [
        f'<g><title>{escape(t)}{" — " + escape(b["author"]) if b["author"] else ""}</title>',
        f'<rect x="{x:.1f}" y="{y}" width="{bw}" height="{bh}" rx="3" fill="{color}"/>',
        f'<rect x="{x + 7:.1f}" y="{y}" width="2" height="{bh}" fill="#fff" opacity=".18"/>',
        f'<rect x="{x + bw - 9:.1f}" y="{y}" width="2" height="{bh}" fill="#fff" opacity=".18"/>',
        f'<text y="{ty:.1f}" font-size="{TSIZE}" font-weight="600" fill="#fff">{tspans}</text>',
    ]
    if lay["alines"]:
        aspans = "".join(f'<tspan x="{x + bw - 16:.1f}" dy="{0 if i == 0 else ALINE}">{escape(l)}</tspan>'
                         for i, l in enumerate(lay["alines"]))
        parts.append(f'<text y="{ay:.1f}" font-size="{ASIZE}" fill="#fff" opacity=".72" '
                     f'text-anchor="end">{aspans}</text>')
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
        layouts = [layout(b) for b in shown]
        heights = [l["bh"] for l in layouts]
        stacks.append((key, shown, layouts, heights, hidden))

    pile_h = max([sum(hs) + (22 if hid else 0) for _, _, _, hs, hid in stacks] + [60])
    shelf_y = 24 + pile_h
    H = shelf_y + 52
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
        "<style>.lbl{fill:#57606a}.cnt{fill:#8c959f}.shelf{fill:#d0d7de}.empty{stroke:#d0d7de}"
        "@media (prefers-color-scheme:dark){.lbl{fill:#c9d1d9}.cnt{fill:#7d8590}.shelf{fill:#30363d}.empty{stroke:#30363d}}</style>",
    ]
    for i, (key, shown, layouts, heights, hidden) in enumerate(stacks):
        cx = COL * i + COL / 2
        y = shelf_y
        for b, lay in zip(shown, layouts):
            y -= lay["bh"]
            out.append(book_svg(b, lay, cx, y, ribbon=(key == "reading")))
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
    OUT.write_text(render(piles) + "\n", encoding="utf-8")
    print(f"wrote {OUT.name}: " + ", ".join(f"{k}={len(v)}" for k, v in piles.items()))


if __name__ == "__main__":
    main()
