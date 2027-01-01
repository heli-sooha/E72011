"""Strict verdicts. Speed first, then main stat, then how good the rolls are and who could wear it. Set never decides anything."""
import json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))

# ---- the rules, all in one place ----
SPEED_GOAL = 18                                         # a finished speed sub worth keeping on its own, counted after reforging at level 85; 15 to 17 is only "eh" and needs help
FIT_GOAL = {85: 7.5, 88: 7.5}                                          # a good piece: useful stats worth this many max rolls, out of a perfect 9
GO_FIT = {0: .02, 3: .08, 6: .20, 9: .35, 12: .50}      # lowest chance of a good piece that still earns the next roll: easy at first, strict later
GO_SPEED = {0: .003, 3: .025, 6: .10, 9: .30, 12: .50}  # chasing speed: any real speed start earns one roll, then it has to keep landing
SPEED_HITS = {3: 1, 6: 1, 9: 2, 12: 3}                  # speed that keeps hitting always earns the next roll: any hit up to +6, two by +9, three by +12 while it can still reach the goal
GO_QUAD = {0: 2, 3: .035, 6: .12, 9: .30, 12: .45}         # chasing 4 or more rolls in one useful stat, from the first strong hit on
SHORT = .8                                              # 3-stat pieces: +12 adds a random stat instead of a roll, so every roll has to land on one stat. Hard also asks this much of each roll there, as it does when a 4-stat piece hits one stat twice
# one roll: (values, how often). Close to what the game shows, not official numbers
def even(a, b): return list(range(a, b + 1)), [1 / (b - a + 1)] * (b - a + 1)
ROLLS = {85: {'%': even(4, 8), 'speed': ([2, 3, 4, 5], [.33223, .33223, .33223, .00331]), 'crit_chance': even(3, 5), 'crit_damage': even(4, 7), 'hp': even(157, 202), 'attack': even(33, 46), 'defense': even(28, 35)},
         88: {'%': even(5, 9), 'speed': ([3, 4, 5], [.35, .45, .2]), 'crit_chance': even(3, 6), 'crit_damage': even(4, 8), 'hp': even(178, 229), 'attack': even(37, 53), 'defense': even(32, 40)}}
# Otherworldly gear (purple glow) never takes a low roll. Speed odds at 85 are from the official notice, the other ranges from the official Otherworldly table; level 88 is assumed to work the same way
HIGH = {85: {'%': even(7, 8), 'speed': ([3, 4, 5], [.4975, .4975, .005]), 'crit_chance': even(4, 5), 'crit_damage': even(6, 7)}, 88: {'%': even(8, 9), 'speed': ([4, 5], [.7, .3]), 'crit_chance': even(5, 6), 'crit_damage': even(7, 8)}}
# glory: the game counts finished pieces by equipment score, in steps of 90, 95, 97, 100, 102, 105, 107 and 110, and by single high stats
LINES = {'%': (35, 40, 42, 45, 50, 55), 'speed': (18, 20, 22, 24, 25, 26, 28), 'crit_chance': (23, 25, 28, 30, 35), 'crit_damage': (35, 37, 40, 43, 48)}      # one stat alone counts for glory from these values, after reforging
GLORY = (103, 105)                                                  # the user's bars for the score: 103 always counts, 105 is the goal
USABLE = (102, 6.5)                                                 # one below still counts when a hero can use it: useful stats worth this many max rolls, about three good ones
GO_LINE = .20                                                       # Strict: an Otherworldly piece rolls on while it has this chance of reaching any glory line (103+, a usable 102, or one stat above)
GO_HARD = {0: .04, 3: .08, 6: .15, 9: .25, 12: .40}                 # Hard: only 105+ counts, or a stat with 4 or 5 rolls (GO_QUAD)
EXTRA = {'other': .5, 'hard': .5}                                   # how much better a piece must fit a hero when it is Otherworldly (its rolls are always high), and in Hard
SCORE = {'%': 1, 'speed': 2, 'crit_chance': 1.6, 'crit_damage': 8 / 7, 'attack': 3.46 / 39, 'hp': 3.09 / 174, 'defense': .125}     # what one point of a stat adds to the game's equipment score
REFORGE = {'%': [1, 3, 4, 5, 7, 8], 'speed': [0, 1, 2, 3, 4, 4], 'crit_chance': [1, 2, 3, 4, 5, 6], 'crit_damage': [1, 2, 3, 4, 6, 7], 'attack': [11, 22, 33, 44, 55, 66], 'hp': [56, 112, 168, 224, 280, 336], 'defense': [9, 18, 27, 36, 45, 54]}   # added by reforging 85 to 90, by how many rolls the stat took; how high they were makes no difference
TOP = {85: {'%': 8, 'speed': 4, 'crit_chance': 5, 'crit_damage': 7, 'hp': 202, 'attack': 46, 'defense': 35}, 88: {'%': 9, 'speed': 5, 'crit_chance': 6, 'crit_damage': 8, 'hp': 229, 'attack': 53, 'defense': 40}}
NAME = {'hp': 'HP', 'speed': 'speed', 'attack': 'attack', 'defense': 'defense', 'crit_chance': 'crit chance', 'crit_damage': 'crit damage', 'effectiveness': 'effectiveness', 'resistance': 'effect resistance'}
PCT = ['hp', 'attack', 'defense', 'effectiveness', 'resistance']; ALL = PCT + ['speed', 'crit_chance', 'crit_damage']; FLAT = ('hp', 'attack', 'defense')

def heroes():
    t = open(os.path.join(HERE, '..', 'heroes.js'), encoding='utf8').read(); return [h for h in json.loads(t[t.index('['):t.rindex(']') + 1]) if h['p'] and not h['ig'] and h['c'] != 'none']
HEROES = heroes(); WANT4 = np.array([[s in h['p'] for s in ALL] for h in HEROES], float); WANT5 = np.array([[s in h['p'] or s == h['x'] for s in ALL] for h in HEROES], float)
kind = lambda stat, pct: stat if stat in ('speed', 'crit_chance', 'crit_damage') or (stat in FLAT and not pct) else '%'
say = lambda s, pct=True: NAME[s] if s not in FLAT or pct else 'flat ' + NAME[s]
# what kind of hero a piece is for: how much each stat says so
ROLES = {'Damage': {'attack': 1.1, 'crit_chance': 1, 'crit_damage': 1}, 'Bruiser': {'hp': .8, 'defense': .8, 'crit_chance': .9, 'crit_damage': .9}, 'Tank': {'hp': 1, 'defense': 1, 'resistance': 1, 'effectiveness': .7}, 'Debuffer': {'effectiveness': 1.2, 'hp': .7, 'defense': .7, 'attack': .4}}
def role(main, subs, top, slot):
    has = [(s['stat'], s['value'] / top[kind(s['stat'], s['pct'])]) for s in subs if s['pct'] or s['stat'] not in FLAT] + ([(main['stat'], 3)] if main['pct'] else [])
    if not [s for s, _ in has if s != 'speed']: return 'Speed' if any(s == 'speed' for s, _ in has) else ''
    return max(ROLES, key=lambda r: sum(v * ROLES[r].get(s, 0) for s, v in has) + .2 * (r == 'Damage' and slot == 'weapon'))
def join(a): return a[0] if len(a) == 1 else ', '.join(a[:-1]) + ' and ' + a[-1]

def judge(p, sims=9000):
    lv = p['level'] if p['level'] in ROLLS else 85; top = TOP[lv]; other = bool(p.get('other')); odds_of = {**ROLLS[lv], **(HIGH[lv] if other else {})}; R = np.random.default_rng(7); e = p['enh']; subs = p['subs']; n = len(subs); main = p['main']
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
    draw = lambda s, pct, k: R.choice(odds_of[kind(s, pct)][0], k, p=odds_of[kind(s, pct)][1])
    extra = {'heroic': 1, 'rare': 2, 'good': 3}.get(p['grade'], 0); unlock = [12 - 3 * i for i in range(extra)][::-1]; new = np.zeros((sims, len(ALL))); added = []
    for i, k in enumerate(left):
        if k in unlock and n < 4:   # lower grades gain a stat here instead of a roll
            free = [s for s in ALL if (p['slot'], s) not in (('weapon', 'defense'), ('armor', 'attack')) and (s, s in PCT) not in st and not (s == main['stat'] and main['pct'])]; pick = R.integers(0, len(free) + 3, sims)   # the +3 are flat stats, which help nobody
            for j, s in enumerate(free): m = pick == j; new[m, ALL.index(s)] += draw(s, s in PCT, m.sum()) / top[kind(s, True)]
            added.append((free, pick)); continue
        hit = R.integers(0, n + len(added), sims)      # a stat gained on the way can take the later rolls too
        for a, (free, pick) in enumerate(added):
            for j, s in enumerate(free): m = (hit == n + a) & (pick == j); new[m, ALL.index(s)] += draw(s, s in PCT, m.sum()) / top[kind(s, True)]
        if i == 0: first = hit
        for j, (s, pct) in enumerate(st):
            m = hit == j; got = draw(s, pct, m.sum()); val[m, j] += got; count[m, j] += 1
            if i == 0: strong[m] = got >= (1 if other else .85) * top[kind(s, pct)]
        if i == 0: after = val.copy(), count.copy()
    more = sum(k not in unlock for k in left)
    for r in rolls: k = kind(r['stat'], r['pct']); r['best'] = r['value'] + top[k] * more + (REFORGE[k][min(5, r['rolls'] + more)] if lv == 85 else 0)      # if everything left lands here at its highest, reforging included
    unit = np.zeros((sims, len(ALL))) + new
    for j, (s, pct) in enumerate(st):
        if pct or s not in FLAT: unit[:, ALL.index(s)] += val[:, j] / top[kind(s, pct)]
    spd = next((val[:, j] for j, (s, _) in enumerate(st) if s == 'speed'), np.zeros(sims))
    W = np.unique(WANT[ok], axis=0) if ok.any() else np.zeros((1, len(ALL))); fit = (unit @ W.T).max(1)
    bonus = lambda hits: np.array(REFORGE['speed'])[np.minimum(hits, 5)] if lv == 85 else 0
    sj = next((j for j, (s, _) in enumerate(st) if s == 'speed'), None); spd = spd + (bonus(count[:, sj]) if sj is not None else 0)      # what the speed ends at once reforged
    # the user's rule: at +3 only a wasted roll (the lowest one, or a flat stat) on stats that pull in different directions is a stop
    mine = np.zeros(len(ALL)); [mine.__setitem__(ALL.index(s), 1) for s, pct in st if pct or s not in FLAT]; team = int((W @ mine).max()); polar = team <= n - 2
    waste = lambda s, pct, got: (s in FLAT and not pct) | (got <= ROLLS[lv][kind(s, pct)][0][0])
    def twin(extra=None):      # every roll so far, by +6 or +9, was high and one hero wants them, along with all but one of the subs
        got = [s for s in subs if s['rolls']]; hits = sum(s['rolls'] for s in got) + (extra is not None); need = {ALL.index(s['stat']) for s in got} | ({ALL.index(st[extra][0])} if extra is not None else set())
        if hits < 2 or other or not ok.any() or any((s['stat'] in FLAT and not s['pct']) or s['added'] < .85 * top[kind(s['stat'], s['pct'])] * s['rolls'] for s in got) or (extra is not None and st[extra][0] in FLAT and not st[extra][1]): return False
        return any(all(w[i] for i in need) and w @ mine >= n - 1 for w in W)
    used = sum(s['rolls'] for s in subs); short = extra > 0 and used > 0
    def alone(at, j, value, added, hits, hard):      # a 3-stat piece goes on only while every roll sits on this one stat, and that stat can still get there
        s, pct = st[j]; k = kind(s, pct); more = sum(x > at and x not in unlock for x in (3, 6, 9, 12, 15))
        if (s in FLAT and not pct) or not (ok.any() or s == 'speed'): return added * 0 > 1
        good = value + top[k] * more + bonus(hits + more) >= SPEED_GOAL if s == 'speed' else (hits + more >= 4) & (added + top[k] * more >= .78 * top[k] * (hits + more))
        if at == 3: good = good & (added > ROLLS[lv][k][0][0])
        return good & (added >= SHORT * top[k] * hits) if hard and s != 'speed' else good
    def call(hard):
        goal = FIT_GOAL[lv] + EXTRA['other'] * other + EXTRA['hard'] * hard - (0 if left else .1)      # deleting is for good, so a finished piece is never lost over a hair
        fast, good = spd >= SPEED_GOAL, (fit >= goal) | ((spd >= 15) & (fit >= goal - .8)); quad = np.zeros(sims, bool)
        for j, (s, pct) in enumerate(st):
            if (pct or s not in FLAT) and s != 'speed' and (ok.any() or other): quad |= (count[:, j] >= 4) & (val[:, j] - subs[j]['value'] + subs[j]['added'] >= .78 * top[kind(s, pct)] * count[:, j])   # any stat but a flat one is worth a 4 or 5 roll piece; the rolls have to be good, a weak start is forgiven
        keep = fast | good | quad
        # the equipment score once it is +15 and, at level 85, reforged
        final = np.full(sims, 26.); before = 24. + sum(SCORE[kind(s, pct)] * val[0, j] for j, (s, pct) in enumerate(st))
        lines, anyway = [], np.zeros(sims, bool)
        for j, (s, pct) in enumerate(st):
            k = kind(s, pct); end = val[:, j] + (np.array(REFORGE[k])[np.minimum(count[:, j], 5)] if lv == 85 else 0); final += SCORE[k] * end
            if k in LINES: a = end >= LINES[k][0]; anyway |= a; lines.append({'stat': s, 'from': LINES[k][0], 'p': float(a.mean()), 'best': max([l for l in LINES[k] if (end >= l).mean() >= (.05 if left else .5)], default=0)})
        final = np.floor(final + 1e-6); top3, g2 = (final >= g for g in GLORY); use = (final == USABLE[0]) & (fit >= USABLE[1]); g1 = top3 | use; anyway |= g1; lines.sort(key=lambda x: -x['p'])
        if other and not left: keep = keep | anyway
        # heroes for this piece as it stands
        now = np.zeros(len(ALL))
        for s in subs:
            if s['pct'] or s['stat'] not in FLAT: now[ALL.index(s['stat'])] += s['value'] / top[kind(s['stat'], s['pct'])]
        score = WANT @ now; who = [i for i in np.argsort([-(score[i] + .35 * any(p['set'].capitalize() in x[0] for x in HEROES[i]['s']) + min(HEROES[i]['u'], 20000) / 80000) for i in range(len(HEROES))], kind='stable') if ok[i]][:6]
        fans = [{'name': HEROES[i]['n'], 'wants': [s for s in HEROES[i]['p'] + [HEROES[i]['x']] if s and any(x['stat'] == s and (x['pct'] or s not in FLAT) for x in subs)], 'set': any(p['set'].capitalize() in x[0] for x in HEROES[i]['s'])} for i in who]
        # the call
        stage = max(k for k in (0, 3, 6, 9, 12, 15) if k <= e); pk, ps, pq = float(keep.mean()), float(fast.mean()), float(quad.mean()); speed = next((s for s in subs if s['stat'] == 'speed'), None)
        def go(at, a, b, c): return a >= GO_FIT[at] or b >= GO_SPEED[at] or c >= GO_QUAD[at]
        def glory(at, a, b): return other and bool((a >= GO_LINE and not hard) or b >= GO_HARD[at])
        shine = {'mid': int(np.median(final)), 'low': int(np.percentile(final, 2)), 'high': int(np.percentile(final, 98)), 'p103': float(top3.mean()), 'usable': float(use.mean()), 'p105': float(g2.mean()), 'any': float(anyway.mean()), 'lines': [x for x in lines if x['p'] >= .05][:2], 'now': p.get('score') or int(before)} if other else None
        def hitting(at, value, hits):      # the user's rules: a speed roll by +6 is always worth +9, and two by +9 are always worth +12
            more = (15 - at) // 3; return (hits >= SPEED_HITS.get(at, 99)) & ((at <= 6) | (value + top['speed'] * more + bonus(hits + more) >= SPEED_GOAL))
        hit3 = next((s for s in subs if s['rolls']), None) if stage == 3 else None; wasted = hit3 is not None and bool(waste(hit3['stat'], hit3['pct'], hit3['added'])); early = hit3 is not None and not hard and bool(ok.any()) and not (wasted and polar)
        chase = sj is not None and bool(hitting(stage, speed['value'], speed['rolls']))
        both = stage in (6, 9) and not hard and bool(twin())
        one = next((j for j, s in enumerate(subs) if s['rolls'] == used), None) if used else None; solo = subs[one] if one is not None else None
        pure = short and solo is not None and bool(alone(stage, one, np.float64(solo['value']), np.float64(solo['added']), used, hard))
        if short: chase = early = both = False
        elif hard and stage == 6 and not other and ok.any() and solo is not None and used == 2 and solo['stat'] != 'speed' and (solo['pct'] or solo['stat'] not in FLAT) and solo['added'] >= SHORT * top[kind(solo['stat'], solo['pct'])] * 2: both = out_strict['v'] == 'roll'      # Hard chases one stat too
        out = {'keep': pk, 'fast': ps, 'quad': pq, 'rolls': rolls, 'heroes': fans, 'then': [], 'need': GO_FIT.get(stage), 'glory': shine}
        if not left:
            yes = bool(keep[0]); out |= {'v': 'keep' if yes else 'stop', 'word': 'Keep' if yes else 'Delete', 'next': None}
        else:
            plain = pure if short else go(stage, pk, ps, pq) or chase or early or both; shining = glory(stage, anyway.mean(), g2.mean()); yes = plain or shining; out |= {'v': 'roll' if yes else 'stop', 'word': f'Roll to +{left[0]}' if yes else 'Stop', 'next': left[0]}
            if (first >= 0).any():
                fly = hitting(left[0], after[0][:, sj], after[1][:, sj]) if sj is not None else np.zeros(sims, bool)
                if left[0] == 3 and not hard and ok.any(): fly = fly | (first >= 0 if not polar else np.any([(first == j) & ~waste(s, pct, after[0][:, j] - subs[j]['value']) for j, (s, pct) in enumerate(st)], 0))
                if extra and left[0] < 15: fly = np.any([(first == j) & (used == subs[j]['rolls']) & alone(left[0], j, after[0][:, j], after[0][:, j] - subs[j]['value'] + subs[j]['added'], after[1][:, j], hard) for j in range(n)], 0)
                for j, (s, pct) in enumerate(st):
                    m = first == j; h = m & strong; on = lambda w, need=.75: bool(w.any()) and (bool((keep | (anyway & other))[w].mean() >= need) if left[0] == 15 else (not extra and go(left[0], *(float(x[w].mean()) for x in (keep, fast, quad)))) or bool(fly[w].mean() >= .5) or glory(left[0], anyway[w].mean(), g2[w].mean()))
                    out['then'].append({'stat': s, 'pct': pct, 'keep': float(keep[m].mean()) if m.any() else 0., 'go': on(m), 'high': on(h, .5) or (left[0] in (6, 9) and not hard and not extra and twin(j))})
                if yes and not chase and not early and left[0] < 15 and not any(x['go'] or x['high'] for x in out['then']): out |= {'v': 'stop', 'word': 'Stop', 'pointless': True}
        # at +0 with stats that work together, +3 can never be a stop, so save a trip
        step = left[0] if left else None
        if step == 3 and out['v'] == 'roll' and not hard and ok.any() and not polar and not extra: step = 6; out |= {'word': 'Roll to +6', 'next': 6, 'then': []}
        if pure and len(left) > 1 and left[0] in unlock: step = next(k for k in left if k not in unlock); out |= {'word': f'Roll to +{step}', 'next': step}      # +12 only adds the new stat, so it can never be a stop
        # why, in plain words
        dead = [say(s['stat'], s['pct']) for s in subs if (s['stat'] in FLAT and not s['pct']) or (len(who) and not WANT[who[0], ALL.index(s['stat'])])]; why = []
        sure = lambda x: 'under 1%' if x < .01 else f'{x:.0%}'
        if other and not left:
            end = f"Reforging takes it from {shine['now']} to {shine['mid']}" if lv == 85 else f"It ends at a score of {shine['mid']}"; won = ([f"a {max(g for g in (103, 105, 107, 110) if g <= shine['mid'])}+ score"] if top3[0] else ['a 102 with stats a hero can use'] if use[0] else []) + [f"{x['best']}{'' if x['stat'] == 'speed' else '%'} {NAME[x['stat']]}" for x in lines if x['p'] >= .5]
            why.append(f"{end}. It counts for glory: {join(won)}." if won else f"{end}. " + ('A 102 only counts when a hero can use its stats, and these fit nobody well.' if shine['mid'] == USABLE[0] else 'That reaches no glory line.'))
        elif other:
            aims = sorted([(float(g1.mean()), f"a score of {GLORY[0]}+{', or a 102 a hero can use' if shine['usable'] >= .05 else ''}")] + [(x['p'], f"{x['from']}{'+' if x['stat'] == 'speed' else '%+'} {NAME[x['stat']]}") for x in lines], reverse=True); aim = aims[0][1]; to = f"the roll to +{step}"
            if hard: why.append(f"Otherworldly, on Hard: {sure(shine['p105'])} chance of a 105+ score" + (f", {sure(pq)} of a stat with 4 or more rolls" if pq >= .01 else '') + (f". That earns {to}." if shining else f". Too low for glory, but {to} is worth it for a hero." if yes else f". Too low, so stop."))
            elif not anyway.any(): why.append('Otherworldly, but it can no longer reach any glory line' + (', so this is only for a hero.' if yes else ', so it is over.'))
            else: why.append(f"Otherworldly: {sure(shine['any'])} chance to reach a glory line, most likely {aim}." + (f" That earns {to}." if shining else f" Too low for glory, but {to} is worth it for a hero." if yes else f" It needs {GO_LINE:.0%}, so stop."))
        if flat: why.append(f"Flat {NAME[main['stat']]} is a dead main stat on {'boots' if p['slot'] == 'boots' else 'a ring, necklace or boots' if p['slot'] == 'accessory' else 'a ' + p['slot']}" + (', so only speed could save it' + (f", and speed is at {speed['value']}." if speed else ', and it has none.')))
        elif not fixed and not ok.any(): why.append(f"No hero in the data builds {say(main['stat'])} here.")
        if short and left:
            names = [say(s['stat'], s['pct']) for s in subs if s['rolls']]; tail = f"{'+12 adds' if extra == 1 else 'Later levels add'} a random stat instead of a roll, so every roll has to hit one good stat"
            what = f'{4 - extra}-stat piece'
            if pure and not out.get('pointless'): why.append(f"{'The first roll' if used == 1 else 'Both rolls' if used == 2 else 'Every roll'} hit {names[0]}, {solo['added']} of {top[kind(solo['stat'], solo['pct'])] * used}. A {what} goes on only while every roll hits the same stat.")
            elif len(names) > 1: why.append(f"A {what}: {tail}. These split over {join(names)}.")
            elif solo['stat'] in FLAT and not solo['pct']: why.append(f"A {what}: {tail}. This one hit {names[0]}.")
            else: why.append(f"A {what}: {tail}. {names[0][0].upper() + names[0][1:]} only got {solo['added']} of {top[kind(solo['stat'], solo['pct'])] * used}, too low to go on.")
        elif chase and left: why.append(f"Speed already took a roll, +{speed['added']}. That always earns the roll to +{left[0]}." if stage <= 6 else f"Speed took {speed['rolls']} rolls and can still reach {SPEED_GOAL}{' after reforging' if lv == 85 else ''}. That earns the roll to +{left[0]}.")
        elif early: x = f"{'flat ' if hit3['stat'] in FLAT and not hit3['pct'] else ''}{NAME[hit3['stat']]}"; why.append(f"The first roll was wasted on {x}, but {team} of its subs work together, so it gets another." if wasted else f"{x[0].upper() + x[1:]} rolled {hit3['added']} of {top[kind(hit3['stat'], hit3['pct'])]}. That always earns the roll to +6.")
        elif hit3 is not None and not hard and not extra and ok.any() and out['v'] == 'stop': why.append(f"The first roll was wasted on {'flat ' if hit3['stat'] in FLAT and not hit3['pct'] else 'the lowest '}{NAME[hit3['stat']]}, and no hero wants more than {team} of its subs.")
        if both and hard and out['v'] == 'roll': why.append(f"Both rolls hit {say(solo['stat'], solo['pct'])}, {solo['added']} of {top[kind(solo['stat'], solo['pct'])] * 2}. That earns the roll to +{left[0]}.")
        elif both and not chase and out['v'] == 'roll': why.append(f"{'Both' if stage == 6 else 'All three'} rolls were high, on stats the same hero wants. That earns the roll to +{left[0]}.")
        if step == 6 and left[0] == 3: why.append(f"{team if team < n else 'All ' + str(n)} of its subs work together, so +3 would never stop it. Go straight to +6.")
        if (chase or early) and out['then'] and left[0] < 15 and not any(x['go'] or x['high'] for x in out['then']): why.append(f"The odds are low, so expect to stop at +{left[0]}.")
        odds = 'Under 1%' if pk < .01 else f'About {pk:.0%}'
        if left and not flat and not short:
            if out.get('pointless'): why.append(f"Wherever the roll to +{left[0]} lands, even a high one, the next step would be to stop. So save the roll.")
            elif out['v'] == 'stop': why.append(f"{odds} chance of ending as a {'piece a hero wants' if other else 'good piece'}. The roll to +{left[0]} needs {GO_FIT[stage]:.0%}.")
            elif pk >= GO_FIT[stage]: why.append(f"{odds} chance of ending as a good piece. That is enough for the roll to +{step}, which needs {GO_FIT[stage]:.0%}.")
        if speed and (ps >= .005 or not left and spd[0] >= 15): why.append((f"Speed ends at {int(spd[0])}{' after reforging' if lv == 85 else ''}.") if not left else f"Speed is at {speed['value']}. Chance of {SPEED_GOAL} or more{' after reforging' if lv == 85 else ''}: {'under 1%' if ps < .01 else f'{ps:.0%}'}.")
        big = max((s for s in subs if s['rolls'] >= 1 and (s['pct'] or s['stat'] not in FLAT) and s['stat'] != 'speed'), key=lambda s: s['rolls'], default=None)
        if big and left and (pq >= .08 or (stage == 3 and pq >= GO_QUAD[3])): why.append(f"{NAME[big['stat']][0].upper() + NAME[big['stat']][1:]} already took {big['rolls']} roll{'s' if big['rolls'] > 1 else ''}, {big['added']} of {top[kind(big['stat'], big['pct'])] * big['rolls']}. It could keep hitting: {pq:.0%} chance of 4 or more.")
        if not flat and dead: why.append(f"{join(dead)[0].upper() + join(dead)[1:]} {'is' if len(dead) == 1 else 'are'} wasted on its best hero.")
        if not flat and not dead and n == 4: why.append('All four subs are useful on the same hero.')
        if not flat and out['v'] == 'stop' and not dead: why.append(f"Rolls so far average {np.mean([r['q'] for r in rolls]):.0%} of max, which is low." if left else f"But the rolls average only {np.mean([r['q'] for r in rolls]):.0%} of max, too low to keep.")
        low = [r for r in rolls if r['q'] < .7 and (r['pct'] or r['stat'] not in FLAT)]
        if low and not flat: why.append(f"Low rolls on {join([NAME[r['stat']] for r in low])}.")
        # one gem swap that would make every sub useful: only worth naming when a single light sub is in the way
        out['role'] = role(main, subs, top, p['slot']); out['swap'] = None
        if who and n == 4 and out['v'] != 'stop':
            h = HEROES[who[0]]; off = [s for s in subs if (s['stat'] in FLAT and not s['pct']) or s['stat'] not in h['p'] + [h['x']]]; taken = {s['stat'] for s in subs if s not in off} | ({main['stat']} if main['pct'] else set())
            to = [s for s in h['p'] if s not in taken and (p['slot'], s) not in (('weapon', 'defense'), ('armor', 'attack'))]
            if len(off) == 1 and off[0]['rolls'] <= 1 and to: out['swap'] = {'from': off[0]['stat'], 'pct': off[0]['pct'], 'to': to[:2]}
        out['why'] = why[:4] or ['The stats are good, but the odds of a strict keeper decide it.']; return out
    out_strict = None; out_strict = call(False); hard = call(True); out_strict['hard'] = hard; return out_strict
