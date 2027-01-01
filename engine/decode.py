"""Reads a line of text by weighing every way to cut it into characters, using only readings the game could show."""
import cv2, numpy as np
from reader import shape, unit, text_strip, TEXT

def ink(strip, far=26):
    g = strip.astype(np.float32); g -= np.percentile(g, 25); top = np.percentile(g, 99.5)
    if top < 22: return None, []
    g = np.clip(g / top, 0, 1); c = g.max(0); loc = cv2.dilate(c[None], np.ones((1, 49), np.uint8))[0]; on = (c > .3 * loc) & (c > .13); runs = []; x = 0
    while x < len(on):
        if on[x]:
            e = x
            while e < len(on) and on[e]: e += 1
            if e - x >= 2 and c[x:e].max() > .36: runs.append([x, e])      # fainter marks are background light
            x = e
        else: x += 1
    for i in range(1, len(runs)):
        if runs[i][0] - runs[i - 1][1] > far: runs = runs[:i]; break      # far from the text
    return g, runs

def spans(g, runs, most=4):
    """All candidate characters as (from, to), plus the points a reading may pass through."""
    p = g.sum(0); cuts = []
    for a, b in runs:
        mids = [k for k in range(a + 5, b - 4) if p[k] <= p[k - 1] and p[k] <= p[k + 1] and p[k] < .8 * p[a:b].max()] if b - a > 14 else []
        cuts.append((a, [a] + sorted(sorted(mids, key=lambda k: p[k])[:most if b - a > 50 else 4]) + [b]))
    pts = []   # every boundary: (x where a character may start, x where the one before may end)
    out = []
    for i, (_, c) in enumerate(cuts):
        for u, a in enumerate(c[:-1]):
            for v in range(u + 1, len(c)): out.append(((i, u), (i, v) if v < len(c) - 1 else (i + 1, 0), a, c[v]))
            for j in (i + 1, i + 2):   # a faint character can fall apart into neighbouring runs
                if j < len(cuts) and runs[j][0] - runs[j - 1][1] <= 6:
                    d = cuts[j][1]
                    for v in range(1, len(d)):
                        if d[v] - a <= 42: out.append(((i, u), (j, v) if v < len(d) - 1 else (j + 1, 0), a, d[v]))
                else: break
    return [s for s in out if s[3] - s[2] <= 46], (len(cuts), 0)

def fill(lib):
    """A character one text size has never shown is borrowed from another size."""
    for kind in TEXT:
        for other in TEXT:
            for l, a in lib.d.get(other, {}).items():
                if l.isdigit() and l not in lib.d.get(kind, {}): [lib.add(kind, l, s) for s in a[:4]]

def rates(lib, kind, shapes):
    """Similarity of each candidate to each known character."""
    if kind not in lib.fast or len(lib.fast[kind]) != 3:
        L = [(l, e) for l, a in lib.d[kind].items() for e in a[:: max(1, len(a) // 28)][:36]]; names = np.array([l for l, _ in L]); lib.fast[kind] = names, unit(np.array([cv2.resize(e, (24, 24), interpolation=cv2.INTER_AREA) for _, e in L])), sorted(set(names))
    names, M, labels = lib.fast[kind]
    S = np.array([cv2.resize(np.roll(s, d, (0, 1)), (24, 24), interpolation=cv2.INTER_AREA) for s in shapes for d in ((0, 0), (0, 1), (0, -1), (1, 0), (-1, 0))]); V = (unit(S) @ M.T).reshape(len(shapes), 5, -1).max(1)
    return labels, np.stack([V[:, names == l].max(1) for l in labels], 1)

def grammar(kind, unit_rule):
    """Next allowed states after a character. unit_rule: '%' must, '' must not, None either."""
    def step(st, ch):
        part, n, pct = st
        if kind == 'score': return ('n', n + 1, pct) if ch.isdigit() and n < 3 else None
        if part == 'n':
            if ch.isdigit() and n < 4: return ('n', n + 1, pct)
            if ch == ',' and kind == 'main' and n == 1: return ('n', 1, pct)
            if ch == '%' and n and unit_rule != '': return ('u', 0, True)
            if ch == '(' and kind == 'sub' and n and unit_rule != '%': return ('p', 0, False)
        if part == 'u' and ch == '(' and kind == 'sub': return ('p', 0, True)
        if part == 'p' and ch == '+': return ('a', 0, pct)
        if part == 'a':
            if ch.isdigit() and n < 2 + (not pct): return ('a', n + 1, pct)
            if n and ch == ('%' if pct else ')'): return ('c', 0, pct) if pct else ('o', 0, pct)
        if part == 'c' and ch == ')': return ('o', 0, pct)
        if part == 'o' and ch == '(': return ('r', 0, pct)
        if part == 'r' and n == 0 and ch in '12345': return ('r', 1, pct)
        if part == 'r' and n == 1 and ch == ')': return ('end', 0, pct)
    def done(st): return st[0] == 'end' or (st[0] == 'u') or (st[0] == 'n' and st[1] and (kind == 'score' or unit_rule != '%'))
    return step, done

def missing(st, ch):
    """A bracket or plus so thin that a small window never drew it: (what was not seen, the state after the character that was)."""
    part, n, pct = st
    if part == 'o' and ch in '12345': return '(', ('r', 1, pct)
    if ch == '(' and (part == 'c' or part == 'a' and n and not pct): return ')', ('r', 0, pct)
    if ch == '+' and (part == 'u' or part == 'n' and n): return '(', ('a', 0, pct)

def read(lib, card, kind, row=0, rule=None, text=None, keep=8, far=26, loose=False):
    """The best readings of a line as [(text, quality 0-1, characters)]. With 'text' given, only that reading: used for learning."""
    g, runs = ink(text_strip(card, kind, row), far)
    if g is None or not runs: return []
    sp, end = spans(g, runs, 8 if loose else 4); sh = [shape(g[:, a:b]) for _, _, a, b in sp]; labels, V = rates(lib, kind, sh); step, done = grammar(kind, rule); by = {}
    for k, s in enumerate(sp): by.setdefault(s[0], []).append(k)
    plus = labels.index('+') if '+' in labels else None      # after '(' only a plus can come, however broken a small window draws it
    likely = [[i for i in np.argsort(-v)[:6] if v[i] > .5] for v in V]
    total = sum(b - a for a, b in runs); beam = {(0, 0): [(0., '', ('n', 0, False), [])]}; order = sorted({s[0] for s in sp} | {s[1] for s in sp})
    for at in order:
        now = sorted(beam.get(at, []), key=lambda q: -q[0])[:16 if text is None else 200]
        if at == end: beam[at] = now; break
        for sc, tx, st, path in now:
            for k in by.get(at, ()):
                w = sp[k][3] - sp[k][2]
                for li in (range(len(labels)) if text is not None else likely[k] if st[0] != 'p' or plus is None or plus in likely[k] else likely[k] + [plus]):
                    ch = labels[li]
                    if text is not None:
                        if len(tx) >= len(text) or text[len(tx)] != ch: continue
                        ns = st
                    else:
                        ns = step(st, ch)
                        if ns is None and st[0] == 'p' and ch.isdigit(): beam.setdefault(sp[k][1], []).append((sc + w * (V[k, li] - 1) - 4, tx + '+' + ch, ('a', 1, st[2]), path + [k])); continue      # or it is too faint to see at all
                        if ns is None and loose and kind == 'sub' and missing(st, ch): un, ns = missing(st, ch); beam.setdefault(sp[k][1], []).append((sc + w * (V[k, li] - 1) - 4, tx + un + ch, ns, path + [k])); continue
                        if ns is None: continue
                    beam.setdefault(sp[k][1], []).append((sc + w * (V[k, li] - 1), tx + ch, ns, path + [k]))
    best = {}
    for sc, tx, st, path in beam.get(end, []):
        if loose and text is None and st[0] == 'r' and st[1]: sc, tx, st = sc - 4, tx + ')', ('end', 0, st[2])
        if (tx == text) if text is not None else done(st):
            q = 1 + sc / max(total, 1)
            if tx not in best or q > best[tx][0]: best[tx] = (q, path)
    r = sorted(((q, t, p) for t, (q, p) in best.items()), key=lambda x: -x[0])[:keep]
    return [(t, q, [sh[k] for k in p], (q - 1) * total / 20) for q, t, p in r]   # last: total mismatch, counted in characters
