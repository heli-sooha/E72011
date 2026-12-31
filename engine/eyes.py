"""Turns pictures of the game window into what the page shows. Used by the website in the browser and by the tests."""
import io, os, time
import cv2, numpy as np
import inventory
from judge import judge
from reader import HERE, Library, art_shape, by_outline, by_title, crop, has_piece, patch, read_piece

BLOCKED = 8.    # seconds a slightly different number must last before it is believed over the first read
RECHECK = 20.   # seconds before a card is read again even if it looks the same
NUDGE = ((0, 0), (0, .6), (0, -.6), (0, 1.1), (.6, .3), (-.6, .3), (0, -1.1))   # screen pixels; the grid is only found to about a pixel, so an unclear card is looked at slightly differently each time

def outline(c):
    """A small grey copy, sharp enough that one changed digit always shows (see changes.py)."""
    g = cv2.GaussianBlur(cv2.resize(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY), (195, 102), interpolation=cv2.INTER_AREA), (0, 0), .7).astype(np.float32)
    return (g - cv2.GaussianBlur(cv2.erode(g, np.ones((7, 7), np.uint8)), (0, 0), 3)).astype(np.int16)      # without the background, which moves and lights up all the time

def replaced(a, b):
    """A new or levelled piece: the score and the stats changed, or stats on lines too far apart for a mouse pointer to cover both."""
    d = np.abs(a - b); rows = [d[int(y) - 4:int(y) + 5, 78:190].max() >= 40 for y in (16.5, 37.5, 54.5, 71.5, 88.5)]
    return (d[77:92, 18:56].max() >= 40 and any(rows)) or any(rows[i] and rows[j] for i in range(5) for j in range(i + 2, 5))

def png(im):
    return cv2.imencode('.png', cv2.addWeighted(im, 1.5, cv2.GaussianBlur(im, (0, 0), 2), -.5, 0))[1].tobytes()

class Eyes:
    def __init__(self, saved=None, batch=16):
        self.lib = Library(os.path.join(HERE, 'glyphs.npz')); self.mine = Library(); self.batch = batch; self.seen = {}; self.pics = {}; self.n = 0; self.still = None; self.news = False; self.grid = None
        if saved:
            z = np.load(io.BytesIO(saved))
            for k in z.files: slot = k.split('|')[0]; a = z[k].astype(np.float32) / 255; self.mine.add('art', slot, a); self.lib.add('art', slot, a)
    def memory(self):
        """The item pictures learned from the inventory, as bytes to keep for next time."""
        self.news = False; b = io.BytesIO(); np.savez_compressed(b, **{f'{l}|{i}': (a * 255).astype(np.uint8) for l, v in self.mine.d.get('art', {}).items() for i, a in enumerate(v)}); return b.getvalue()
    def known(self): return {s: len(self.lib.d.get('art', {}).get(s, [])) for s in inventory.SLOTS}
    def see(self, im):
        r = self.look(im)
        if r is not None: return {'status': 'live', 'pieces': r, 'more': len(self.seen) < 16 or any(o['new'] or o.get('old') for o in self.seen.values())}
        return self.learn(im) or {'status': 'elsewhere', 'pieces': []}
    @staticmethod
    def facts(p):
        """What makes a piece that piece. None for an empty slot, 'unclear' when the read cannot be trusted."""
        if p is None: return None
        return 'unclear' if p['doubt'] else (p['grade'], p['other'], p['level'], p['enh'], p['set'], p['slot'], str(p['main']), str(p['subs']))
    @staticmethod
    def kin(p, q):
        same = lambda x: (x['grade'], x['other'], x['level'], x['enh'], x['set'], x['slot'], x['score'], str(x['main']), [(s['stat'], s['rolls']) for s in x['subs']])
        return bool(p and q) and not q['doubt'] and same(p) == same(q)
    def proven(self, cards, small):
        """At least one piece reads cleanly: its level, main stat, rolls and score all add up, which artwork never does."""
        if any(o['piece'] and not o['piece']['doubt'] and np.abs(o['small'] - small[i]).max() < 12 for i, o in self.seen.items()): return True
        for c in cards:
            try:
                if has_piece(c) and self.facts(read_piece(self.lib, c)) not in (None, 'unclear'): return True
            except Exception: pass
        return False
    def look(self, im):
        """One picture in, sixteen reads out. A piece that has been read stays as it is until a clean read, seen twice, says it was levelled or swapped."""
        b = by_title(im); sure = bool(b); b = b or by_outline(im)
        if len(b) != 16: return None      # another screen: remember everything for when this one is back
        if self.grid and self.grid[0] == im.shape and max(abs(p - q) for A, B in zip(self.grid[1], b) for p, q in zip(A, B)) < 1.6: b = self.grid[1]      # the same place, found a hair differently: hold still, or every piece looks changed
        else: self.grid = im.shape, b
        t = time.time(); cards = [crop(im, q) for q in b]; small = [outline(c) for c in cards]; todo = []
        if not sure and not self.proven(cards, small): return None      # frames without the title: artwork, unless a piece really reads
        for i in range(16):
            o = self.seen.get(i)
            if not has_piece(cards[i]):      # an empty box is plain to see, so all of them are settled in every look
                if o is None or o['facts'] is None and not o.get('old') or t - o.setdefault('gone', t) >= .6: self.seen[i] = {'small': small[i], 'base': small[i], 'facts': None, 'piece': None, 'new': False, 'old': False, 'n': 0, 'again': t + RECHECK, 'tries': 0, 'at': t}
                else: o['old'] = True      # gone for a moment only is an animation
                continue
            if o is not None: o.pop('gone', None)
            if o is None: todo.append((0, 0, i))
            elif np.abs(o['small'] - small[i]).max() >= 12:
                todo.append((0, o['at'], i)); o['old'] = replaced(o['base'], small[i])      # against the picture it was first read from, so a moving mouse never adds up
            elif t >= o['again']: todo.append((1, o['at'], i))
        for *_, i in sorted(todo)[:self.batch]:      # a few at a time, so the page fills in as it goes. Whoever waited longest goes first: a glowing piece looks changed every time and must not hold up the others
            if i in self.seen: self.seen[i]['at'] = t
            o = self.seen.get(i); dx, dy = NUDGE[(o or {}).get('tries', 0) % len(NUDGE)]; x, y, w, h = b[i]
            try: p = read_piece(self.lib, crop(im, (x + dx, y + dy, w, h)) if dx or dy else cards[i])
            except Exception as e: print('card', i + 1, repr(e)); continue      # one bad card never stops the other fifteen
            f = self.facts(p)
            if o is not None:
                o['tries'] = o.get('tries', 0) + 1 if f == 'unclear' else 0
                if o['tries'] and o['tries'] % len(NUDGE) == 0: self.grid = None      # still unclear after every nudge: find the grid afresh
            if o is None:      # first look at this slot: show it at once, then confirm it
                self.seen[i] = {'small': small[i], 'base': small[i], 'facts': f, 'piece': self.finish(i, p, cards[i]), 'new': f, 'n': 0, 'again': t + (.4 if f == 'unclear' else 0), 'tries': int(f == 'unclear'), 'at': t}; self.seen[i]['new'] = f != 'unclear'; continue
            o['small'] = small[i]
            if f == o['facts'] and f != 'unclear': o.update(base=small[i] if o.get('old') else o['base'], new=False, old=False, n=0, maybe=0, again=t + RECHECK + i * .5); continue
            if f == 'unclear': o.update(new=False, n=0, maybe=0, again=t + .5); continue      # the mouse or an animation is in the way: keep what is known
            if o.get('maybe') != f: o.update(maybe=f, n=0, since=t)
            o['n'] += 1
            if not o.get('old') and self.kin(p, o['piece']) and t - o['since'] < BLOCKED: o.update(new=False, again=t + .5); continue      # same card and score with one number off: something covers it
            if o['n'] >= (1 if o['facts'] == 'unclear' or o.get('old') and f is not None else 3 if f is None else 2): o.update(old=False, base=small[i], facts=f, piece=self.finish(i, p, cards[i]), new=True, n=0, again=t + 1)      # looked at again in a second, in case the game was still animating
            else: o.update(new=True, again=t + (.25 if f is None else 0))
        return [{**o['piece'], 'old': True} if o and o['piece'] and o.get('old') else o and o['piece'] for o in map(self.seen.get, range(16))]
    def finish(self, i, p, c):
        """Add the verdict and the picture to a read."""
        if p is None: return None
        self.n += 1; self.pics[self.n] = png(patch(c, 40, 38.5, 68, 68)); return {**p, 'id': self.n, 'call': None if p['doubt'] else judge(p)}
    def learn(self, im):
        """On the inventory screen, the open tab names the slot of every item under it."""
        top = im.shape[0] - round(im.shape[1] * 587 / 1044)      # a shared window comes with its title bar
        if 0 < top < im.shape[0] * .15: im = im[top:]
        slot = inventory.tab(im)
        if slot is None: self.still = None; return None
        if slot == 'all': self.still = None; return {'status': 'inventory', 'pieces': [], 'known': self.known()}
        small = cv2.resize(im, (200, 112), interpolation=cv2.INTER_AREA).astype(np.int16); calm = self.still is not None and self.still[0] == slot and np.abs(self.still[1] - small).mean() < 1.5; self.still = slot, small
        if calm:      # two pictures alike: the list has finished loading and is not being scrolled
            for _, a in inventory.items(im):
                r = self.lib.rank('art', a)
                if not r or r[0][1] != slot or r[0][0] < .93: self.lib.add('art', slot, a); self.mine.add('art', slot, a); self.news = True
        return {'status': 'learning', 'slot': slot, 'pieces': [], 'known': self.known()}
