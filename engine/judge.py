"""Strict verdicts. Speed first, then main stat, then how good the rolls are and who could wear it. Set never decides anything."""
import json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))

# ---- the rules, all in one place ----
SPEED_GOAL = 18                                         # a finished speed sub worth keeping on its own; 15 to 17 is only "eh" and needs help
FIT_GOAL = {85: 7.0, 88: 7.5}                                          # a good piece: useful stats worth this many max rolls, out of a perfect 9; level 88 rolls higher, so its bar is higher
GO_FIT = {0: .03, 3: .08, 6: .20, 9: .35, 12: .50}      # lowest chance of a good piece that still earns the next roll: easy at first, strict later
GO_SPEED = {0: .003, 3: .025, 6: .10, 9: .30, 12: .50}  # chasing speed: any real speed start earns one roll, then it has to keep landing
SPEED_HITS = {3: 1, 6: 1, 9: 2, 12: 3}                  # speed that keeps hitting always earns the next roll: any hit up to +6, then only while it can still reach the goal
GO_QUAD = {0: 2, 3: .035, 6: .12, 9: .30, 12: .45}         # chasing 4 or more rolls in one useful stat, from the first strong hit on
# one roll: (values, how often). Close to what the game shows, not official numbers
def even(a, b): return list(range(a, b + 1)), [1 / (b - a + 1)] * (b - a + 1)
ROLLS = {85: {'%': even(4, 8), 'speed': ([2, 3, 4, 5], [.1, .4, .42, .08]), 'crit_chance': even(3, 5), 'crit_damage': even(4, 7), 'hp': even(157, 202), 'attack': even(33, 46), 'defense': even(28, 35)},
         88: {'%': even(5, 9), 'speed': ([3, 4, 5], [.35, .45, .2]), 'crit_chance': even(3, 6), 'crit_damage': even(4, 8), 'hp': even(178, 229), 'attack': even(37, 53), 'defense': even(32, 40)}}
TOP = {85: {'%': 8, 'speed': 4, 'crit_chance': 5, 'crit_damage': 7, 'hp': 202, 'attack': 46, 'defense': 35}, 88: {'%': 9, 'speed': 5, 'crit_chance': 6, 'crit_damage': 8, 'hp': 229, 'attack': 53, 'defense': 40}}
NAME = {'hp': 'HP', 'speed': 'speed', 'attack': 'attack', 'defense': 'defense', 'crit_chance': 'crit chance', 'crit_damage': 'crit damage', 'effectiveness': 'effectiveness', 'resistance': 'effect resistance'}
PCT = ['hp', 'attack', 'defense', 'effectiveness', 'resistance']; ALL = PCT + ['speed', 'crit_chance', 'crit_damage']; FLAT = ('hp', 'attack', 'defense')

def heroes():
    t = open(os.path.join(HERE, '..', 'heroes.js'), encoding='utf8').read(); return [h for h in json.loads(t[t.index('['):t.rindex(']') + 1]) if h['p'] and not h['ig'] and h['c'] != 'none']
HEROES = heroes(); WANT4 = np.array([[s in h['p'] for s in ALL] for h in HEROES], float); WANT5 = np.array([[s in h['p'] or s == h['x'] for s in ALL] for h in HEROES], float)
kind = lambda stat, pct: stat if stat in ('speed', 'crit_chance', 'crit_damage') or (stat in FLAT and not pct) else '%'
say = lambda s, pct=True: NAME[s] if s not in FLAT or pct else 'flat ' + NAME[s]
def join(a): return a[0] if len(a) == 1 else ', '.join(a[:-1]) + ' and ' + a[-1]

def judge(p, sims=9000):
    lv = p['level'] if p['level'] in ROLLS else 85; top = TOP[lv]; R = np.random.default_rng(7); e = p['enh']; subs = p['subs']; n = len(subs); main = p['main']
    fixed = p['slot'] in ('weapon', 'helmet', 'armor'); WANT = WANT4 if fixed else WANT5   # a chosen main stat already covers one wanted stat, so look one further
    flat = not fixed and main['stat'] in FLAT and not main['pct']
    def cap(s):      # the most one roll can give; level 85 speed is nearly always 4 at best, but a rare 5 exists
        k = kind(s['stat'], s['pct']); return 5 if k == 'speed' and (s['value'] - s['added'] > top[k] or s['added'] > top[k] * s['rolls']) else top[k]
    rolls = [{'stat': s['stat'], 'pct': s['pct'], 'value': s['value'], 'rolls': s['rolls'], 'max': cap(s) * (1 + s['rolls']), 'added': s['added'],
              'q': min(1, s['value'] / (cap(s) * (1 + s['rolls']))), 'rq': min(1, s['added'] / (cap(s) * s['rolls'])) if s['rolls'] else None} for s in subs]
    # who could use it: the main stat has to be one the hero builds, unless the slot has no choice
    ok = np.ones(len(HEROES), bool) if fixed else np.zeros(len(HEROES), bool) if flat else WANT4[:, ALL.index(main['stat'])] > 0
    # play the remaining rolls out many times
    left = [k for k in (3, 6, 9, 12, 15) if k > e]; val = np.tile([float(s['value']) for s in subs], (sims, 1)); st = [(s['stat'], s['pct']) for s in subs]; first = np.full(sims, -1); after = None; strong = np.zeros(sims, bool); count = np.tile([s['rolls'] for s in subs], (sims, 1))
    draw = lambda s, pct, k: R.choice(ROLLS[lv][kind(s, pct)][0], k, p=ROLLS[lv][kind(s, pct)][1])
    extra = {'heroic': 1, 'rare': 2, 'good': 3}.get(p['grade'], 0); unlock = [12 - 3 * i for i in range(extra)][::-1]; new = np.zeros((sims, len(ALL)))
    for i, k in enumerate(left):
        if k in unlock and n < 4:   # lower grades gain a stat here instead of a roll
            free = [s for s in ALL if (p['slot'], s) not in (('weapon', 'defense'), ('armor', 'attack')) and (s, s in PCT) not in st and not (s == main['stat'] and main['pct'])]; pick = R.integers(0, len(free) + 3, sims)   # the +3 are flat stats, which help nobody
            for j, s in enumerate(free): m = pick == j; new[m, ALL.index(s)] += draw(s, s in PCT, m.sum()) / top[kind(s, True)]
            continue
        hit = R.integers(0, n, sims)
        if i == 0: first = hit
        for j, (s, pct) in enumerate(st):
            m = hit == j; got = draw(s, pct, m.sum()); val[m, j] += got; count[m, j] += 1
            if i == 0: strong[m] = got >= .85 * top[kind(s, pct)]
        if i == 0: after = val.copy(), count.copy()
    unit = np.zeros((sims, len(ALL))) + new
    for j, (s, pct) in enumerate(st):
        if pct or s not in FLAT: unit[:, ALL.index(s)] += val[:, j] / top[kind(s, pct)]
    spd = next((val[:, j] for j, (s, _) in enumerate(st) if s == 'speed'), np.zeros(sims))
    W = np.unique(WANT[ok], axis=0) if ok.any() else np.zeros((1, len(ALL))); fit = (unit @ W.T).max(1)
    fast, good = spd >= SPEED_GOAL, (fit >= FIT_GOAL[lv]) | ((spd >= 15) & (fit >= FIT_GOAL[lv] - .8)); quad = np.zeros(sims, bool)
    for j, (s, pct) in enumerate(st):
        if (pct or s not in FLAT) and s != 'speed' and ok.any(): quad |= (count[:, j] >= 4) & (val[:, j] >= .78 * top[kind(s, pct)] * (1 + count[:, j]))   # any stat but a flat one is worth a 4 or 5 roll piece
    keep = fast | good | quad
    # heroes for this piece as it stands
    now = np.zeros(len(ALL))
    for s in subs:
        if s['pct'] or s['stat'] not in FLAT: now[ALL.index(s['stat'])] += s['value'] / top[kind(s['stat'], s['pct'])]
    score = WANT @ now; who = [i for i in np.argsort([-(score[i] + .35 * any(p['set'].capitalize() in x[0] for x in HEROES[i]['s']) + min(HEROES[i]['u'], 20000) / 80000) for i in range(len(HEROES))], kind='stable') if ok[i]][:6]
    fans = [{'name': HEROES[i]['n'], 'wants': [s for s in HEROES[i]['p'] + [HEROES[i]['x']] if s and any(x['stat'] == s and (x['pct'] or s not in FLAT) for x in subs)], 'set': any(p['set'].capitalize() in x[0] for x in HEROES[i]['s'])} for i in who]
    # the call
    stage = max(k for k in (0, 3, 6, 9, 12, 15) if k <= e); pk, ps, pq = float(keep.mean()), float(fast.mean()), float(quad.mean()); speed = next((s for s in subs if s['stat'] == 'speed'), None)
    def go(at, a, b, c): return a >= GO_FIT[at] or b >= GO_SPEED[at] or c >= GO_QUAD[at]
    sj = next((j for j, (s, _) in enumerate(st) if s == 'speed'), None)
    def hitting(at, value, hits):      # the user's rule: a speed roll by +6 is always worth +9
        return (hits >= SPEED_HITS.get(at, 99)) & ((at <= 6) | (value + top['speed'] * ((15 - at) // 3) >= SPEED_GOAL))
    chase = sj is not None and bool(hitting(stage, speed['value'], speed['rolls']))
    out = {'keep': pk, 'fast': ps, 'quad': pq, 'rolls': rolls, 'heroes': fans, 'then': [], 'need': GO_FIT.get(stage)}
    if not left:
        yes = bool(keep[0]); out |= {'v': 'keep' if yes else 'stop', 'word': 'Keep' if yes else 'Not a keeper', 'next': None}
    else:
        yes = go(stage, pk, ps, pq) or chase; out |= {'v': 'roll' if yes else 'stop', 'word': f'Roll to +{left[0]}' if yes else 'Stop', 'next': left[0]}
        if (first >= 0).any():
            fly = hitting(left[0], after[0][:, sj], after[1][:, sj]) if sj is not None else np.zeros(sims, bool)
            for j, (s, pct) in enumerate(st):
                m = first == j; h = m & strong; on = lambda w: bool(w.any()) and (bool(keep[w].mean() >= .5) if left[0] == 15 else go(left[0], *(float(x[w].mean()) for x in (keep, fast, quad))) or bool(fly[w].mean() >= .5))
                out['then'].append({'stat': s, 'pct': pct, 'keep': float(keep[m].mean()) if m.any() else 0., 'go': on(m), 'high': on(h)})
            if yes and not chase and left[0] < 15 and not any(x['go'] or x['high'] for x in out['then']): out |= {'v': 'stop', 'word': 'Stop', 'pointless': True}
    # why, in plain words
    dead = [say(s['stat'], s['pct']) for s in subs if (s['stat'] in FLAT and not s['pct']) or (len(who) and not WANT[who[0], ALL.index(s['stat'])])]; why = []
    if flat: why.append(f"Flat {NAME[main['stat']]} is a dead main stat on {'boots' if p['slot'] == 'boots' else 'a ring, necklace or boots' if p['slot'] == 'accessory' else 'a ' + p['slot']}" + (', so only speed could save it' + (f", and speed is at {speed['value']}." if speed else ', and it has none.')))
    elif not fixed and not ok.any(): why.append(f"No hero in the data builds {say(main['stat'])} here.")
    if chase and left: why.append(f"Speed already took a roll, +{speed['added']}. That always earns the roll to +{left[0]}." if stage <= 6 else f"Speed took {speed['rolls']} rolls and can still reach {SPEED_GOAL}. That earns the roll to +{left[0]}.")
    if chase and out['then'] and left[0] < 15 and not any(x['go'] or x['high'] for x in out['then']): why.append(f"It is a low one, so expect to stop at +{left[0]}.")
    odds = 'Under 1%' if pk < .01 else f'About {pk:.0%}'
    if left and not flat:
        if out.get('pointless'): why.append(f"Wherever the roll to +{left[0]} lands, even a high one, the next step would be to stop. So save the roll.")
        elif out['v'] == 'stop': why.append(f"{odds} chance of ending as a good piece. The roll to +{left[0]} needs {GO_FIT[stage]:.0%}.")
        elif pk >= GO_FIT[stage]: why.append(f"{odds} chance of ending as a good piece. That is enough for the roll to +{left[0]}, which needs {GO_FIT[stage]:.0%}.")
    if speed and ps >= .005: why.append(f"Speed is at {speed['value']}. Chance of {SPEED_GOAL} or more: {ps:.0%}." if ps >= .01 else f"Speed is at {speed['value']}, with under 1% chance of {SPEED_GOAL}.")
    big = max((s for s in subs if s['rolls'] >= 1 and (s['pct'] or s['stat'] not in FLAT) and s['stat'] != 'speed'), key=lambda s: s['rolls'], default=None)
    if big and left and (pq >= .08 or (stage == 3 and pq >= GO_QUAD[3])): why.append(f"{NAME[big['stat']][0].upper() + NAME[big['stat']][1:]} already took {big['rolls']} roll{'s' if big['rolls'] > 1 else ''}, {big['added']} of {top[kind(big['stat'], big['pct'])] * big['rolls']}. It could keep hitting: {pq:.0%} chance of 4 or more.")
    if not flat and dead: why.append(f"{join(dead)[0].upper() + join(dead)[1:]} {'is' if len(dead) == 1 else 'are'} wasted on its best hero.")
    if not flat and not dead and n == 4: why.append('All four subs are useful on the same hero.')
    if left and not flat and out['v'] == 'stop' and not dead: why.append(f"Rolls so far average {np.mean([r['q'] for r in rolls]):.0%} of max, which is low.")
    low = [r for r in rolls if r['q'] < .7 and (r['pct'] or r['stat'] not in FLAT)]
    if low and not flat: why.append(f"Low rolls on {join([NAME[r['stat']] for r in low])}.")
    out['why'] = why[:4] or ['The stats are good, but the odds of a strict keeper decide it.']; return out
