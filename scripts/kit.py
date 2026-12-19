#!/usr/bin/env python3
"""Kit « Le Cadeau » — outil local.

Commandes :
  init      crée config.local.json (code d'accès aléatoire, URL, réponses)
  encrypt   demande les 2 codes eShop (saisie masquée) et écrit docs/payloads.json
  demo      comme encrypt mais avec de faux codes, pour tester
  sheet     génère out/feuille_enveloppe_layton.pdf (QR + code d'accès)

Les codes eShop ne sont JAMAIS écrits sur le disque en clair ni passés en argument.
config.local.json et out/ sont dans .gitignore : ils contiennent le code d'accès.
"""
import base64
import getpass
import html
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.local.json"
PAYLOADS = ROOT / "docs" / "payloads.json"
OUT = ROOT / "out"

ITERATIONS = 600_000
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans 0/O ni 1/I
VERIFIER_PLAINTEXT = "DOSSIER-OUVERT"

# Réponses canoniques. Doivent rester identiques à la logique de docs/app.js.
DEFAULT_ANSWERS = {
    "boites": "ebeneffvvv",  # cadeau + camp de chaque boîte (voir design_boites.py)
    "picross": "goomba",
}


# --- Normalisation (identique à normalize() dans docs/app.js) -----------------
def normalize(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())


def password(access: str, answer: str) -> bytes:
    return (normalize(access) + "|" + normalize(answer)).encode("utf-8")


# --- Chiffrement --------------------------------------------------------------
def b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def seal(pw: bytes, plaintext: str) -> dict:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    salt = secrets.token_bytes(16)
    iv = secrets.token_bytes(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=ITERATIONS).derive(pw)
    ct = AESGCM(key).encrypt(iv, plaintext.encode("utf-8"), None)
    return {"salt": b64(salt), "iv": b64(iv), "ciphertext": b64(ct)}


def unseal(pw: bytes, p: dict) -> str:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32,
                     salt=base64.b64decode(p["salt"]), iterations=ITERATIONS).derive(pw)
    return AESGCM(key).decrypt(base64.b64decode(p["iv"]),
                               base64.b64decode(p["ciphertext"]), None).decode()


# --- Config ------------------------------------------------------------------
def load_config() -> dict:
    if not CONFIG.exists():
        sys.exit("config.local.json absent : lance d'abord  python scripts/kit.py init")
    return json.loads(CONFIG.read_text())


def cmd_init():
    if CONFIG.exists():
        sys.exit("config.local.json existe déjà (supprime-le pour régénérer un code d'accès).")
    code = "".join(secrets.choice(ALPHABET) for _ in range(8))
    cfg = {
        "code_acces": f"{code[:4]}-{code[4:]}",
        "url_site": "https://hihi-daruma.github.io/NOM-DU-DEPOT/",
        "prenom": "Moumoure",
        "reponses": DEFAULT_ANSWERS,
    }
    CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    print(f"Créé {CONFIG.name} — code d'accès : {cfg['code_acces']}")
    print("Pense à renseigner url_site avant de générer la feuille.")


def clean_eshop(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def ask_code(label: str) -> str:
    while True:
        a = clean_eshop(getpass.getpass(f"{label} (saisie invisible) : "))
        if len(a) != 16:
            print(f"  -> {len(a)} caractères lus, un code eShop en compte 16. Recommence.")
            continue
        b = clean_eshop(getpass.getpass(f"{label}, une deuxième fois pour vérifier : "))
        if a != b:
            print("  -> Les deux saisies diffèrent. Recommence.")
            continue
        print(f"  -> OK, se termine par …{a[-4:]}")
        return "-".join(a[i:i + 4] for i in range(0, 16, 4))


def write_payloads(cfg: dict, code1: str, code2: str):
    access = cfg["code_acces"]
    rep = cfg["reponses"]
    print(f"Chiffrement ({ITERATIONS} itérations PBKDF2, quelques secondes)…")
    data = {
        "version": 1,
        "kdf": {"name": "PBKDF2", "hash": "SHA-256", "iterations": ITERATIONS},
        "acces": seal(normalize(access).encode() + b"|dossier", VERIFIER_PLAINTEXT),
        "enigmes": {
            "boites": seal(password(access, rep["boites"]), code1),
            "picross": seal(password(access, rep["picross"]), code2),
        },
    }
    # Vérification aller-retour avant d'écrire.
    assert unseal(password(access, rep["boites"]), data["enigmes"]["boites"]) == code1
    assert unseal(password(access, rep["picross"]), data["enigmes"]["picross"]) == code2
    PAYLOADS.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Écrit {PAYLOADS.relative_to(ROOT)} (aucun code en clair dedans).")


def cmd_encrypt():
    cfg = load_config()
    print("Tape les codes tels qu'imprimés (tirets/espaces ignorés).")
    code1 = ask_code("Code eShop n°1 (énigme des boîtes)")
    code2 = ask_code("Code eShop n°2 (picross)")
    write_payloads(cfg, code1, code2)


def cmd_demo():
    cfg = load_config()
    write_payloads(cfg, "DEMO-AAAA-BBBB-1111", "DEMO-CCCC-DDDD-2222")
    print("ATTENTION : faux codes de démonstration. Relance `encrypt` avant de déployer.")


# --- Feuille PDF --------------------------------------------------------------
def find_chrome() -> str:
    for c in ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
              shutil.which("google-chrome") or "", shutil.which("chromium") or ""]:
        if c and os.path.exists(c):
            return c
    sys.exit("Chrome introuvable : il sert à convertir la feuille HTML en PDF.")


def qr_svg(url: str) -> str:
    import qrcode
    import qrcode.image.svg
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage,
                      error_correction=qrcode.constants.ERROR_CORRECT_M, border=0)
    svg = img.to_string(encoding="unicode")
    return re.sub(r"<\?xml[^>]*\?>", "", svg)


def cmd_sheet():
    cfg = load_config()
    url = cfg["url_site"]
    if "NOM-DU-DEPOT" in url:
        print("ATTENTION : url_site contient encore NOM-DU-DEPOT (QR de test).")
    OUT.mkdir(exist_ok=True)
    tpl = (ROOT / "feuille" / "feuille.html").read_text()
    page = (tpl.replace("{{QR_SVG}}", qr_svg(url))
               .replace("{{CODE_ACCES}}", html.escape(cfg["code_acces"]))
               .replace("{{PRENOM}}", html.escape(cfg.get("prenom", "")))
               .replace("{{URL}}", html.escape(url))
               .replace("{{ROOT}}", ROOT.as_uri()))
    src = OUT / "feuille.html"
    src.write_text(page)
    pdf = OUT / "feuille_enveloppe_layton.pdf"
    subprocess.run([find_chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--allow-file-access-from-files", f"--print-to-pdf={pdf}", src.as_uri()],
                   check=True, capture_output=True)
    print(f"Écrit {pdf.relative_to(ROOT)}")


if __name__ == "__main__":
    cmds = {"init": cmd_init, "encrypt": cmd_encrypt, "demo": cmd_demo, "sheet": cmd_sheet}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]]()
