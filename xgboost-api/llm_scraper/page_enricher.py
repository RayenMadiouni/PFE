"""
Étape 2 bis : Enrichissement des pages produits (gratuit, sans API).

DDGS ne renvoie que des titres + extraits. Ce module télécharge chaque
page trouvée et en extrait les données structurées que les sites
e-commerce publient pour les moteurs de recherche :
  1. JSON-LD schema.org/Product   → nom exact, prix, devise, image
  2. JSON-LD schema.org/ItemList  → page de listing : on descend d'un
     niveau vers les fiches produit qu'elle référence
  3. Balises OpenGraph / itemprop en repli (og:image, product:price:amount…)

Résultat : les produits entrent dans le pipeline avec un vrai prix et
une vraie image au lieu de "N/A".
"""

import json
import re

import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept-Language": "fr,en;q=0.8",
}
FETCH_TIMEOUT = 6            # secondes par page
MAX_PAGES_PER_RUN = 16       # budget total de téléchargements par scraping
MAX_CHILDREN_PER_LISTING = 2  # fiches produit suivies depuis une page de listing
MAX_HTML_CHARS = 600_000     # on ne parse pas au-delà (pages énormes)

_LDJSON_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)


# ─── Helpers HTTP / extraction ────────────────────────────────────────────────

def _fetch_html(url: str) -> str | None:
    if not isinstance(url, str) or not url.startswith("http"):
        return None
    try:
        resp = requests.get(url, headers=HEADERS, timeout=FETCH_TIMEOUT, allow_redirects=True)
        if resp.status_code != 200 or "html" not in resp.headers.get("Content-Type", ""):
            return None
        return resp.text[:MAX_HTML_CHARS]
    except requests.exceptions.RequestException:
        return None


def _to_float(value) -> float:
    """
    Convertit un prix texte en nombre, tous formats courants :
    "2499.99", "$2,499.99", "1 399,000", "2.499,99", "599 EUR"
    """
    s = re.sub(r"\s", "", str(value or ""))
    if "," in s and "." in s:
        # Les deux presents -> le dernier separateur est la decimale
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    s = re.sub(r"[^\d.]", "", s)
    if s.count(".") > 1:  # "2.499.99" -> points de milliers residuels
        parts = s.split(".")
        s = "".join(parts[:-1]) + "." + parts[-1]
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def _meta_content(html: str, key: str) -> str | None:
    """Valeur d'une balise <meta property/name/itemprop=key content=...>."""
    k = re.escape(key)
    m = re.search(
        r'<meta[^>]+(?:property|name|itemprop)=["\']' + k + r'["\'][^>]+content=["\']([^"\']+)["\']',
        html, re.IGNORECASE,
    )
    if m:
        return m.group(1)
    m = re.search(
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name|itemprop)=["\']' + k + r'["\']',
        html, re.IGNORECASE,
    )
    return m.group(1) if m else None


def _iter_nodes(data):
    if isinstance(data, list):
        for item in data:
            yield from _iter_nodes(item)
    elif isinstance(data, dict):
        yield data
        if "@graph" in data:
            yield from _iter_nodes(data["@graph"])


def _nodes_of_type(html: str, type_name: str):
    """Tous les nœuds JSON-LD du @type demandé présents dans la page."""
    wanted = type_name.lower()
    for block in _LDJSON_RE.findall(html):
        try:
            data = json.loads(block.strip())
        except json.JSONDecodeError:
            continue
        for node in _iter_nodes(data):
            t = node.get("@type")
            types = t if isinstance(t, list) else [t]
            if any(str(x).lower() == wanted for x in types if x):
                yield node


def _find_product_node(html: str) -> dict | None:
    return next(_nodes_of_type(html, "Product"), None)


def _extract_from_jsonld(node: dict) -> dict:
    out = {}
    if node.get("name"):
        out["name"] = str(node["name"]).strip()[:150]

    image = node.get("image")
    if isinstance(image, list) and image:
        image = image[0]
    if isinstance(image, dict):
        image = image.get("url")
    if isinstance(image, str) and image.startswith("http"):
        out["image"] = image

    offers = node.get("offers")
    if isinstance(offers, list) and offers:
        offers = offers[0]
    if isinstance(offers, dict):
        price = offers.get("price") or offers.get("lowPrice")
        value = _to_float(price)
        if value > 0:
            currency = str(offers.get("priceCurrency") or "").upper() or "N/A"
            out["price_value"] = value
            out["currency"] = currency
            out["price"] = f"{value:g} {currency}".strip()
    return out


def _extract_from_meta(html: str) -> dict:
    out = {}
    price = _meta_content(html, "product:price:amount") or _meta_content(html, "og:price:amount") \
        or _meta_content(html, "price")
    value = _to_float(price)
    if value > 0:
        currency = (_meta_content(html, "product:price:currency")
                    or _meta_content(html, "og:price:currency")
                    or _meta_content(html, "priceCurrency") or "").upper()
        out["price_value"] = value
        out["currency"] = currency or "N/A"
        out["price"] = f"{value:g} {currency}".strip()

    image = _meta_content(html, "og:image")
    if image and image.startswith("http"):
        out["image"] = image

    title = _meta_content(html, "og:title")
    if title:
        out["og_title"] = title.strip()[:150]
    return out


def _listing_children(html: str) -> list[dict]:
    """
    Pour une page de listing exposant un ItemList JSON-LD, retourne les
    fiches produit référencées : [{"name":..., "url":...}, ...]
    """
    children = []
    for node in _nodes_of_type(html, "ItemList"):
        for elem in node.get("itemListElement", []):
            if not isinstance(elem, dict):
                continue
            item = elem.get("item") if isinstance(elem.get("item"), dict) else elem
            url = item.get("url") or item.get("@id") or elem.get("url")
            name = item.get("name") or elem.get("name")
            if isinstance(url, str) and url.startswith("http"):
                children.append({"name": name, "url": url})
    return children


# ─── Enrichissement d'un produit (page unique) ───────────────────────────────

def _apply_extraction(product: dict, html: str) -> bool:
    """Extrait Product JSON-LD + OpenGraph de `html` et met à jour `product`."""
    found = {}
    node = _find_product_node(html)
    if node:
        found = _extract_from_jsonld(node)

    meta = _extract_from_meta(html)
    for key in ("price", "price_value", "currency", "image"):
        if key not in found and key in meta:
            found[key] = meta[key]
    if "name" not in found and product.get("name") in (None, "", "N/A") and meta.get("og_title"):
        found["name"] = meta["og_title"]

    if not found:
        return False
    product.update({k: v for k, v in found.items() if k != "og_title"})
    product["enriched"] = True
    return True


def enrich_product(product: dict) -> bool:
    """Télécharge la page du produit et complète prix / image / nom."""
    html = _fetch_html(product.get("url", ""))
    if html is None:
        return False
    return _apply_extraction(product, html)


# ─── Enrichissement de tous les résultats ────────────────────────────────────

def enrich_all_results(raw_results: dict) -> dict:
    """
    Enrichit les produits bruts (en place), sites spécifiques d'abord.
    Les pages de listing (ItemList) sont explorées : leurs fiches produit
    sont ajoutées comme nouveaux candidats. Budget : MAX_PAGES_PER_RUN
    téléchargements au total.
    """
    print("\n💎 Enrichissement des pages produits (JSON-LD / OpenGraph)...\n")

    ordered = []
    for site in ("tayara", "jumia", "amazon", "generic"):
        for product in raw_results.get(site, []):
            ordered.append((site, product))

    budget = MAX_PAGES_PER_RUN
    enriched = 0
    with_price = 0
    discovered = []  # fiches produit extraites des pages de listing

    for site, product in ordered:
        if budget <= 0:
            break
        budget -= 1
        html = _fetch_html(product.get("url", ""))
        if html is None:
            continue

        if _apply_extraction(product, html):
            enriched += 1
            if product.get("price_value", 0) > 0:
                with_price += 1
                print(f"  💰 {str(product.get('name', ''))[:60]} → {product.get('price')}")
            continue

        # Page de listing ? → on descend vers les fiches produit référencées
        for child in _listing_children(html)[:MAX_CHILDREN_PER_LISTING]:
            if budget <= 0:
                break
            budget -= 1
            child_html = _fetch_html(child["url"])
            if child_html is None:
                continue
            new_product = {
                "name"   : child.get("name") or "N/A",
                "price"  : "N/A",
                "url"    : child["url"],
                "image"  : "N/A",
                "snippet": "",
                "source" : product.get("source", "web"),
            }
            if _apply_extraction(new_product, child_html):
                enriched += 1
                discovered.append((site, new_product))
                if new_product.get("price_value", 0) > 0:
                    with_price += 1
                    print(f"  💰 {str(new_product.get('name', ''))[:60]} → {new_product.get('price')} "
                          f"(via listing)")

    for site, new_product in discovered:
        raw_results.setdefault(site, []).append(new_product)

    print(f"\n  ✅ Enrichissement : {enriched} produits enrichis "
          f"(dont {len(discovered)} découverts via listings), {with_price} prix récupérés\n")
    return raw_results
