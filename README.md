# Le Cadeau

Mini-site d'énigmes (GitHub Pages, sans serveur) qui révèle 2 codes Nintendo eShop, et sa feuille A4 à glisser dans l'enveloppe.

- `docs/` : le site publié (HTML/CSS/JS, `payloads.json` chiffré, `robots.txt`)
- `scripts/kit.py` : chiffrement des codes + génération de la feuille PDF
- `scripts/design_boites.py`, `scripts/design_picross.py` : vérifient que chaque énigme a une solution unique
- `feuille/feuille.html` : gabarit de la feuille
- **Jamais commités** (`.gitignore`) : `config.local.json` (code d'accès, réponses, URL), `out/` (PDF + QR), `.venv/`

## 0. Installation (une fois)

```bash
python3 -m venv .venv && .venv/bin/pip install cryptography qrcode
.venv/bin/python scripts/kit.py init   # crée config.local.json avec un code d'accès aléatoire
```

Renseigne `url_site` dans `config.local.json` (ex. `https://hihi-daruma.github.io/dossier-vapeur-xxxx/`).

## 1. Chiffrer les 2 codes eShop (en local)

```bash
.venv/bin/python scripts/kit.py encrypt
```

Les codes sont tapés **à la main, en saisie invisible**, deux fois chacun. Ils ne sont écrits nulle part en clair : seul `docs/payloads.json` (chiffré) est produit. Ne les colle ni dans un chat/prompt ni dans un fichier.

Chaque code est chiffré en AES-GCM avec une clé PBKDF2-SHA256 (600 000 itérations, sel aléatoire) dérivée de `code d'accès | réponse de l'énigme`.

Pour tester sans les vrais codes : `.venv/bin/python scripts/kit.py demo`.

## 2. Générer la feuille PDF

```bash
.venv/bin/python scripts/kit.py sheet   # -> out/feuille_enveloppe_layton.pdf
```

Nécessite Google Chrome (conversion HTML → PDF). Imprimer en A4, échelle 100 %. **Scanner le QR avec un téléphone avant de l'emballer.**

## 3. Déployer sur GitHub Pages

```bash
git add -A && git status        # vérifier : ni config.local.json, ni out/, ni PDF
git commit -m "Le Cadeau"
gh repo create dossier-vapeur-xxxx --public --source=. --push
gh api -X POST repos/:owner/dossier-vapeur-xxxx/pages -f "source[branch]=main" -f "source[path]=/docs"
```

Le site est en ligne après une minute environ. Tester l'URL sur un téléphone en 4G (pas seulement en Wi-Fi).

Tester en local : `python3 -m http.server 8765 --directory docs` puis http://127.0.0.1:8765 (Web Crypto exige https ou localhost).

## 4. Limites de sécurité

- **Ce n'est pas une authentification.** Le site est statique et public : tout le monde peut télécharger `payloads.json`. Le « code d'accès » n'est pas vérifié par un serveur ; il fait partie de la clé de déchiffrement.
- La robustesse repose sur le **code d'accès** (8 caractères aléatoires, ~40 bits) : les réponses des énigmes, elles, sont faciles à deviner. Sans la feuille, une attaque hors ligne coûterait des années de calcul ; avec la feuille, il suffit de résoudre les énigmes. Garde la feuille hors de vue.
- `noindex` + `robots.txt` limitent l'indexation, mais l'URL reste visible dans la liste de tes dépôts publics. Sur un site de projet GitHub Pages, `robots.txt` n'est pas à la racine du domaine : seule la balise `noindex` compte vraiment.
- Les codes révélés sont gardés dans le `localStorage` du téléphone (bouton « Réinitialiser » pour les effacer).
- **Garde une copie hors ligne des 2 codes** (les cartes / e-mails d'origine) en cas de souci réseau le jour J.
- Après Noël, une fois les codes utilisés : `gh repo delete dossier-vapeur-xxxx`.
