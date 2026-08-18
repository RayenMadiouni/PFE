"""
Remplace l'image de CHAQUE produit MongoDB par une photo produit
professionnelle et vérifiée :

  1. recherche d'images DDGS (grand format) avec des requêtes "packshot"
  2. téléchargement réel de chaque candidat et validation :
       - format JPEG/PNG/WEBP, dimensions >= 450 px, ratio raisonnable
       - le nom du produit doit apparaître dans l'URL ou le titre
       - bonus si fond blanc/clair (luminance des bords) et domaine fiable
  3. PUT /api/products/{id} avec la meilleure image trouvée

Le produit garde son image actuelle si aucun candidat validé n'est meilleur.

Usage :  python improve_product_images.py
"""

import io
import json
import re
import time
import unicodedata
from urllib.parse import urlparse

import requests
from ddgs import DDGS
from PIL import Image

API_URL = "http://localhost:8089/api/products"
PAUSE_S = 4          # entre deux produits (anti rate-limit DDGS)
MAX_DOWNLOADS = 8    # candidats téléchargés max par produit
MIN_SIDE = 450       # dimension minimale acceptée
REPORT_PATH = "image_update_report.json"

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/126.0 Safari/537.36"),
    "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*;q=0.8",
}

# CDN / sites marchands sérieux → photos packshot propres
TRUSTED = (
    "media-amazon.com", "media.ldlc.com", "apple.com", "samsung.com",
    "sony.", "jbl.com", "bose.", "canon.", "dell.com", "hp.com",
    "lenovo.com", "asus.com", "mi.com", "oppo.com", "nintendo.",
    "playstation.com", "xbox.com", "bhphotovideo.com", "adis.ws",
    "fnac-static.com", "boulanger.com", "darty.com", "nespresso.com",
    "static01.galaxus.com", "cdn.shopify.com", "panasonic.",
)
# Sources à éviter : presse, réseaux sociaux, miniatures, montages
BLACKLIST = (
    "facebook", "fbcdn", "instagram", "pinterest", "pinimg", "twitter",
    "twimg", "youtube", "ytimg", "wikipedia", "wikimedia", "blogspot",
    "wordpress.com/", "techcrunch", "financialexpress", "kapitalis",
    "susercontent.com", "aliexpress", "alicdn", "ebayimg",
    "lookaside", "encrypted-tbn",
)

STOPWORDS = {"de", "la", "le", "les", "du", "des", "et", "a", "au", "aux",
             "d", "l", "the", "of", "with", "plus", "pro", "series",
             "5g", "4g", "unlocked", "smartphone", "smart"}


def fix_mojibake(s: str) -> str:
    # Certains noms sont stockés en UTF-8 lu comme latin-1 ("tissÃ©e")
    try:
        repaired = s.encode("latin-1").decode("utf-8")
        if repaired.count("�") == 0 and len(repaired) < len(s):
            return repaired
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return s


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def name_tokens(name: str) -> list[str]:
    txt = strip_accents(fix_mojibake(name)).lower()
    toks = re.findall(r"[a-z0-9]{2,}", txt)
    return [t for t in toks if t not in STOPWORDS][:6]


def domain_score(url: str) -> int:
    host = urlparse(url).netloc.lower()
    full = url.lower()
    if any(b in full for b in BLACKLIST):
        return -100
    if any(t in host for t in TRUSTED):
        return 40
    return 0


def pre_score(cand: dict, tokens: list[str]) -> int:
    """Score avant téléchargement : domaine, pertinence, format annoncé."""
    url = cand["url"]
    ds = domain_score(url)
    if ds <= -100:
        return -1000
    hay = strip_accents((url + " " + cand.get("title", "")).lower())
    matched = sum(1 for t in tokens if t in hay)
    if matched == 0:            # image sans rapport avec le produit
        return -1000
    score = ds + 8 * matched
    if url.lower().endswith(".png"):
        score += 8
    if ".gif" in url.lower():
        score -= 100
    try:
        w, h = int(cand.get("width") or 0), int(cand.get("height") or 0)
    except (TypeError, ValueError):
        w = h = 0
    if min(w, h) >= 800:
        score += 8
    return score


def edge_luminance(img: Image.Image) -> float:
    """Luminance moyenne des bords — un packshot pro a un fond clair uni."""
    g = img.convert("L")
    g.thumbnail((120, 120))
    px = g.load()
    w, h = g.size
    vals = [px[x, y] for x in range(w) for y in (0, h - 1)]
    vals += [px[x, y] for y in range(h) for x in (0, w - 1)]
    return sum(vals) / len(vals)


def validate(url: str) -> tuple[int, str] | None:
    """Télécharge l'image ; renvoie (bonus_qualité, url) ou None si rejetée."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=12, stream=True)
        resp.raise_for_status()
        data = resp.raw.read(6_000_000, decode_content=True)
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        return None
    if img.format not in ("JPEG", "PNG", "WEBP"):
        return None
    w, h = img.size
    if min(w, h) < MIN_SIDE:
        return None
    ratio = w / h
    if not 0.55 <= ratio <= 1.9:
        return None
    bonus = 0
    if min(w, h) >= 800:
        bonus += 10
    lum = edge_luminance(img)
    if lum >= 235:
        bonus += 25          # fond blanc franc = packshot studio
    elif lum >= 215:
        bonus += 12
    return bonus, url


def search_candidates(name: str) -> list[dict]:
    clean = fix_mojibake(name)
    short = " ".join(clean.split()[:5])
    queries = [
        f"{short} packshot fond blanc",
        f"{short} product photo white background",
    ]
    seen, out = set(), []
    for q in queries:
        try:
            with DDGS() as ddgs:
                results = list(ddgs.images(q, max_results=20, size="Large"))
        except Exception as e:
            print(f"    ⚠️  DDGS : {e}")
            time.sleep(6)
            continue
        for r in results:
            url = r.get("image")
            if isinstance(url, str) and url.startswith("http") and url not in seen:
                seen.add(url)
                out.append({"url": url, "title": r.get("title", ""),
                            "width": r.get("width"), "height": r.get("height")})
        time.sleep(2)
    return out


def best_image(name: str) -> str | None:
    tokens = name_tokens(name)
    cands = search_candidates(name)
    ranked = sorted(
        ((pre_score(c, tokens), c) for c in cands), key=lambda x: -x[0])
    ranked = [(s, c) for s, c in ranked if s > -1000]

    best: tuple[int, str] | None = None
    for i, (s, c) in enumerate(ranked[:MAX_DOWNLOADS]):
        res = validate(c["url"])
        if res is None:
            continue
        total = s + res[0]
        if best is None or total > best[0]:
            best = (total, res[1])
        # premier candidat fiable avec bon score : inutile d'aller plus loin
        if total >= 60:
            break
    return best[1] if best else None


def main():
    try:
        products = requests.get(API_URL, timeout=8).json()
    except requests.exceptions.RequestException as e:
        print(f"❌ Spring Boot injoignable : {e}")
        return

    print(f"{len(products)} produits — remplacement des images.\n")
    report, updated, kept, failed = [], 0, 0, 0

    for i, p in enumerate(products):
        name = fix_mojibake(p.get("name") or "")
        print(f"  🔍 [{i + 1}/{len(products)}] {name[:55]}")
        image = best_image(name)

        if not image:
            print("    ⚠️  aucun candidat validé — image actuelle conservée")
            kept += 1
            report.append({"name": name, "status": "kept",
                           "imageUrl": p.get("imageUrl")})
            time.sleep(PAUSE_S)
            continue

        if image == p.get("imageUrl"):
            print("    ✅ image actuelle déjà optimale")
            kept += 1
            report.append({"name": name, "status": "kept", "imageUrl": image})
            time.sleep(PAUSE_S)
            continue

        payload = {**p, "imageUrl": image}
        try:
            resp = requests.put(f"{API_URL}/{p['id']}", json=payload, timeout=8)
            resp.raise_for_status()
            saved = resp.json()
            assert saved.get("imageUrl") == image
        except Exception as e:
            print(f"    ❌ PUT échoué : {e}")
            failed += 1
            report.append({"name": name, "status": "put_failed",
                           "imageUrl": p.get("imageUrl")})
            time.sleep(PAUSE_S)
            continue

        print(f"    ✅ {image[:75]}")
        updated += 1
        report.append({"name": name, "status": "updated", "imageUrl": image,
                       "old": p.get("imageUrl")})
        time.sleep(PAUSE_S)

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Terminé : {updated} remplacées, {kept} conservées, "
          f"{failed} échecs — rapport : {REPORT_PATH}")


if __name__ == "__main__":
    main()
