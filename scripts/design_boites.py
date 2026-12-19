"""Recherche / vérification de l'énigme des 5 boîtes.

Règles du jeu (affichées sur la page) :
- Chaque boîte porte une affirmation. Une boîte « honnête » dit vrai, une boîte « menteuse » dit faux.
- Au moins une boîte est honnête et au moins une est menteuse.
- Un seul cadeau, dans une seule boîte.

Solution = (boîte du cadeau, camp de chaque boîte). Ce script énumère les
5 × 2^5 = 160 états et vérifie qu'un seul est cohérent.

Usage : python scripts/design_boites.py            -> vérifie l'énigme retenue
        python scripts/design_boites.py --search   -> cherche des candidates
"""
import itertools
import random
import sys

NOMS = ["laiton", "ebene", "verre", "cuivre", "ivoire"]
AFF = ["Laiton", "Ébène", "Verre", "Cuivre", "Ivoire"]
N = 5


def states():
    for g in range(N):
        for t in itertools.product([True, False], repeat=N):
            if any(t) and not all(t):
                yield g, t


# --- Bibliothèque d'affirmations : (texte, fonction(i, g, t)) -------------------
def lib():
    S = []
    for j in range(N):
        S.append((f"Le cadeau est dans la boîte {AFF[j]}.", lambda i, g, t, j=j: g == j))
        S.append((f"Le cadeau n'est pas dans la boîte {AFF[j]}.", lambda i, g, t, j=j: g != j))
        S.append((f"La boîte {AFF[j]} dit la vérité.", lambda i, g, t, j=j: t[j]))
        S.append((f"La boîte {AFF[j]} ment.", lambda i, g, t, j=j: not t[j]))
    for k in range(1, N):
        S.append((f"Exactement {k} boîtes disent la vérité.", lambda i, g, t, k=k: sum(t) == k))
    S.append(("Un nombre pair de boîtes ment.", lambda i, g, t: (N - sum(t)) % 2 == 0))
    S.append(("Le cadeau est dans une boîte qui ment.", lambda i, g, t: not t[g]))
    S.append(("Le cadeau est dans une boîte qui dit la vérité.", lambda i, g, t: t[g]))
    S.append(("Le cadeau est dans une boîte voisine de la mienne.", lambda i, g, t: abs(g - i) == 1))
    S.append(("Le cadeau est à ma gauche.", lambda i, g, t: g < i))
    S.append(("Le cadeau est à ma droite.", lambda i, g, t: g > i))
    S.append(("Mes deux voisines sont du même camp.",
              lambda i, g, t: 0 < i < N - 1 and t[i - 1] == t[i + 1]))
    S.append(("Exactement une de mes voisines dit la vérité.",
              lambda i, g, t: sum(t[x] for x in (i - 1, i + 1) if 0 <= x < N) == 1))
    for a, b in itertools.combinations(range(N), 2):
        S.append((f"Les boîtes {AFF[a]} et {AFF[b]} sont du même camp.",
                  lambda i, g, t, a=a, b=b: t[a] == t[b]))
        S.append((f"Les boîtes {AFF[a]} et {AFF[b]} ne sont pas du même camp.",
                  lambda i, g, t, a=a, b=b: t[a] != t[b]))
    for j in range(N):
        for k in range(N):
            if j != k:
                S.append((f"Si la boîte {AFF[j]} dit la vérité, le cadeau est dans la boîte {AFF[k]}.",
                          lambda i, g, t, j=j, k=k: (not t[j]) or g == k))
    S.append(("Plus de boîtes mentent que ne disent la vérité.", lambda i, g, t: sum(t) < N - sum(t)))
    S.append(("Le cadeau n'est ni dans la première ni dans la dernière boîte.",
              lambda i, g, t: 0 < g < N - 1))
    return S


def solutions(stmts, skip=None):
    sols = []
    for g, t in states():
        ok = True
        for i, (_, f) in enumerate(stmts):
            if i == skip:
                continue
            if f(i, g, t) != t[i]:
                ok = False
                break
        if ok:
            sols.append((g, t))
    return sols


def good(stmts):
    sols = solutions(stmts)
    if len(sols) != 1:
        return False
    # Chaque affirmation doit être nécessaire.
    for i in range(N):
        if len(solutions(stmts, skip=i)) < 2:
            return False
    # Éviter les affirmations « Le cadeau est dans X » d'une boîte honnête (trop direct).
    g, t = sols[0]
    for i, (txt, _) in enumerate(stmts):
        if t[i] and txt.startswith("Le cadeau est dans la boîte"):
            return False
    return True


def show(stmts):
    for i, (txt, _) in enumerate(stmts):
        print(f"  {AFF[i]:7s} : {txt}")
    g, t = solutions(stmts)[0]
    print("  -> cadeau :", AFF[g], "| camps :", "".join("V" if x else "F" for x in t))


# --- Énigme retenue (indices dans la bibliothèque, figés après recherche) -------
CHOIX = [47, 72, 27, 25, 10]  # retenu après --search 13 (sans désignation directe du cadeau)


def answer_key(g, t):
    return NOMS[g] + "".join("v" if x else "f" for x in t)


if __name__ == "__main__":
    L = lib()
    if "--search" in sys.argv:
        rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
        found = 0
        for _ in range(3000000):
            idx = [rnd.randrange(len(L)) for _ in range(N)]
            stmts = [L[x] for x in idx]
            # une affirmation ne parle pas d'elle-même de façon triviale
            if any(AFF[i] in stmts[i][0] for i in range(N)):
                continue
            # Aucune affirmation ne désigne nommément la boîte du cadeau (trop direct).
            if any("cadeau est dans la boîte" in t or "pas dans la boîte" in t for t, _ in stmts):
                continue
            # Diversité : au moins deux affirmations sur l'emplacement, au plus une de comptage.
            if sum("cadeau" in t for t, _ in stmts) < 2 or sum("boîtes" in t and ("Exactement" in t or "nombre" in t or "Plus de" in t) for t, _ in stmts) > 1:
                continue
            if len(set(idx)) < N:
                continue
            if good(stmts):
                print(idx)
                show(stmts)
                found += 1
                if found >= 8:
                    break
    else:
        stmts = [L[x] for x in CHOIX]
        assert good(stmts), "l'énigme retenue n'a plus une solution unique"
        show(stmts)
        g, t = solutions(stmts)[0]
        print("  clé de réponse :", answer_key(g, t))
