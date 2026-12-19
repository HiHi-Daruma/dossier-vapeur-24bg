"""Vérifie que le picross est résoluble par logique pure (ligne par ligne)
et a une solution unique. Affiche les indices à copier dans le site.

Usage : python scripts/design_picross.py
"""
import itertools
import json

# '#' = case noire. 15×15 (relevé sur l'image de référence fournie).
GRILLE = """
.....#####.....
....#######....
...#########...
..#...###...#..
.#####.#.#####.
.###.##.##.###.
####.#.#.#.####
####.#.#.#.####
####...#...####
.#############.
....#######....
...#.......#...
..###.....###..
.#####...#####.
..###.###.###..
""".strip().splitlines()


def clues(line):
    out, n = [], 0
    for c in line:
        if c:
            n += 1
        elif n:
            out.append(n)
            n = 0
    if n:
        out.append(n)
    return out or [0]


def placements(clue, size):
    if clue == [0]:
        yield [0] * size
        return
    def rec(i, pos, acc):
        if i == len(clue):
            yield acc + [0] * (size - len(acc))
            return
        rest = sum(clue[i + 1:]) + len(clue) - i - 1
        for start in range(pos, size - rest - clue[i] + 1):
            line = acc + [0] * (start - len(acc)) + [1] * clue[i]
            if i < len(clue) - 1:
                line = line + [0]
            yield from rec(i + 1, len(line), line)
    for p in rec(0, 0, []):
        yield p[:size]


def line_solve(clue, cells):
    cands = [p for p in placements(clue, len(cells))
             if all(c is None or c == v for c, v in zip(cells, p))]
    if not cands:
        raise ValueError("contradiction")
    return [cands[0][k] if all(p[k] == cands[0][k] for p in cands) else None
            for k in range(len(cells))]


def solve(rows, cols):
    H, W = len(rows), len(cols)
    g = [[None] * W for _ in range(H)]
    changed, passes = True, 0
    while changed:
        changed = False
        passes += 1
        for r in range(H):
            new = line_solve(rows[r], g[r])
            if new != g[r]:
                g[r], changed = new, True
        for c in range(W):
            col = [g[r][c] for r in range(H)]
            new = line_solve(cols[c], col)
            if new != col:
                for r in range(H):
                    g[r][c] = new[r]
                changed = True
    return g, passes


if __name__ == "__main__":
    sol = [[1 if ch == "#" else 0 for ch in row] for row in GRILLE]
    N = len(sol)
    assert all(len(r) == N for r in sol)
    rows = [clues(r) for r in sol]
    cols = [clues([sol[r][c] for r in range(N)]) for c in range(N)]
    g, passes = solve(rows, cols)
    unknown = sum(v is None for row in g for v in row)
    for row in g:
        print("".join("█" if v == 1 else ("·" if v == 0 else "?") for v in row))
    print("passes:", passes, "| cases indéterminées:", unknown)
    if unknown == 0:
        assert g == sol
        print("OK : solution unique, résoluble par logique pure.")
    print(json.dumps({"rows": rows, "cols": cols}))
