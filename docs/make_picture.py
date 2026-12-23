"""Draws how-it-works.svg:  python3 docs/make_picture.py"""
import os

BACK, CARD, LINE, TEXT, SOFT, GC, PAD = "#14161c", "#1e212b", "#343947", "#eef0f6", "#a3a9ba", "#8f7cf6", "#2fb9a0"
out = []
def add(s): out.append(s)
def text(x, y, s, size=17, fill=TEXT, weight=400, anchor="middle"): add('<text x="%s" y="%s" font-size="%s" fill="%s" font-weight="%s" text-anchor="%s">%s</text>' % (x, y, size, fill, weight, anchor, s))


def cube(x, y):
    """a GameCube-like controller: big A, small B, two beans, a low C-stick"""
    add('<g transform="translate(%s %s)"><path d="M-46-22C-60-16-70 22-60 35C-52 45-41 35-33 23H33C41 35 52 45 60 35C70 22 60-16 46-22C32-28-32-28-46-22Z" fill="%s"/>' % (x, y, GC))
    add('<circle cx="-38" cy="-4" r="9.5" fill="%s"/><circle cx="37" cy="-4" r="8" fill="%s"/><circle cx="25" cy="5" r="4.5" fill="%s"/>' % (BACK, TEXT, BACK))
    add('<path d="M29-16q8-6 16 0M50-11q5 8 1 15" stroke="%s" stroke-width="5" stroke-linecap="round" fill="none"/><circle cx="17" cy="16" r="6" fill="%s"/>' % (TEXT, BACK))
    add('<path d="M-22 14h12M-16 8v12" stroke="%s" stroke-width="4.5" stroke-linecap="round"/></g>' % BACK)


def pad(x, y):
    """a gamepad of no make"""
    add('<g transform="translate(%s %s)"><path d="M-42-22C-58-20-68 20-60 34C-52 45-40 34-31 22H31C40 34 52 45 60 34C68 20 58-20 42-22Z" fill="%s"/>' % (x, y, PAD))
    add('<circle cx="-36" cy="-6" r="8" fill="%s"/><circle cx="18" cy="9" r="8" fill="%s"/>' % (BACK, BACK))
    for a, b in ((37, -14), (37, 2), (29, -6), (45, -6)): add('<circle cx="%s" cy="%s" r="3.8" fill="%s"/>' % (a, b, TEXT))
    add('<path d="M-24 9h12M-18 3v12" stroke="%s" stroke-width="4.5" stroke-linecap="round"/></g>' % BACK)


W, H = 960, 430
rows = [("gc", 92), ("pad", 176), ("gc", 260), ("pad", 344)]
add('<rect width="%d" height="%d" rx="18" fill="%s"/>' % (W, H, BACK))
for x, s in ((120, "On the couch"), (430, "The adapter\u2019s slots"), (800, "What Dolphin sees")): text(x, 40, s, 17, SOFT, 600)
add('<rect x="345" y="58" width="170" height="332" rx="16" fill="%s" stroke="%s" stroke-width="1.5"/>' % (CARD, LINE))
for n, (kind, y) in enumerate(rows, 1):
    colour = GC if kind == "gc" else PAD; (cube if kind == "gc" else pad)(120, y)
    add('<path d="M196 %d H%d" stroke="%s" stroke-width="3"%s/>' % (y, 380, colour, "" if kind == "gc" else ' stroke-dasharray="2 9" stroke-linecap="round"'))
    add('<circle cx="430" cy="%d" r="29" fill="%s" stroke="%s" stroke-width="3"/>' % (y, BACK, colour)); text(430, y + 8, str(n), 23, TEXT, 700)
    add('<path d="M462 %d H716" stroke="%s" stroke-width="3"/><path d="M708 %d l10 7 l-10 7" stroke="%s" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/>' % (y, colour, y - 7, colour)); cube(800, y)
for _, y in rows[1::2]: add('<rect x="232" y="%d" width="104" height="38" rx="19" fill="%s"/>' % (y - 19, PAD)); text(284, y + 6, "gcfill", 18, BACK, 700)
svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" font-family="system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif" role="img" aria-label="GameCube controllers in slots 1 and 3, gamepads in slots 2 and 4, four GameCube controllers in Dolphin">\n%s\n</svg>\n' % (W, H, "\n".join(out))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "how-it-works.svg"), "w", encoding="utf-8", newline="\n") as f: f.write(svg)
