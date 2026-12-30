"""Learns what every item looks like from the Inventory screen. The open tab says which slot the items belong to."""
import cv2, numpy as np
from reader import Z, clear
SLOTS = ('weapon', 'helmet', 'armor', 'necklace', 'ring', 'boots')
W0 = 1044.                                       # window width these positions were measured at
TABS = [149, 213, 278, 342, 406, 471, 533]       # all, weapon, helmet, armor, necklace, ring, boots
COLS = [154.5 + 80.75 * i for i in range(7)]

def tab(im):
    """Which slot tab is open: a slot name, 'all', or None when this is not the inventory."""
    u = im.shape[1] / W0; h = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); r = []
    for x in TABS:
        p = h[int(100 * u):int(112 * u), int((x - 26) * u):int((x + 26) * u)]; r.append(float(cv2.inRange(p, (95, 90, 90), (118, 255, 255)).mean() / 255))
    k = int(np.argmax(r)); rest = sorted(r)[-2]
    return (('all',) + SLOTS)[k] if r[k] > .6 and rest < .25 else None

def rows(im, cols=COLS, u=None, top=118):
    """Vertical centres of the yellow scores under the items, wherever the list is scrolled to."""
    u = u or im.shape[1] / W0; h = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); m = cv2.inRange(h, (22, 70, 170), (34, 255, 255)); line = np.zeros(im.shape[0])
    for x in cols: line += m[:, int((x - 13) * u):int((x + 13) * u)].mean(1) / 255
    line = np.convolve(line, np.ones(max(3, int(12 * u))) / 12, 'same'); out = []
    for y in np.argsort(-line):
        if line[y] < .5: break
        if y > (top + 60) * u and all(abs(y - o) > 80 * u for o in out): out.append(int(y))
    return sorted(out)

def items(im, cols=COLS, u=None, top=118):
    """Item pictures in the same shape the card reader uses."""
    u = u or im.shape[1] / W0; k = 1.022 * u; out = []
    for y in rows(im, cols, u, top):
        for x in cols:
            cx, cy = x * u - 4.6 * k, y - 40 * k; M = np.float32([[24 / (36 * k), 0, 12 - cx * 24 / (36 * k)], [0, 24 / (34 * k), 12 - cy * 24 / (34 * k)]])
            if cy - 20 * k < (top - 4) * u or cy + 20 * k > im.shape[0]: continue
            q = im[int(cy - 17 * k):int(cy + 17 * k), int(cx - 18 * k):int(cx + 18 * k)]
            if q.size == 0 or q.std() < 25: continue
            out.append(((x, y), clear(cv2.GaussianBlur(cv2.resize(q.astype(np.float32), (24, 24), interpolation=cv2.INTER_AREA) / 255, (0, 0), .8))))
    return out
