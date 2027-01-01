"""Reads the Bulk Enhancement screen from an image. Only looks at pixels: no clicks, no game files or memory."""
import os, re
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = os.path.join(HERE, '..', 'icons')
UW, UH, Z = 195, 102, 3                     # one card in screenshot pixels, and the zoom it is read at
PITCH = (199.2 / UW, 105.0 / UH)            # distance between cards, in card sizes
MAIN_Y, SUB_Y = 16.5, (37.5, 54.5, 71.5, 88.5)
SETS = 'attack block counter critical defense destruction fervor heal health hit immunity injury lifesteal penetration protection pursuit rage resist revenge reversal riposte speed torrent unity warfare weakening'.split()

# ---------- finding the cards ----------
def _outlines(im):
    h = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); out = []
    for lo, hi in (((90, 35, 150), (110, 255, 255)), ((90, 60, 120), (112, 255, 255)), ((90, 45, 180), (108, 200, 255))):
        for q in cv2.findContours(cv2.inRange(h, lo, hi), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, t = cv2.boundingRect(q)
            if w > 90 and 1.82 < w / t < 2.02: out.append((x, y, w, t))
    return out

_marks = None
def by_title(im):
    """The grid from the screen's own text: 'Bulk Enhancement' at the top left and 'Enhancement Ingredients' at the right. Works whatever is selected."""
    global _marks
    if _marks is None: z = np.load(os.path.join(HERE, 'marks.npz')); _marks = z['title'], z['side']
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); H, W = g.shape
    def spot(mark, s, x0, y0, x1, y1):
        m = cv2.resize(mark, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC); x0, y0 = max(int(x0), 0), max(int(y0), 0); a = g[y0:int(y1), x0:int(x1)]
        if a.shape[0] < m.shape[0] or a.shape[1] < m.shape[1]: return -1, 0, 0
        v, p = cv2.minMaxLoc(cv2.matchTemplate(a, m, cv2.TM_CCOEFF_NORMED))[1::2]; return v, p[0] + x0, p[1] + y0
    r = max((spot(_marks[0], W / 1044 * k, 0, 0, W * .3, H * .22) + (W / 1044 * k,) for k in (.98, .99, 1, 1.01)), key=lambda q: q[0])
    if r[0] < .7: return []
    _, tx, ty, s = r; e = 14 * s; v, sx, _ = spot(_marks[1], s, tx + 776 * s - e, ty + 56 * s - e, tx + 946 * s + e, ty + 79 * s + e)
    if v > .6: s = (sx - tx) / 776      # two marks far apart give the exact scale
    x, y = tx - 48 * s + 13 * s, ty - 14 * s + 104 * s
    return [(x + i * 199.2 * s, y + j * 105 * s, 195 * s, 101 * s) for j in range(4) for i in range(4)]

def find_cards(im):
    """The 4x4 grid as [(x, y, w, h)] in reading order, or [] if the screen is not there."""
    return by_title(im) or by_outline(im)

def by_outline(im):
    """The grid from the blue frames alone. Artwork can look like a frame, so live use must also prove a real piece is there (eyes.py)."""
    best = []
    seen = _outlines(im)
    for a in seen:
        px, py = a[2] * PITCH[0], a[3] * PITCH[1]; hit = {}
        for b in seen:
            if abs(b[2] - a[2]) > a[2] * .03: continue
            i, j = (b[0] - a[0]) / px, (b[1] - a[1]) / py
            if abs(i - round(i)) < .03 and abs(j - round(j)) < .04 and abs(round(i)) < 4 and abs(round(j)) < 4: hit[round(i), round(j)] = b
        if len(hit) > len(best): best = hit; anchor = (a, px, py)
    if not best: return []
    # fit one position and one scale to every outline found, so errors cannot add up across the grid
    i0, j0 = min(k[0] for k in best), min(k[1] for k in best); A, v = [], []
    for (i, j), (x, y, w, t) in best.items():
        A += [[1, 0, (i - i0) * 199.2], [0, 1, (j - j0) * 105.0], [0, 0, 195 * .5]]; v += [x + w / 2, y + t / 2, w * .5]
    cx, cy, s = np.linalg.lstsq(np.array(A, float), np.array(v, float), rcond=None)[0]; w, t = 195 * s, 101 * s
    grid = [(cx - w / 2 + i * 199.2 * s, cy - t / 2 + j * 105.0 * s, w, t) for j in range(4) for i in range(4)]
    return [g for g in grid if g[0] + w <= im.shape[1] + 2 and g[1] + t <= im.shape[0] + 2]

def crop(im, box):
    x, y, w, h = box; M = np.float32([[UW * Z / w, 0, -x * UW * Z / w], [0, UH * Z / h, -y * UH * Z / h]])
    return cv2.warpAffine(im, M, (UW * Z, UH * Z), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

def patch(card, cx, cy, w, h):
    x, y = int(round((cx - w / 2) * Z)), int(round((cy - h / 2) * Z)); return card[max(y, 0):y + int(h * Z), max(x, 0):x + int(w * Z)]

# ---------- reading text ----------
def glyphs(strip, low=.34):
    """Cut a strip of light text on dark into single characters."""
    g = strip.astype(np.float32); g = g - np.percentile(g, 25); top = np.percentile(g, 99.5)
    if top < 22: return []
    g = np.clip(g / top, 0, 1); c = g.max(0); local = cv2.dilate(c[None], np.ones((1, 49), np.uint8))[0]; on = (c > low * local) & (c > .16)   # judged against nearby text, as roll text is dimmer
    out = []; x = 0
    while x < len(on):
        if on[x]:
            e = x
            while e < len(on) and on[e]: e += 1
            if out and x - out[-1][1] > 26: return out   # far from the text: background light, not a character
            if e - x >= 3 and g[:, x:e].max() > .3: out.append((x, e, g[:, x:e]))
            x = e
        else: x += 1
    return out

def halves(seg):
    """Places where a wide shape could be two touching characters."""
    x, e, g = seg; p = g.sum(0); n = e - x
    c = [k for k in range(max(6, 1), n - 5) if p[k] <= p[k - 1] and p[k] <= p[k + 1] and p[k] < p.max() * .6]
    return [((x, x + k, g[:, :k]), (x + k, e, g[:, k:])) for k in sorted(c, key=lambda k: p[k])[:4]]

def shape(g):
    """One character on a fixed canvas, centred on its own weight so tiny shifts do not matter."""
    g = g / max(g.max(), .01); w = g.shape[1]; ys = np.where(g.max(1) > .35)[0]; y0, y1 = (ys[0], ys[-1] + 1) if len(ys) else (0, g.shape[0])
    c = np.zeros((48, 48), np.float32); k = g[y0:min(y1, y0 + 48), :48]; oy, ox = (48 - k.shape[0]) // 2, (48 - k.shape[1]) // 2; c[oy:oy + k.shape[0], ox:ox + k.shape[1]] = k
    return cv2.GaussianBlur(c, (0, 0), .8)

def unit(a):
    a = a.reshape(a.shape[0], -1); a = a - a.mean(1, keepdims=True); return a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-6)

class Library:
    """Known examples: kind -> label -> list of shapes."""
    def __init__(self, path=None):
        self.d = {}; self.fast = {}
        if path and os.path.exists(path):
            z = np.load(path)
            for k in z.files: kind, label, _ = k.split('|'); self.add(kind, chr(int(label)) if kind in TEXT else label, z[k])
    def add(self, kind, label, s): self.d.setdefault(kind, {}).setdefault(label, []).append(s.astype(np.float32)); self.fast.pop(kind, None)
    def save(self, path):
        np.savez_compressed(path, **{f'{k}|{ord(l) if k in TEXT else l}|{i}': (s * 255).astype(np.uint8) for k, v in self.d.items() for l, a in v.items() for i, s in enumerate(a)})
    def rank(self, kind, s):
        """Every known label with how well it fits, best first."""
        if kind not in self.d: return []
        if kind not in self.fast:
            L = [(l, e) for l, a in self.d[kind].items() for e in a]; self.fast[kind] = (np.array([l for l, _ in L]), unit(np.array([e for _, e in L])))
        names, M = self.fast[kind]
        Q = unit(np.array([np.roll(s, (dy, dx), (0, 1)) for dx in (-1, 0, 1) for dy in (-1, 0, 1)])); v = (M @ Q.T).max(1)
        def rate(q): return max(q[-2:].mean(), q[-1] - .02)   # two good examples agreeing beats one, but one near-perfect example is enough
        r = sorted(((rate(np.sort(v[names == l])), l) for l in set(names)), reverse=True)
        return r
    def match(self, kind, s):
        r = self.rank(kind, s)
        if not r: return '?', 0, 0
        return r[0][1], r[0][0], r[0][0] - (r[1][0] if len(r) > 1 else 0)

TEXT = ('sub', 'main', 'score')
def text_strip(card, kind, row=0):
    g = cv2.cvtColor(card, cv2.COLOR_BGR2GRAY)
    if kind == 'main': return patch(g, 127, MAIN_Y, 61, 18)
    if kind == 'sub': return patch(g, 142, SUB_Y[row], 93, 15)
    c = patch(card, 36.5, 83, 34, 16).astype(np.int16); g = np.clip(c[:, :, 1] - np.clip(c[:, :, 0] - c[:, :, 1] - 12, 0, None), 0, 255).astype(np.uint8)      # yellow digits; the purple glow of otherworldly pieces shines into this strip and is taken out
    g[:int(2.6 * Z), :int(6 * Z)] = np.percentile(g, 25)      # the portrait of the hero wearing it pokes into this corner
    return g

def read_text(lib, card, kind, row=0):
    s, sure = '', 1.
    for seg in glyphs(text_strip(card, kind, row)):
        l, v, m = lib.match(kind, shape(seg[2])); got = (l, v if m > .02 else min(v, .6))
        if v < .93 and seg[1] - seg[0] > 22:
            inside = '(' in s   # in the roll brackets only a closing bracket can touch the character before it
            for a, b in halves(seg):
                (la, va, ma), (lb, vb, mb) = lib.match(kind, shape(a[2])), lib.match(kind, shape(b[2]))
                if inside and (lb != ')' or not (la == '%' or la.isdigit()) or (la != '%' and '%' in s)): continue
                if not inside and '(' in la + lb[:0]: continue
                if min(va, vb) > got[1] + .02: got = (la + lb, min(va, vb))
        s += got[0]; sure = min(sure, got[1])
    return s, sure if s else 0

# ---------- reading symbols ----------
def icon_shape(card, row):
    y, k = (MAIN_Y, 19) if row < 0 else (SUB_Y[row], 17)
    g = cv2.cvtColor(patch(card, 87.5, y, k, k), cv2.COLOR_BGR2GRAY).astype(np.float32); g -= np.percentile(g, 15); return np.clip(cv2.resize(g, (32, 32), interpolation=cv2.INTER_AREA) / max(np.percentile(g, 99), 8), 0, 1)

_badges = {}
def badge(name, k):
    """A saved symbol shrunk to game size and enlarged again, so it is as soft as the real one."""
    i = cv2.imread(os.path.join(ICONS, f'set{name}.png'), cv2.IMREAD_UNCHANGED).astype(np.float32); a = i[:, :, 3:] / 255; i = i[:, :, :3] * a + 25 * (1 - a)
    s = cv2.resize(cv2.resize(i, (k, k), interpolation=cv2.INTER_AREA), (k * Z, k * Z), interpolation=cv2.INTER_CUBIC)
    m = cv2.erode((cv2.resize(a, (k * Z, k * Z)) > .8).astype(np.uint8), np.ones((7, 7), np.uint8), borderValue=0).astype(np.float32)
    return s, np.repeat(m[:, :, None], 3, 2)
def _find(p, s, m): return float(np.nan_to_num(cv2.matchTemplate(p, s, cv2.TM_CCOEFF_NORMED, mask=m), nan=-1, posinf=-1, neginf=-1).max())
def read_set(card):
    p = patch(card, 62, 61.5, 40, 40).astype(np.float32); small = cv2.resize(p, None, fx=1 / 3, fy=1 / 3, interpolation=cv2.INTER_AREA)
    for n in SETS:
        if n not in _badges:
            f = [badge(n, k) for k in (31, 32, 33)]; s, m = f[1]; k = s.shape[0] // 3; _badges[n] = f, (cv2.resize(s, (k, k), interpolation=cv2.INTER_AREA), (cv2.resize(m, (k, k), interpolation=cv2.INTER_AREA) > .9).astype(np.float32))
    first = sorted(((_find(small, *_badges[n][1]), n) for n in SETS), reverse=True)[:5]   # quick look at all of them, close look at the best five
    r = sorted(((max(_find(p, s, m) for s, m in _badges[n][0]), n) for _, n in first), reverse=True); return r[0][1], r[0][0], r[0][0] - r[1][0]

def otherworldly(card):
    """The purple glow around the item picture. These pieces are always epic and never take a low roll."""
    def glow(cx, cy, w, h): return cv2.inRange(cv2.cvtColor(patch(card, cx, cy, w, h), cv2.COLOR_BGR2HSV), (118, 71, 61), (150, 255, 255)).mean() / 255
    return bool(glow(37, 7.6, 30, 2.4) > .3 and max(glow(x, 45, 3, 40) for x in (4.5, 5.5, 6.5)) > .15)      # ordinary pieces show none at all

def read_grade(card):
    h = cv2.cvtColor(patch(card, 37, 40, 58, 52), cv2.COLOR_BGR2HSV); f = lambda a, b: float(cv2.inRange(h, (a, 110, 50), (b, 255, 255)).mean() / 255)
    c = {'heroic': f(138, 166), 'rare': f(98, 118), 'good': f(40, 80), 'epic': f(0, 6) + f(170, 180)}
    if c['heroic'] > .15: return 'heroic'
    return 'epic' if c['epic'] > .15 else max(c, key=c.get)

def level_shape(card):
    """The second digit of the yellow item level, which is what tells 85, 88 and 90 apart."""
    p = patch(card, 20, 20, 21, 14).astype(np.float32); y = np.clip(p[:, :, 1:].min(2) - p[:, :, 0] * .6, 0, None); return cv2.GaussianBlur(y / max(np.percentile(y, 98), 20), (0, 0), 1.2)

def clear(a):
    """Blank the corner where the inventory shows the hero wearing the item, so both screens compare alike."""
    a = a.copy(); a[13:, :12] = a[:13].mean((0, 1)); return a

def art_shape(card):
    """The item picture without the level, tag and set badge on top of it."""
    return clear(cv2.GaussianBlur(cv2.resize(patch(card, 32, 43, 36, 34).astype(np.float32), (24, 24), interpolation=cv2.INTER_AREA) / 255, (0, 0), .8))

def has_piece(card): return patch(cv2.cvtColor(card, cv2.COLOR_BGR2HSV), 36.5, 83, 34, 16)[:, :, 2].max() > 150 and np.std(patch(card, 37, 40, 50, 45)) > 18

# ---------- putting a piece together, and checking it against the rules of the game ----------
BASE = {85: {'attack': 100, 'hp': 540, 'defense': 60, '%': 12, 'speed': 8, 'crit_chance': 11, 'crit_damage': 13},
        88: {'attack': 105, 'hp': 553, 'defense': 62, '%': 13, 'speed': 9, 'crit_chance': 12, 'crit_damage': 14}}
ROLL = {'%': (3, 9), 'speed': (1, 5), 'crit_chance': (2, 6), 'crit_damage': (3, 8), 'attack': (28, 53), 'hp': (140, 235), 'defense': (24, 40)}   # smallest and largest single roll
ROLL85 = {'%': (4, 8), 'speed': (1, 5), 'crit_chance': (3, 5), 'crit_damage': (4, 7)}      # level 85 percent rolls are known exactly; the rest stays wide
WEIGHT = {'speed': 2, 'crit_chance': 1.6, 'crit_damage': 8 / 7, '%': 1, 'attack': 3.46 / 39, 'hp': 3.09 / 174, 'defense': .125}
def growth(e): return 1 + .2 * min(e, 10) + .3 * max(0, min(e, 12) - 10) + (.4 + 1 / 15) * max(0, e - 12)
def family(stat, pct): return stat if stat in ('speed', 'crit_chance', 'crit_damage') or not pct else '%'
SUB = re.compile(r'^(\d{1,3})(%?)(?:\(\+(\d{1,3})(%?)\)\((\d)\))?$')

def has_pill(card):
    """Is the orange or red '+6' tag there?"""
    h = cv2.cvtColor(patch(card, 61, 11, 16, 8), cv2.COLOR_BGR2HSV); return (cv2.inRange(h, (0, 140, 150), (24, 255, 255)) | cv2.inRange(h, (170, 140, 150), (180, 255, 255))).mean() / 255 > .25

MUST = lambda s: '' if s == 'speed' else '%' if s in ('crit_chance', 'crit_damage', 'effectiveness', 'resistance') else None
def read_piece(lib, card):
    """Everything on one card. All lines are read together: the answer is the most likely reading that obeys every rule of the game."""
    from decode import read
    from itertools import product
    if not has_piece(card): return None
    d = []; other = otherworldly(card); g = 'epic' if other else read_grade(card); s, v, m = read_set(card); p = {'grade': g, 'other': other, 'set': s, 'doubt': d}
    if v < .75 or m < .06: d.append('set symbol unclear')
    k, v, m = lib.match('icon', icon_shape(card, -1)); p['main'] = {'stat': k, 'value': None, 'pct': False}; seen = lib.match('level', level_shape(card))[0]; pill = has_pill(card)
    if k == 'locked':      # no item has a lock for a main stat: an empty box with the candle behind it, or something in the way
        if v < .5 and not read(lib, card, 'score'): return None
        k, v, m = next(l for _, l in lib.rank('icon', icon_shape(card, -1)) if l != 'locked'), 0, 0; p['main']['stat'] = k
    if m < .05 or v < .85: d.append('main stat symbol unclear')
    def line(r, stat, **how):
        opts = []
        for txt, q, _, off in read(lib, card, 'sub', r, MUST(stat), **how):
            a = SUB.match(txt)
            if not a: continue
            x = {'stat': stat, 'value': int(a[1]), 'pct': bool(a[2]), 'added': int(a[3] or 0), 'rolls': int(a[5] or 0)}; lo, hi = ROLL[family(stat, x['pct'])]
            if lo <= x['value'] - x['added'] <= hi and lo * x['rolls'] <= x['added'] <= hi * x['rolls']: opts.append((off, x))
        return opts
    def harder(r, stat):      # small windows lose thin strokes: allow for missing brackets, wider gaps and marks beside the text
        best = {}
        for off, x in line(r, stat, far=38, loose=True) + line(r, stat, far=18, loose=True):
            if off > best.get(str(x), (-99,))[0]: best[str(x)] = (off, x)
        return sorted(best.values(), key=lambda o: -o[0])[:8]
    subs, lines = [], []
    for r in range(4):
        k2, v, m = lib.match('icon', icon_shape(card, r))
        if k2 == 'locked': continue
        if m < .05 or v < .85: d.append(f'sub {r + 1} symbol unclear')
        opts = line(r, k2); lines.append((r, k2)); subs.append(opts or harder(r, k2))
    mains = {}
    for txt, q, _, off in read(lib, card, 'main', 0, MUST(k)): t = txt.replace(',', ''); mains[t] = max(mains.get(t, -99), off)
    scores = [(off, int(txt)) for txt, q, _, off in read(lib, card, 'score')]; need = {'epic': 4, 'heroic': 3, 'rare': 2, 'good': 1}[g]; n = len(subs); answers = {}
    states = []   # every (level, enhancement) the main stat allows
    for lv, b in BASE.items():
        for e in range(16):
            if (e > 0) != pill or n < need or (n > need and e < 12 - 3 * (n - need - 1)): continue
            for pct in ((True, False) if MUST(k) is None else (MUST(k) == '%',)):
                full = b.get(family(k, pct), 0) * growth(e) + 1e-6
                for whole in (int(full + .5) if pct else int(full),):   # the game rounds percent mains (28.6 shows as 29%) and cuts flat ones
                    t = str(whole) + '%' * pct
                    if t in mains: states.append((lv, e, t))
    def search(depth):
        """Combine the best few readings of every line and keep the combinations that obey the rules."""
        for combo in product(*[o[:depth] for o in subs]):
            kinds = [(x['stat'], x['pct']) for _, x in combo]
            if len(set(kinds)) < len(kinds): continue      # no piece has the same stat twice
            fits = all(a <= x['value'] - x['added'] <= b and a * x['rolls'] <= x['added'] <= b * x['rolls'] for _, x in combo for a, b in (ROLL85.get(family(x['stat'], x['pct']), (0, 9999)),))
            rolls = sum(x['rolls'] for _, x in combo); w = sum(WEIGHT.get(family(x['stat'], x['pct']), 0) * x['value'] for _, x in combo); off = sum(o for o, _ in combo)
            for lv, e, t in states:
                if rolls != e // 3 - (n - need) or (lv == 85 and not fits): continue
                for sq, sc in scores[:depth + 1]:
                    gap = w + 5 * growth(e) - sc
                    if not -1.1 <= gap <= 1.25: continue
                    facts = (lv, e, t, sc, tuple((x['stat'], x['value'], x['pct'], x['added'], x['rolls']) for _, x in combo)); tot = off + mains[t] + sq + (.04 if str(lv) == seen else 0)
                    if tot > answers.get(facts, (-99,))[0]: answers[facts] = (tot, gap, combo)
    for depth in (1, 2, 4):   # normally the best reading of each line already fits
        search(depth)
        if answers: break
    if not answers and states and scores and lines:      # nothing fits: one line was probably read wrong, so look at all of them harder
        old = subs
        for depth in (2, 4):
            if depth == 2: more = [harder(*l) for l in lines]
            subs = [sorted({str(x): (o, x) for o, x in sorted(a + b, key=lambda o: o[0])}.values(), key=lambda o: -o[0])[:6] for a, b in zip(old, more)]; search(depth)
            if answers: break
        if not answers: subs = old
    if answers:
        r = sorted(answers.items(), key=lambda a: -a[1][0]); (lv, e, t, sc, _), (tot, gap, combo) = r[0]
        p.update(level=lv, enh=e, score=sc, gap=round(gap, 2), subs=[x for _, x in combo], lead=round(tot - r[1][1][0], 3) if len(r) > 1 else 9.); p['main'] = {'stat': k, 'value': int(t.rstrip('%')), 'pct': t.endswith('%')}
    else:
        best = max(mains, key=mains.get, default=''); p.update(level=int(seen) if seen.isdigit() else None, enh=None, score=scores[0][1] if scores else None, subs=[o[0][1] for o in subs if o], lead=0.)
        if best: p['main'] = {'stat': k, 'value': int(best.rstrip('%')), 'pct': best.endswith('%')}
        d.append('the numbers on this card do not fit together')
    # the slot: only those this main stat can appear on, and of those the one whose items look most like this
    stat, pct = p['main']['stat'], p['main']['pct']; other = ['necklace', 'ring', 'boots', 'accessory']
    can = {'speed': ['boots'], 'crit_chance': ['necklace'], 'crit_damage': ['necklace'], 'effectiveness': ['ring'], 'resistance': ['ring']}.get(stat) or (other if pct else [{'attack': 'weapon', 'hp': 'helmet', 'defense': 'armor'}[stat]] + other)
    if (can[0] == 'weapon' and any(x['stat'] == 'defense' for x in p['subs'])) or (can[0] == 'armor' and any(x['stat'] == 'attack' for x in p['subs'])): can = other   # weapons never roll defense, armor never rolls attack
    like = [(v, l) for v, l in lib.rank('art', art_shape(card)) if l in can]; p['slot'] = like[0][1] if like else can[0]
    p['guess'] = bool(len(can) > 1 and (not like or like[0][0] < .86))   # nothing it has learned looks quite like this yet
    if p['guess'] and can[0] == 'necklace': p['slot'] = 'accessory'; p['guess'] = False   # which of the three makes no difference to the verdict
    if p['guess'] and not pct: p['slot'] = can[0]   # flat main stats nearly always belong to the weapon, helmet or armor
    return p
