"""Fit the game's display rules for charisma and defence from numbers read off the item panel.

Samples were read in game on 2026-12-05 (version 1.5.6): for each item the quality tier, condition,
dirt and blood shown in the panel, the like-new table value, and the panel's current/max numbers.
"""
import itertools
import math

# name, Q, health, dirt, blood, T_cha, cha_cur, cha_max, T_def, def_cur, def_max
ARMOR = [
    ("hood1", 2, .91, .73, .43, 6, 1, 3, (2, 3, 5), (1, 2, 4), (1, 2, 4)),
    ("coif", 2, .15, .24, .44, 5, 2, 3, (0, 0, 2), (0, 0, 1), (0, 0, 1)),
    ("felt cap", 3, .49, .73, .43, 7, 2, 5, (2, 2, 5), (2, 2, 4), (2, 2, 4)),
    ("round cap", 2, .63, .25, .44, 13, 6, 8, (2, 2, 5), (1, 1, 3), (1, 1, 4)),
    ("gambeson", 3, .32, .73, .43, 7, 2, 5, (13, 38, 36), (10, 29, 27), (11, 33, 31)),
    ("tunic", 2, .41, .22, .35, 14, 6, 8, (2, 2, 3), (1, 1, 2), (1, 1, 2)),
    ("gloves", 1, .20, .38, .43, 40, 12, 18, (6, 15, 16), (3, 8, 8), (4, 9, 9)),
    ("shoes", 2, .74, .18, .24, 14, 7, 8, (2, 3, 2), (1, 2, 1), (1, 2, 1)),
    ("hose", 2, .38, .32, .35, 15, 6, 9, (2, 2, 3), (1, 1, 2), (1, 1, 2)),
    ("hood2", 2, .17, .24, .44, 9, 3, 5, (2, 3, 5), (1, 2, 3), (1, 2, 4)),
    ("hat A", 2, .42, .18, .24, 9, 4, 5, (2, 2, 5), (1, 1, 3), (1, 1, 4)),
    ("hat B", 2, .20, .21, .35, 9, 4, 5, (2, 2, 5), (1, 1, 3), (1, 1, 4)),
    ("bascinet", 1, .21, 0, 0, 29, 12, 13, (115, 91, 34), (58, 46, 17), (68, 54, 20)),
    ("coat", 1, .68, .24, .44, 7, 2, 3, (2, 3, 5), (1, 2, 3), (1, 2, 3)),
    ("short tunic", 2, .62, .18, .24, 10, 5, 6, (2, 2, 3), (1, 1, 2), (1, 1, 2)),
]
# name, Q, health, T_dmg, cur, max
WEAPONS = [
    ("hunting sword", 3, .81, (56, 64, 24), (47, 54, 20), (48, 55, 21)),
    ("fokos", 1, .51, (0, 107, 54), (0, 58, 29), (0, 63, 32)),
]


def rnd(x):
    return math.floor(x + 0.5)


def frange(a, b, step):
    n = int(round((b - a) / step))
    return [round(a + i * step, 4) for i in range(n + 1)]


def fit_defence():
    best = None
    for q1, q2, q3, k, x0 in itertools.product(frange(.58, .60, .005), frange(.70, .75, .005),
                                               frange(.855, .87, .005), frange(.10, .30, .01),
                                               (.90, .95, 1.0)):
        q = {1: q1, 2: q2, 3: q3}
        miss = 0
        rows = [(s[1], s[2], s[8], s[9], s[10]) for s in ARMOR] + [(w[1], w[2], w[3], w[4], w[5]) for w in WEAPONS]
        for Q, h, T, cur, mx in rows:
            hf = 1 - k * max(0, x0 - h)
            for t, c, m in zip(T, cur, mx):
                miss += rnd(t * q[Q]) != m
                miss += rnd(t * q[Q] * hf) != c
        if best is None or miss < best[0]:
            best = (miss, q1, q2, q3, k, x0)
    return best


def fit_charisma():
    best = []
    for q1, q2, q3 in itertools.product(frange(.44, .465, .005), frange(.575, .585, .0025), frange(.65, .78, .01)):
        q = {1: q1, 2: q2, 3: q3}
        if any(rnd(s[5] * q[s[1]]) != s[7] for s in ARMOR):
            continue
        for a, b, k, x0 in itertools.product(frange(.5, 1.0, .05), frange(0, .4, .02), frange(0, .4, .02),
                                             (.90, .95, 1.0)):
            miss = []
            for s in ARMOR:
                name, Q, h, d, bl, T, cur = s[:7]
                v = T * q[Q] * max(0, 1 - a * d - b * bl) * (1 - k * max(0, x0 - h))
                if rnd(v) != cur:
                    miss.append(name)
            best.append((len(miss), q1, q2, q3, a, b, k, x0, miss))
    best.sort(key=lambda r: r[0])
    return best


if __name__ == "__main__":
    d = fit_defence()
    print("defence/damage best: misses=%d q1=%.3f q2=%.3f q3=%.3f k=%.2f x0=%.2f" % d)
    c = fit_charisma()
    print("charisma candidates:", len(c))
    for r in c[:8]:
        print("  misses=%d q1=%.3f q2=%.4f q3=%.2f dirt=%.2f blood=%.2f k=%.2f x0=%.2f %s" % r)
    zero = [r for r in c if r[0] == c[0][0]]
    print("candidates at the best score:", len(zero))
    for label, idx in (("dirt", 4), ("blood", 5), ("k", 6), ("x0", 7), ("q3", 3)):
        vals = sorted(set(r[idx] for r in zero))
        print(f"   {label}: {vals[0]} .. {vals[-1]}  ({len(vals)} values)")
