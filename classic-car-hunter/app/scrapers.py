"""Multi-portal Nationwide & Auction scraper engine across 18 US auto & collector auction portals."""

from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import math
import re
import time
from typing import Any, Optional
from urllib.parse import parse_qsl, quote_plus, urlencode, urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup


def _get_chrome_session():
    from curl_cffi import requests as crequests
    return crequests.Session(impersonate="chrome")

from app.geo import (
    DEERFIELD_BEACH_LAT,
    DEERFIELD_BEACH_LON,
    STATE_NAME_TO_CODE,
    estimate_distance_from_deerfield,
    parse_location_parts,
    resolve_reference_coords,
)
from app.taxonomy import ALL_PORTAL_IDS, AUCTION_PORTAL_IDS, resolve_portal_slugs

# Parts / memorabilia / road-art exclusion keywords across eBay & US Auction houses
PART_KEYWORDS = [
    "gasket", "thermostat", "fan clutch", "print ad", "brochure", "manual",
    "model kit", "diecast", "1:18", "1:24", "1:43", "1/18", "emblem", "script",
    "hubcap", "wheel cover", "tail light", "taillight", "headlight", "bezel",
    "fender skirt", "bumper", "grille", "carburetor", "distributor", "water pump",
    "fuel pump", "brake shoe", "brake drum", "master cylinder", "ignition",
    "wiring harness", "weatherstrip", "floor mat", "carpet", "seat cover",
    "steering wheel", "horn ring", "radio", "speedometer", "clock", "ash tray",
    "door handle", "window crank", "mirror", "molding", "trim piece", "key blank",
    "owners guide", "shop manual", "sales catalog", "magazine", "postcard", "toy",
    "neon sign", "porcelain sign", "road art", "memorabilia", "pedal car",
    "gas pump", "poster", "banner", "lug nut", "owners manual",
]

COACHBUILT_KEYWORDS = [
    "eureka", "hearse", "ambulance", "commercial chassis", "commercial",
    "flower car", "miller meteor", "miller-meteor", "superior", "funeral",
    "coach", "3-way", "combination", "ecto", "s&s", "hess & eisenhardt",
]

EBAY_BRL_TO_USD_RATE = 5.0628


def parse_price_to_usd(raw_price: Any) -> tuple[Optional[int], str]:
    """Convert raw price string or number into (price_usd_int, formatted_display)."""
    if raw_price is None:
        return None, "Sob consulta"

    if isinstance(raw_price, (int, float)):
        val = int(round(raw_price))
        if val <= 0:
            return None, "Sob consulta"
        return val, f"${val:,}"

    text = str(raw_price).strip()
    if not text:
        return None, "Sob consulta"

    # Handle range like "$20,000 to $30,000" -> take first number
    is_brl = "R$" in text or "BRL" in text.upper()
    obo = " (OBO)" if "obo" in text.lower() or "best offer" in text.lower() else ""

    m = re.search(r"(\d[\d,\.]*)", text)
    if not m:
        return None, text

    num_str = m.group(1)
    # Standard US format: 37,995.00 or 37,995
    if "," in num_str and "." in num_str:
        if num_str.rfind(".") > num_str.rfind(","):
            num_str = num_str.replace(",", "")
        else:
            num_str = num_str.replace(".", "").replace(",", ".")
    elif "," in num_str:
        # Check if comma is thousands separator (e.g. 37,995)
        parts = num_str.split(",")
        if len(parts[-1]) == 3:
            num_str = num_str.replace(",", "")
        else:
            num_str = num_str.replace(",", ".")

    try:
        val_float = float(num_str)
    except ValueError:
        return None, text

    if is_brl:
        usd_val = int(round(val_float / EBAY_BRL_TO_USD_RATE / 50.0) * 50)
        return usd_val, f"~${usd_val:,} USD{obo}"

    usd_val = int(round(val_float))
    if usd_val <= 0:
        return None, "Sob consulta"
    return usd_val, f"${usd_val:,}{obo}"


def extract_year_from_text(text: str, default: Optional[int] = None) -> Optional[int]:
    m = re.search(r"\b(19[2-9]\d|20[0-2]\d)\b", text or "")
    return int(m.group(1)) if m else default


def _fmt_usd_compact(val: int) -> str:
    if val >= 1_000_000:
        m = val / 1_000_000.0
        return f"${m:.1f}M" if m % 1 else f"${int(m)}M"
    if val >= 1000:
        return f"${val // 1000}k"
    return f"${val:,}"


def is_likely_part_or_memorabilia(title: str, price_usd: Optional[int], is_auction_portal: bool = False) -> bool:
    """Filter out non-vehicle parts/literature/road-art while allowing $1+ auction bids and project cars."""
    t_low = (title or "").lower()
    if not is_auction_portal and price_usd is not None and price_usd < 150 and not any(
        w in t_low for w in ("project", "barn", "roller", "parts car", "salvage", "coupe", "sedan", "convertible", "fastback", "hearse")
    ):
        return True
    for kw in PART_KEYWORDS:
        if kw.lower() in t_low:
            return True
    # Range of years like "1953-1962" or "1960-1992" in title is almost always a replacement part
    if re.search(r"\b(19\d\d)\s*[-/]\s*(19\d\d|20\d\d|\d\d)\b", t_low):
        return True
    return False


MODEL_SYNONYMS_MAP: dict[str, list[str]] = {
    "e-type": ["e-type", "e type", "xke", "xk-e"],
    "sl-class": ["sl", "190sl", "230sl", "250sl", "280sl", "300sl", "380sl", "450sl", "500sl", "560sl", "sl320", "sl500", "sl55", "sl600", "sl63", "sl65"],
    "g-class": ["g-class", "g500", "g55", "g63", "g300", "280ge", "300gd", "g-wagen", "gelandewagen"],
    "3 series": ["3 series", "318", "320", "323", "325", "328", "330", "335", "e21", "e30", "e36", "e46"],
    "5 series": ["5 series", "525", "528", "530", "533", "535", "540", "e12", "e28", "e34", "e39"],
    "6 series": ["6 series", "630", "633", "635", "m6", "e24"],
    "8 series": ["8 series", "840", "850", "e31"],
    "eureka": ["eureka", "hearse", "ambulance", "funeral", "miller", "superior", "flower car", "commercial"],
    "miller-meteor": ["miller", "meteor", "superior", "hearse", "ambulance", "funeral", "ecto"],
    "beetle": ["beetle", "bug", "super beetle", "fusca"],
    "bus": ["bus", "type 2", "transporter", "kombi", "samba", "westfalia", "vanagon", "microbus"],
}


_MAKE_ALIAS_MAP: dict[str, list[str]] = {
    "mercedes-benz": ["mercedes-benz", "mercedes benz", "mercedes"],
    "alfa romeo": ["alfa romeo", "alfa-romeo", "alfa"],
    "aston martin": ["aston martin", "aston-martin"],
    "austin-healey": ["austin-healey", "austin healey", "healey"],
    "land rover": ["land rover", "land-rover", "range rover"],
    "rolls-royce": ["rolls-royce", "rolls royce"],
    "international harvester": ["international harvester", "international", "ih scout", "scout"],
    "chevrolet": ["chevrolet", "chevy"],
    "volkswagen": ["volkswagen", "vw"],
    "plymouth": ["plymouth", "cuda", "'cuda"],
    "american motors": ["amc", "american motors"],
    "amc": ["amc", "american motors", "rambler"],
}

_TRACKING_QS_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "trk", "_trksid",
}

_GENERIC_NAV_TITLE_SET = {
    "view details", "view lot", "details", "learn more", "see more", "next", "previous",
    "buy now", "place bid", "sign in", "login", "register", "home", "search",
}


def _title_matches_make(text: str, make: str) -> bool:
    """Match canonical or compound make names (including hyphenated/spaced aliases)."""
    mk = (make or "").strip().lower()
    if not mk:
        return True
    hay = (text or "").lower()
    if mk in hay:
        return True
    spaced = mk.replace("-", " ")
    if spaced in hay:
        return True
    for alias in _MAKE_ALIAS_MAP.get(mk, []):
        if re.search(rf"\b{re.escape(alias)}\b", hay):
            return True
    return False


def _normalize_url(raw_url: str, base_domain: str = "") -> str:
    """Resolve relative links, strip tracking params, and reject broken or generic search/pagination URLs."""
    raw = str(raw_url or "").strip()
    if not raw or raw.startswith(("#", "javascript:", "mailto:", "tel:")):
        return ""
    if raw.startswith("//"):
        raw = "https:" + raw
    if base_domain and not re.match(r"^https?://", raw, flags=re.I):
        raw = urljoin(base_domain.rstrip("/") + "/", raw.lstrip("/"))
    try:
        parsed = urlparse(raw)
    except Exception:
        return ""
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return ""

    # Reject obvious pagination or empty search navigation links
    low_path = (parsed.path or "").lower()
    if any(p in low_path for p in ("/login", "/register", "/privacy", "/terms", "/contact", "/about")):
        return ""

    kept_qs = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_QS_PARAMS
    ]
    clean_query = urlencode(kept_qs, doseq=True)
    clean_path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), clean_path, "", clean_query, ""))


def _normalize_image_url(raw_img: str, base_domain: str = "") -> str:
    img = str(raw_img or "").strip()
    if not img or img.startswith(("data:image/svg", "javascript:")):
        return ""
    if img.startswith("//"):
        return "https:" + img
    if base_domain and img.startswith("/"):
        return urljoin(base_domain.rstrip("/") + "/", img.lstrip("/"))
    return img if re.match(r"^https?://", img, flags=re.I) else ""


def _normalize_listing_item(
    item: dict[str, Any],
    watchlist: dict[str, Any],
    base_domain: str = "",
    seller_fallback: str = "Portal EUA",
    is_auction: bool = False,
) -> Optional[dict[str, Any]]:
    """Normalize and validate title, URL, image, price, location and state before scoring."""
    clean_url = _normalize_url(item.get("url") or "", base_domain=base_domain)
    if not clean_url:
        return None

    clean_title = re.sub(r"\s+", " ", str(item.get("title") or "")).strip()
    if len(clean_title) < 6 or clean_title.lower() in _GENERIC_NAV_TITLE_SET:
        return None

    item["url"] = clean_url
    item["title"] = clean_title[:160]
    item["image_url"] = _normalize_image_url(item.get("image_url") or "", base_domain=base_domain)
    item["make"] = str(item.get("make") or watchlist.get("make") or "").strip()
    item["model"] = str(item.get("model") or watchlist.get("model_primary") or "").strip()

    raw_state = str(item.get("state") or "").strip()
    if len(raw_state) > 2:
        raw_state = STATE_NAME_TO_CODE.get(raw_state.lower(), "")
    else:
        raw_state = raw_state.upper()
    item["state"] = raw_state if len(raw_state) == 2 else ""

    loc = re.sub(r"\s+", " ", str(item.get("location") or "")).strip(" ,-")
    if not loc:
        if item.get("city") and item.get("state"):
            loc = f"{item['city']}, {item['state']}"
        elif item.get("state"):
            loc = f"{item['state']}, EUA"
        else:
            loc = f"Estados Unidos ({seller_fallback})"
    item["location"] = loc[:120]

    if not item.get("price_display"):
        if item.get("price_usd"):
            item["price_display"] = f"${int(item['price_usd']):,}" + (" (Leilão)" if is_auction else "")
        else:
            item["price_display"] = "🔨 Leilão / Sob consulta" if is_auction else "Sob consulta"

    return score_and_classify_listing(item, watchlist)


def _completeness_score(it: dict[str, Any]) -> tuple[int, int, int, int]:
    return (
        1 if it.get("image_url") else 0,
        1 if it.get("price_usd") is not None else 0,
        1 if it.get("state") else 0,
        int(it.get("match_score") or 0),
    )


def _deduplicate_listings(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove duplicate listings by normalized URL and normalized (source, year, title, price) keeping richest metadata."""
    by_url: dict[str, dict[str, Any]] = {}
    for it in items:
        norm_url = _normalize_url(it.get("url") or "") or str(it.get("id") or "")
        existing = by_url.get(norm_url)
        if existing is None or _completeness_score(it) > _completeness_score(existing):
            by_url[norm_url] = it

    by_sig: dict[tuple[Any, ...], dict[str, Any]] = {}
    for it in by_url.values():
        t_key = re.sub(r"[^a-z0-9]+", "", str(it.get("title") or "").lower())[:48]
        sig = (
            str(it.get("source") or "").lower(),
            it.get("year"),
            t_key,
            it.get("price_usd"),
        )
        existing = by_sig.get(sig)
        if existing is None or _completeness_score(it) > _completeness_score(existing):
            by_sig[sig] = it

    return list(by_sig.values())


def _haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in miles between two coordinates."""
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a))), 1)


def _get_model_search_aliases(make: str, model: str, y_min: int = 1900, y_max: int = 2026) -> list[str]:
    """Expand series/multi-badge models (e.g. Mercedes SL-Class R129 -> SL500, 500SL, 300SL, SL320, SL600)."""
    mk = (make or "").strip().lower()
    md = (model or "").strip().lower()
    out: list[str] = []

    def _add(tok: str) -> None:
        t = tok.strip().lower()
        if t and t not in out:
            out.append(t)

    _add(re.sub(r"[^a-z0-9-]+", "-", md.split("/")[0].strip()).strip("-"))

    if "/" in md:
        for part in md.split("/"):
            p_clean = re.sub(r"\([^)]*\)", "", part).strip()
            for tok in re.findall(r"[a-z0-9]+", p_clean):
                if len(tok) >= 2 and tok not in ("class", "series", "pagoda", "the", "and"):
                    _add(tok)

    if "mercedes" in mk and ("sl-class" in md or md == "sl" or "r129" in md or "r107" in md or "560sl" in md or "500sl" in md or "sl500" in md):
        if y_max >= 1989 and y_min <= 2002:
            for a in ("sl-class", "sl500", "500sl", "300sl", "sl320", "sl600", "600sl", "r129"):
                _add(a)
        if y_min <= 1989 and y_max >= 1971:
            for a in ("560sl", "450sl", "380sl", "350sl", "r107"):
                _add(a)
    elif "mercedes" in mk and ("s-class" in md or "sel" in md or "sec" in md):
        for a in ("s-class", "560sel", "560sec", "500sel", "420sel", "300sd", "300se", "s500", "s320"):
            _add(a)
    elif "mercedes" in mk and ("e-class" in md or "300e" in md or "500e" in md):
        for a in ("e-class", "300e", "500e", "300ce", "e320", "e420"):
            _add(a)
    elif "bmw" in mk and "3-series" in md:
        for a in ("3-series", "325i", "325is", "318i", "325e", "m3"):
            _add(a)
    elif "bmw" in mk and "5-series" in md:
        for a in ("5-series", "535i", "528e", "530i", "540i", "m5"):
            _add(a)
    elif "bmw" in mk and "6-series" in md:
        for a in ("6-series", "635csi", "633csi", "m6"):
            _add(a)
    elif "porsche" in mk and "911" in md:
        for a in ("911", "911-carrera", "911-targa", "911-turbo", "964", "993"):
            _add(a)

    return out


def _sample_generation_years(y_min: int, y_max: int, max_count: int = 4) -> list[int]:
    """Pick representative years inside [y_min, y_max] for portal search URLs."""
    if y_min >= y_max:
        return [y_min]
    span = y_max - y_min + 1
    if span <= max_count:
        return list(range(y_min, y_max + 1))
    step = (y_max - y_min) / float(max_count - 1)
    return sorted({int(round(y_min + i * step)) for i in range(max_count)})


def _matches_watchlist_generation_and_model(
    title: str,
    year: Optional[int],
    watchlist: dict[str, Any],
    extra_text: str = "",
) -> bool:
    """Strictly enforce that a scraped vehicle belongs to the requested generation [year_min..year_max] and target model."""
    y_min = int(watchlist.get("year_min", 1900))
    y_max = int(watchlist.get("year_max", 2026))
    if y_min > y_max:
        y_min, y_max = y_max, y_min

    eff_year = year or extract_year_from_text(f"{title} {extra_text}")
    if eff_year is None or not (y_min <= eff_year <= y_max):
        return False

    raw_model = (watchlist.get("model_primary") or "").strip().lower()
    if not raw_model:
        return True

    haystack = f"{title} {extra_text}".lower()
    haystack_compact = re.sub(r"[\s\-_/']", "", haystack)

    tokens: list[str] = []
    for part in raw_model.split("/"):
        p = part.strip()
        if not p:
            continue
        tokens.append(p)
        p_clean = p.lstrip("'")
        if p_clean != p:
            tokens.append(p_clean)
        for syn_key, syns in MODEL_SYNONYMS_MAP.items():
            if syn_key in p:
                tokens.extend(syns)

    for tok in tokens:
        if len(tok) <= 3:
            if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", haystack):
                return True
            continue
        if tok in haystack:
            return True
        tok_compact = re.sub(r"[\s\-_/']", "", tok)
        if len(tok_compact) >= 4 and tok_compact in haystack_compact:
            return True

    return False


def score_and_classify_listing(
    item: dict[str, Any],
    watchlist: dict[str, Any],
) -> dict[str, Any]:
    """Enrich listing with geolocation distance, price status, match tier, and 0-100 score."""
    title = item.get("title", "")
    subtitle = item.get("subtitle", "")
    desc = item.get("description", "")
    model = item.get("model", "")
    full_text = f"{title} {subtitle} {model} {desc}".lower()

    year = item.get("year") or extract_year_from_text(title)
    item["year"] = year

    price_usd = item.get("price_usd")
    p_min = max(1, int(watchlist.get("price_min", 1)))
    p_max = min(1_000_000, max(p_min, int(watchlist.get("price_max", 1_000_000))))
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", 1960))
    search_scope = (watchlist.get("search_scope") or "nationwide").strip().lower()
    primary_kw = (watchlist.get("model_primary") or "Eureka").strip().lower()
    primary_tokens = [p.strip() for p in primary_kw.split("/") if p.strip()] or [primary_kw]
    related_kws = [
        k.strip().lower()
        for k in (watchlist.get("related_keywords") or "").split(",")
        if k.strip()
    ]

    # 1. Geolocation & Distance to Reference US Export Port (default: Deerfield Beach, FL)
    ref_lat, ref_lon = resolve_reference_coords(
        city=watchlist.get("target_city"),
        state=watchlist.get("target_state"),
        zip_code=watchlist.get("target_zip"),
        fallback_lat=float(watchlist.get("target_lat") or DEERFIELD_BEACH_LAT),
        fallback_lon=float(watchlist.get("target_lon") or DEERFIELD_BEACH_LON),
    )
    dist_miles, prox_badge = estimate_distance_from_deerfield(
        raw_location=item.get("location", ""),
        city=item.get("city"),
        state=item.get("state"),
        zip_code=item.get("zip_code"),
        ref_lat=ref_lat,
        ref_lon=ref_lon,
    )
    if dist_miles is None and item.get("distance_miles") is not None:
        dist_miles = float(item["distance_miles"])
        prox_badge = f"EUA ({int(dist_miles)} mi)"

    item["distance_miles"] = dist_miles
    item["proximity_badge"] = prox_badge

    # 2. Price Status
    reasons: list[str] = []
    price_points = 0
    src_is_auction = item.get("source") in AUCTION_PORTAL_IDS
    if price_usd is None:
        price_status = "unknown"
        reasons.append("🔨 Leilão ativo / Sob consulta" if src_is_auction else "Preço sob consulta / leilão")
        price_points = 16 if src_is_auction else 10
    elif p_min <= price_usd <= p_max:
        price_status = "in_budget"
        reasons.append(f"Na faixa ideal ({_fmt_usd_compact(p_min)}–{_fmt_usd_compact(p_max)})")
        price_points = 25
    elif (p_min * 0.7) <= price_usd < p_min:
        price_status = "below_budget"
        reasons.append(f"Abaixo do piso (${price_usd:,})")
        price_points = 18
    elif p_max < price_usd <= (p_max * 1.25):
        price_status = "near_budget"
        reasons.append(f"Próximo ao teto (${price_usd:,} negociável)")
        price_points = 15
    elif price_usd < (p_min * 0.7):
        price_status = "below_budget"
        reasons.append(f"Lance inicial / Projeto (${price_usd:,})")
        price_points = 12
    else:
        price_status = "above_budget"
        reasons.append(f"Acima de {_fmt_usd_compact(p_max)} (${price_usd:,})")
        price_points = 0

    item["price_status"] = price_status

    # 3. Vehicle Match Tier
    has_primary = bool(primary_tokens and any(tok in full_text for tok in primary_tokens))
    is_hearse_watchlist = any(k in (primary_kw + " " + " ".join(related_kws)) for k in ("eureka", "hearse", "ambulance", "funeral", "miller"))
    kw_pool = related_kws if related_kws else (COACHBUILT_KEYWORDS if is_hearse_watchlist else [])
    matched_related = [kw for kw in kw_pool if kw in full_text]
    is_target_year = year is not None and (y_min <= year <= y_max)
    is_near_year = year is not None and ((y_min - 3) <= year <= (y_max + 3))

    if has_primary:
        match_tier = "exact_target"
        match_tier_label = f"🎯 Alvo Exato ({watchlist.get('model_primary', 'Alvo')})"
        vehicle_points = 55 if is_target_year else (49 if is_near_year else 42)
        reasons.insert(0, f"Modelo '{watchlist.get('model_primary', '')}' identificado")
    elif matched_related:
        match_tier = "coachbuilt"
        kw_display = matched_related[0].title()
        if is_hearse_watchlist and year and year >= 1985:
            match_tier_label = f"⚱️ Funeral Coach Moderno ({year})"
            vehicle_points = 18
            reasons.insert(0, f"Coach moderno ({year})")
        elif is_target_year or (is_hearse_watchlist and year and 1955 <= year <= 1966):
            label_prefix = "🚑 Coachbuilt Clássica" if is_hearse_watchlist else "✨ Variante Alvo"
            match_tier_label = f"{label_prefix} ({kw_display})"
            vehicle_points = 50 if is_target_year else 46
            reasons.insert(0, f"Variante relevante ({year or ''} - {', '.join(set(k.title() for k in matched_related[:2]))})")
        else:
            label_prefix = "🚑 Coachbuilt Vintage" if is_hearse_watchlist else "✨ Variante Relacionada"
            match_tier_label = f"{label_prefix} ({kw_display})"
            vehicle_points = 38
            reasons.insert(0, f"Variante relacionada ({', '.join(set(k.title() for k in matched_related[:2]))})")
    elif is_target_year and price_status in ("in_budget", "near_budget", "below_budget", "unknown"):
        match_tier = "year_make_budget"
        yr_str = str(y_min) if y_min == y_max else f"{y_min}-{y_max}"
        match_tier_label = f"💰 {watchlist.get('make', 'Clássico')} {yr_str} no Orçamento"
        vehicle_points = 32
        reasons.insert(0, f"{watchlist.get('make', '')} {year} na faixa de busca")
    else:
        match_tier = "year_make_other"
        match_tier_label = f"🇺🇸 {watchlist.get('make', 'Clássico')} {year or y_min}"
        vehicle_points = 18

    # 4. Geographic Scoring: Nationwide (coast-to-coast fairness) vs Regional (port proximity priority)
    target_city_label = watchlist.get("target_city") or "Deerfield Beach"
    if search_scope == "nationwide":
        if dist_miles is not None and dist_miles <= 350:
            prox_points = 20
            reasons.append(f"Próximo ao porto base {target_city_label} ({int(dist_miles)} mi)")
        else:
            prox_points = 16
            st_lbl = item.get("state") or "EUA"
            reasons.append(f"🇺🇸 Busca Nationwide ({st_lbl})")
    else:
        prox_points = 5
        if dist_miles is not None:
            if dist_miles <= 100:
                prox_points = 20
                reasons.append(f"Muito próximo de {target_city_label} ({int(dist_miles)} mi)")
            elif dist_miles <= 350 or item.get("state") == (watchlist.get("target_state") or "FL"):
                prox_points = 16
                reasons.append(f"No estado-base ({int(dist_miles)} mi de {target_city_label})")
            elif dist_miles <= 750:
                prox_points = 11
                reasons.append(f"Região Sudeste ({int(dist_miles)} mi)")
            elif dist_miles <= 1300:
                prox_points = 6

    total_score = min(100, max(5, vehicle_points + price_points + prox_points))
    item["match_tier"] = match_tier
    item["match_tier_label"] = match_tier_label
    item["match_score"] = total_score
    item["match_reasons"] = reasons
    return item


def _make_listing_id(watchlist_id: int, source: str, ext_id: str) -> str:
    if int(watchlist_id or 1) == 1:
        return f"{source}:{ext_id}"
    return f"w{watchlist_id}:{source}:{ext_id}"


# =====================================================================
# 1. CLASSICCARS.COM SCRAPER
# =====================================================================
def scrape_classiccars(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Scrape ClassicCars.com using standardized taxonomy slugs, badge aliases, and deeper pagination."""
    slugs = resolve_portal_slugs(watchlist.get("make") or "", watchlist.get("model_primary") or "")
    make_slug = slugs["make"]["classiccars"]
    primary_slug = slugs["model"]["classiccars"]
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", 1960))
    related_raw = (watchlist.get("related_keywords") or "").lower()
    aliases = _get_model_search_aliases(watchlist.get("make") or "", watchlist.get("model_primary") or "", y_min, y_max)

    year_segment = str(y_min) if y_min == y_max else f"{y_min}-{y_max}"
    urls = []
    if primary_slug:
        urls.append(f"https://classiccars.com/listings/find/{year_segment}/{make_slug}/{primary_slug}")
    for alias in aliases[:6]:
        u_alias = f"https://classiccars.com/listings/find/{year_segment}/{make_slug}/{alias}"
        if u_alias not in urls:
            urls.append(u_alias)
    if "hearse" in related_raw or primary_slug in ("eureka", "hearse"):
        urls.append(f"https://classiccars.com/listings/find/{year_segment}/{make_slug}/hearse")
        urls.append(f"https://classiccars.com/listings/find/{year_segment}/{make_slug}")
    elif not primary_slug or len(aliases) > 1:
        urls.append(f"https://classiccars.com/listings/find/{year_segment}/{make_slug}")

    results: dict[str, dict[str, Any]] = {}
    session = _get_chrome_session()

    for url in list(dict.fromkeys(urls)):
        try:
            for page_num in range(1, 5):
                page_url = url if page_num == 1 else f"{url}{'&' if '?' in url else '?'}p={page_num}"
                resp = session.get(page_url, timeout=16)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select("div.search-result-item")
                if not cards:
                    break
                for card in cards:
                    ld_script = card.find("script", type="application/ld+json")
                    ld_data = {}
                    if ld_script and ld_script.string:
                        try:
                            ld_data = json.loads(ld_script.string.strip())
                        except Exception:
                            ld_data = {}

                    sku = ld_data.get("sku") or ""
                    link_el = card.select_one("a[href*='/listings/view/']")
                    href = (
                        ld_data.get("offers", {}).get("url")
                        or (link_el["href"] if link_el and link_el.has_attr("href") else "")
                    )
                    full_url = _normalize_url(href, "https://classiccars.com")
                    if not full_url:
                        continue

                    if not sku:
                        m_id = re.search(r"/listings/view/(\d+)", full_url)
                        sku = f"CC-{m_id.group(1)}" if m_id else full_url

                    if sku in results:
                        continue

                    title_el = card.select_one(".h-sri-car-title")
                    title = (
                        ld_data.get("name")
                        or (title_el.get_text(" ", strip=True) if title_el else "")
                    ).strip()
                    if not title:
                        continue
                    make_ref = watchlist.get("make") or make_slug
                    if not _title_matches_make(f"{title} {ld_data.get('manufacturer', '')}", make_ref):
                        continue

                    # Extract location from aria-label ("... for sale in Venice, Florida") and ZIP from URL slug
                    aria = link_el.get("aria-label", "") if link_el else ""
                    loc_str = ""
                    m_loc = re.search(r"for sale in\s+(.+)$", aria, flags=re.I)
                    if m_loc:
                        loc_str = m_loc.group(1).strip()

                    m_zip = re.search(r"-(\d{5})$", full_url)
                    zip_code = m_zip.group(1) if m_zip else None
                    city, state_code, parsed_zip = parse_location_parts(loc_str)
                    zip_code = zip_code or parsed_zip
                    if city and state_code:
                        loc_display = f"{city.title()}, {state_code}" + (f" {zip_code}" if zip_code else "")
                    else:
                        loc_display = loc_str

                    price_el = card.select_one(".mrg-b-sri-price")
                    raw_price = (
                        price_el.get_text(" ", strip=True)
                        if price_el
                        else ld_data.get("offers", {}).get("price")
                    )
                    price_usd, price_display = parse_price_to_usd(raw_price)

                    img_el = card.select_one("img")
                    image_url = (
                        ld_data.get("image", {}).get("url")
                        or (img_el.get("data-src") or img_el.get("src") if img_el else "")
                    )

                    desc_el = card.select_one(".h-sri-desc-text")
                    description = (
                        ld_data.get("description")
                        or (desc_el.get_text(" ", strip=True) if desc_el else "")
                    )

                    seller_el = card.select_one(".rib-standard")
                    seller_info = seller_el.get_text(" ", strip=True) if seller_el else "ClassicCars.com"

                    year = extract_year_from_text(str(ld_data.get("modelDate") or title))
                    if not _matches_watchlist_generation_and_model(title, year, watchlist, str(ld_data.get("model") or "")):
                        continue

                    item = _normalize_listing_item(
                        {
                            "id": _make_listing_id(watchlist["id"], "classiccars", str(sku)),
                            "watchlist_id": watchlist["id"],
                            "source": "classiccars",
                            "external_id": str(sku),
                            "title": title,
                            "subtitle": ld_data.get("model", ""),
                            "year": year,
                            "make": ld_data.get("manufacturer", watchlist.get("make", "")),
                            "model": ld_data.get("model", ""),
                            "price_usd": price_usd,
                            "price_display": price_display,
                            "location": loc_display,
                            "city": city.title() if city else "",
                            "state": state_code or "",
                            "zip_code": zip_code or "",
                            "url": full_url,
                            "image_url": image_url,
                            "description": description,
                            "seller_info": seller_info,
                        },
                        watchlist,
                        base_domain="https://classiccars.com",
                        seller_fallback="ClassicCars.com",
                    )
                    if item:
                        results[sku] = item
                if len(cards) < 15:
                    break
        except Exception as exc:
            print(f"[ClassicCars] Error scraping {url}: {exc}")

    return list(results.values())


# =====================================================================
# 2. AUTOTRADER CLASSICS SCRAPER
# =====================================================================
def scrape_autotrader(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Scrape Classics on Autotrader using standardized taxonomy slugs and window.__PRELOADED_STATE__ JSON."""
    slugs = resolve_portal_slugs(watchlist.get("make") or "", watchlist.get("model_primary") or "")
    make_slug = slugs["make"]["autotrader"]
    model_slug = slugs["model"]["autotrader"]
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    gen_years = _sample_generation_years(y_min, y_max, max_count=3)
    primary_kw = (watchlist.get("model_primary") or "").split("/")[0].strip().lower()
    related_kws = [k.strip().lower() for k in (watchlist.get("related_keywords") or "").split(",") if k.strip()]
    aliases = _get_model_search_aliases(watchlist.get("make") or "", watchlist.get("model_primary") or "", y_min, y_max)

    urls = []
    if model_slug and model_slug != make_slug:
        urls.append(f"https://classics.autotrader.com/classic-cars-for-sale/{make_slug}_{model_slug}-for-sale?year_from={y_min}&year_to={y_max}")
        for alias in aliases[1:6]:
            a_slug = alias.replace("-", "_")
            urls.append(f"https://classics.autotrader.com/classic-cars-for-sale/{make_slug}_{a_slug}-for-sale?year_from={y_min}&year_to={y_max}")
        for yr in gen_years:
            urls.append(f"https://classics.autotrader.com/classic-cars-for-sale/{yr}-{make_slug}_{model_slug}-for-sale")
    else:
        for yr in gen_years:
            urls.append(f"https://classics.autotrader.com/classic-cars-for-sale/{yr}-{make_slug}-for-sale")
    if len(aliases) > 1:
        urls.append(f"https://classics.autotrader.com/classic-cars-for-sale/{make_slug}-for-sale?year_from={y_min}&year_to={y_max}")
    if primary_kw and primary_kw in ("eureka", "hearse"):
        for rkw in (related_kws or ["hearse", "ambulance"])[:2]:
            urls.append(f"https://classics.autotrader.com/classic-cars-for-sale/{make_slug}-for-sale?keyword={quote_plus(rkw)}")

    results: dict[str, dict[str, Any]] = {}
    session = _get_chrome_session()
    decoder = json.JSONDecoder()

    for url in list(dict.fromkeys(urls)):
        try:
            for page_num in (1, 2):
                page_url = url if page_num == 1 else f"{url}{'&' if '?' in url else '?'}page={page_num}"
                resp = session.get(page_url, timeout=16)
                if resp.status_code != 200:
                    break

                # Also extract descriptions from ld+json if present
                soup = BeautifulSoup(resp.text, "lxml")
                ld_descriptions: dict[str, str] = {}
                ld_tag = soup.find("script", type="application/ld+json")
                if ld_tag and ld_tag.string:
                    try:
                        ld_list = json.loads(ld_tag.string)
                        if isinstance(ld_list, list):
                            for entry in ld_list:
                                if isinstance(entry, dict) and entry.get("@type") == "Car":
                                    ld_descriptions[entry.get("name", "")] = entry.get("description", "")
                    except Exception:
                        pass

                marker = "window.__PRELOADED_STATE__ = "
                idx = resp.text.find(marker)
                if idx == -1:
                    break

                state, _ = decoder.raw_decode(resp.text[idx + len(marker):])
                vehicles = state.get("current_search", {}).get("results", [])
                if not vehicles:
                    break
                for v in vehicles:
                    ext_id = str(v.get("id") or "")
                    if not ext_id or ext_id in results:
                        continue

                    title = v.get("title") or f"{v.get('year', '')} {v.get('make', '')} {v.get('model', '')}".strip()
                    v_year = extract_year_from_text(str(v.get("year") or title))

                    desc = ld_descriptions.get(title, "")
                    if not _matches_watchlist_generation_and_model(title, v_year, watchlist, f"{v.get('model', '')} {v.get('trim', '')}"):
                        continue

                    price_usd, price_display = parse_price_to_usd(v.get("price"))
                    seller = v.get("seller") or {}
                    loc_str = seller.get("location") or ""
                    city = seller.get("public_city") or ""
                    state_name = seller.get("public_state") or ""
                    zip_code = str(seller.get("public_zip") or "")
                    state_code = STATE_NAME_TO_CODE.get(state_name.lower(), state_name[:2].upper() if state_name else "")

                    vdp_url = v.get("vdp_url") or ""
                    full_url = f"https://classics.autotrader.com{vdp_url}" if vdp_url.startswith("/") else vdp_url

                    photos = v.get("photos") or []
                    image_url = photos[0] if photos else ""

                    subtitle_parts = [p for p in [v.get("engine"), v.get("exterior_color"), f"{v.get('mileage'):,} mi" if isinstance(v.get("mileage"), int) else None] if p]

                    item = {
                        "id": _make_listing_id(watchlist["id"], "autotrader", ext_id),
                        "watchlist_id": watchlist["id"],
                        "source": "autotrader",
                        "external_id": ext_id,
                        "title": title,
                        "subtitle": " • ".join(subtitle_parts),
                        "year": v_year,
                        "make": v.get("make") or watchlist.get("make", "Cadillac"),
                        "model": v.get("model") or "",
                        "price_usd": price_usd,
                        "price_display": price_display,
                        "location": loc_str or f"{city}, {state_code} {zip_code}".strip(" ,"),
                        "city": city,
                        "state": state_code,
                        "zip_code": zip_code,
                        "url": full_url,
                        "image_url": image_url,
                        "description": desc[:400] if desc else " • ".join(subtitle_parts),
                        "seller_info": "Private Seller" if v.get("sale_type") == "private_seller" else "Dealer (Autotrader Classics)",
                    }
                    results[ext_id] = score_and_classify_listing(item, watchlist)
                if len(vehicles) < 15:
                    break
        except Exception as exc:
            print(f"[Autotrader] Error scraping {url}: {exc}")

    return list(results.values())


# =====================================================================
# 3. HEMMINGS SCRAPER
# =====================================================================
def scrape_hemmings(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Scrape Hemmings Classifieds using standardized taxonomy slugs and listings-search-json."""
    slugs = resolve_portal_slugs(watchlist.get("make") or "", watchlist.get("model_primary") or "")
    make_slug = slugs["make"]["hemmings"]
    model_slug = slugs["model"]["hemmings"]
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    gen_years = _sample_generation_years(y_min, y_max, max_count=3)
    primary_kw = (watchlist.get("model_primary") or "").split("/")[0].strip().lower()
    related_kws = [k.strip().lower() for k in (watchlist.get("related_keywords") or "").split(",") if k.strip()]
    aliases = _get_model_search_aliases(watchlist.get("make") or "", watchlist.get("model_primary") or "", y_min, y_max)

    urls = []
    if model_slug and model_slug not in (make_slug, "all-models"):
        urls.append(f"https://www.hemmings.com/classifieds/cars-for-sale/{make_slug}/{model_slug}?year_min={y_min}&year_max={y_max}")
        for alias in aliases[1:6]:
            urls.append(f"https://www.hemmings.com/classifieds/cars-for-sale/{make_slug}/{alias}?year_min={y_min}&year_max={y_max}")
        for yr in gen_years:
            urls.append(f"https://www.hemmings.com/classifieds/cars-for-sale/{make_slug}/{model_slug}/{yr}")
    else:
        for yr in gen_years:
            urls.append(f"https://www.hemmings.com/classifieds/cars-for-sale/{make_slug}/all-models/{yr}")
    if len(aliases) > 1:
        urls.append(f"https://www.hemmings.com/classifieds/cars-for-sale/{make_slug}/all-models?year_min={y_min}&year_max={y_max}")
    if primary_kw in ("eureka", "hearse"):
        for rkw in (related_kws or ["hearse", "ambulance"])[:2]:
            urls.append(f"https://www.hemmings.com/classifieds/cars-for-sale/{make_slug}?q={quote_plus(rkw)}&year_min={y_min}&year_max={y_max}")

    results: dict[str, dict[str, Any]] = {}
    session = _get_chrome_session()

    for url in list(dict.fromkeys(urls)):
        try:
            for page_num in (1, 2):
                page_url = url if page_num == 1 else f"{url}{'&' if '?' in url else '?'}page={page_num}"
                resp = session.get(page_url, timeout=16)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                ls_tag = soup.find("script", id="listings-search-json")
                if not ls_tag or not ls_tag.string:
                    break

                data = json.loads(ls_tag.string)
                items = data.get("results", {}).get("results", [])
                if not items:
                    break
                for it in items:
                    ext_id = str(it.get("id") or "")
                    if not ext_id or ext_id in results:
                        continue

                    title = (it.get("long_title") or it.get("title") or "").strip()
                    if not title:
                        continue

                    raw_price = it.get("price") or it.get("current_price") or it.get("current_bid")
                    price_usd, price_display = parse_price_to_usd(raw_price)

                    loc_raw = it.get("location") or ""
                    city = it.get("city") or ""
                    state = it.get("state") or ""
                    _, parsed_state, zip_code = parse_location_parts(loc_raw)
                    state_code = state if len(state) == 2 else (parsed_state or STATE_NAME_TO_CODE.get(state.lower(), ""))

                    thumb = it.get("thumbnail") or {}
                    image_url = (
                        thumb.get("xl", {}).get("16:9")
                        or thumb.get("lg", {}).get("16:9")
                        or thumb.get("md", {}).get("16:9")
                        or ""
                    )

                    full_url = it.get("url") or f"https://www.hemmings.com{it.get('relative_url', '')}"
                    year = extract_year_from_text(str(it.get("year") or title))
                    if not _matches_watchlist_generation_and_model(title, year, watchlist, str(it.get("model") or "")):
                        continue

                    seller = it.get("seller") or ("Dealer Certificado" if it.get("certified_dealer") else "Hemmings Classifieds")
                    listing_type = it.get("type") or it.get("listing_type") or ""
                    subtitle = f"Hemmings {listing_type.replace('_', ' ').title()}".strip()

                    item = {
                        "id": _make_listing_id(watchlist["id"], "hemmings", ext_id),
                        "watchlist_id": watchlist["id"],
                        "source": "hemmings",
                        "external_id": ext_id,
                        "title": title,
                        "subtitle": subtitle,
                        "year": year,
                        "make": watchlist.get("make", "Cadillac"),
                        "model": it.get("title", "").replace(str(year or ""), "").replace(watchlist.get("make", "Cadillac"), "").strip(),
                        "price_usd": price_usd,
                        "price_display": price_display,
                        "location": f"{city}, {state_code}".strip(" ,") if (city or state_code) else loc_raw,
                        "city": city,
                        "state": state_code,
                        "zip_code": zip_code or "",
                        "url": full_url,
                        "image_url": image_url,
                        "description": it.get("abstract") or f"{title} listado via {seller} no Hemmings.",
                        "seller_info": str(seller),
                    }
                    results[ext_id] = score_and_classify_listing(item, watchlist)
                if len(items) < 20:
                    break
        except Exception as exc:
            print(f"[Hemmings] Error scraping {url}: {exc}")

    return list(results.values())


# =====================================================================
# 4. EBAY MOTORS SCRAPER (NATIONWIDE & REGIONAL)
# =====================================================================
def scrape_ebay(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Scrape eBay Motors Cars & Trucks (Category 6001) Nationwide or Regional."""
    slugs = resolve_portal_slugs(watchlist.get("make") or "", watchlist.get("model_primary") or "")
    make = slugs["make"]["ebay"]
    primary_kw = slugs["model"]["ebay"]
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    gen_years = _sample_generation_years(y_min, y_max, max_count=4)
    p_min = max(1, int(watchlist.get("price_min", 1)))
    p_max = min(1_000_000, max(p_min, int(watchlist.get("price_max", 1_000_000))))
    search_scope = (watchlist.get("search_scope") or "nationwide").strip().lower()
    related_kws = [k.strip().lower() for k in (watchlist.get("related_keywords") or "").split(",") if k.strip()]
    target_zip = (watchlist.get("target_zip") or "33441").strip()

    queries = []
    if primary_kw:
        for yr in gen_years:
            queries.append(f"{yr} {make.lower()} {primary_kw.lower()}")
        if related_kws:
            queries.append(f"{gen_years[0]} {make.lower()} {primary_kw.lower()} {related_kws[0]}")
    else:
        for yr in gen_years:
            queries.append(f"{yr} {make.lower()}")
    unique_queries = list(dict.fromkeys(queries))

    geo_params = "&_fcid=1&LH_PrefLoc=1"
    if search_scope == "regional" and target_zip:
        geo_params += f"&_stpos={quote_plus(target_zip)}&_sadis=500"

    price_params = f"&_udlo={max(1, p_min)}"
    if p_max < 1_000_000:
        price_params += f"&_udhi={p_max}"

    results: dict[str, dict[str, Any]] = {}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:132.0) Gecko/20100101 Firefox/132.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    for attempt_session in range(2):
        try:
            with httpx.Client(headers=headers, follow_redirects=True, timeout=18.0) as client:
                client.get("https://www.ebay.com/")
                client.get(f"https://www.ebay.com/sch/i.html?_nkw={quote_plus(make.lower())}&_sacat=6001")

                for q in unique_queries:
                    url = (
                        f"https://www.ebay.com/sch/6001/i.html?_nkw={quote_plus(q)}"
                        f"{geo_params}{price_params}"
                    )
                    cards = []
                    for retry in range(2):
                        resp = client.get(url)
                        if resp.status_code == 200:
                            soup = BeautifulSoup(resp.text, "lxml")
                            cards = soup.select("li.s-card, li.s-item")
                            if len(cards) > 2:
                                break
                        time.sleep(0.5)

                    for card in cards:
                        title_el = card.select_one(".s-card__title, .s-item__title")
                        if not title_el:
                            continue
                        raw_title = title_el.get_text(" ", strip=True)
                        title = re.sub(r"^New Listing\s+", "", raw_title, flags=re.I)
                        title = re.sub(r"\s*Opens in a new window or tab.*$", "", title, flags=re.I).strip()
                        if not title or "shop on ebay" in title.lower():
                            continue
                        if not _title_matches_make(title, watchlist.get("make") or make):
                            continue

                        link_el = card.select_one("a[href*='/itm/']")
                        if not link_el or not link_el.has_attr("href"):
                            continue
                        href = _normalize_url(link_el["href"].split("?")[0], "https://www.ebay.com")
                        if not href:
                            continue
                        m_itm = re.search(r"/itm/(\d+)", href)
                        ext_id = m_itm.group(1) if m_itm else href
                        if ext_id in results or ext_id == "123456":
                            continue

                        price_el = card.select_one(".s-card__price, .s-item__price")
                        raw_price = price_el.get_text(" ", strip=True) if price_el else None
                        price_usd, price_display = parse_price_to_usd(raw_price)

                        if is_likely_part_or_memorabilia(title, price_usd):
                            continue

                        attrs = [
                            a.get_text(" ", strip=True)
                            for a in card.select(".s-card__attribute-row, .s-item__location, .s-item__subtitle")
                            if a.get_text(" ", strip=True)
                        ]

                        year = extract_year_from_text(title)
                        miles_str = ""
                        seller_str = "eBay Motors"
                        loc_str = "Estados Unidos (eBay Motors)"
                        sale_format = ""

                        for attr in attrs:
                            if attr.startswith("Year:"):
                                year = extract_year_from_text(attr, default=year)
                            elif attr.startswith("Miles:"):
                                miles_str = attr
                            elif "positive" in attr:
                                seller_str = attr
                            elif any(k in attr.lower() for k in ["buy it now", "best offer", "classified ad", "bids", "bid"]):
                                sale_format = attr
                            elif attr.lower().startswith("from ") or re.search(r",\s*[A-Z]{2}\b", attr):
                                loc_str = re.sub(r"^located in\s+|^from\s+", "", attr, flags=re.I).strip()

                        if not _matches_watchlist_generation_and_model(title, year, watchlist):
                            continue

                        city, state_code, zip_code = parse_location_parts(loc_str)

                        img_el = card.select_one("img")
                        image_url = ""
                        if img_el:
                            image_url = img_el.get("src") or img_el.get("data-src") or ""
                            image_url = re.sub(r"/s-l\d+\.(jpg|webp|png)", r"/s-l800.\1", image_url)

                        subtitle_parts = [p for p in [sale_format, miles_str] if p]

                        item = _normalize_listing_item(
                            {
                                "id": _make_listing_id(watchlist["id"], "ebay", ext_id),
                                "watchlist_id": watchlist["id"],
                                "source": "ebay",
                                "external_id": ext_id,
                                "title": title,
                                "subtitle": " • ".join(subtitle_parts),
                                "year": year,
                                "make": make,
                                "model": title.replace(str(year or ""), "").replace(make, "").strip(),
                                "price_usd": price_usd,
                                "price_display": price_display,
                                "location": loc_str,
                                "city": city or "",
                                "state": state_code or "",
                                "zip_code": zip_code or "",
                                "url": href,
                                "image_url": image_url,
                                "description": " | ".join(attrs[:6]),
                                "seller_info": seller_str,
                            },
                            watchlist,
                            base_domain="https://www.ebay.com",
                            seller_fallback="eBay Motors",
                        )
                        if item:
                            results[ext_id] = item

                    # Optional page 2 if page 1 had plenty of cards and results are still below 25
                    if len(cards) >= 25 and len(results) < 25:
                        try:
                            resp_p2 = client.get(f"{url}&_pgn=2")
                            if resp_p2.status_code == 200:
                                soup2 = BeautifulSoup(resp_p2.text, "lxml")
                                for card2 in soup2.select("li.s-card, li.s-item")[:30]:
                                    t_el2 = card2.select_one(".s-card__title, .s-item__title")
                                    l_el2 = card2.select_one("a[href*='/itm/']")
                                    if not t_el2 or not l_el2 or not l_el2.has_attr("href"):
                                        continue
                                    t2 = re.sub(r"^New Listing\s+", "", t_el2.get_text(" ", strip=True), flags=re.I)
                                    t2 = re.sub(r"\s*Opens in a new window or tab.*$", "", t2, flags=re.I).strip()
                                    if not t2 or not _title_matches_make(t2, watchlist.get("make") or make):
                                        continue
                                    href2 = _normalize_url(l_el2["href"].split("?")[0], "https://www.ebay.com")
                                    m2 = re.search(r"/itm/(\d+)", href2 or "")
                                    eid2 = m2.group(1) if m2 else href2
                                    if not href2 or not eid2 or eid2 in results or eid2 == "123456":
                                        continue
                                    p_el2 = card2.select_one(".s-card__price, .s-item__price")
                                    p_usd2, p_disp2 = parse_price_to_usd(p_el2.get_text(" ", strip=True) if p_el2 else None)
                                    yr2 = extract_year_from_text(t2)
                                    if is_likely_part_or_memorabilia(t2, p_usd2) or not _matches_watchlist_generation_and_model(t2, yr2, watchlist):
                                        continue
                                    item2 = _normalize_listing_item(
                                        {
                                            "id": _make_listing_id(watchlist["id"], "ebay", eid2),
                                            "watchlist_id": watchlist["id"],
                                            "source": "ebay",
                                            "external_id": eid2,
                                            "title": t2,
                                            "subtitle": "eBay Motors",
                                            "year": yr2,
                                            "make": make,
                                            "model": watchlist.get("model_primary") or "",
                                            "price_usd": p_usd2,
                                            "price_display": p_disp2,
                                            "location": "Estados Unidos (eBay Motors)",
                                            "url": href2,
                                            "image_url": "",
                                            "seller_info": "eBay Motors",
                                        },
                                        watchlist,
                                        base_domain="https://www.ebay.com",
                                        seller_fallback="eBay Motors",
                                    )
                                    if item2:
                                        results[eid2] = item2
                        except Exception:
                            pass

                    time.sleep(0.3)
            if results:
                break
        except Exception as exc:
            print(f"[eBay] Session error: {exc}")

    return list(results.values())


# =====================================================================
# 5. MULTI-STRATEGY ENGINE FOR PORTALS & US AUCTION HOUSES
# =====================================================================
def _extract_json_vehicle_nodes(node: Any, make_low: str, out: list[dict[str, Any]], depth: int = 0) -> None:
    """Recursively scan Next.js / Hydration JSON payloads for vehicle/auction lot objects."""
    if depth > 7 or len(out) >= 40:
        return
    if isinstance(node, list):
        for elem in node[:60]:
            _extract_json_vehicle_nodes(elem, make_low, out, depth + 1)
    elif isinstance(node, dict):
        title_val = str(
            node.get("title")
            or node.get("name")
            or node.get("lotTitle")
            or node.get("heading")
            or node.get("vehicleTitle")
            or node.get("ld")
            or ""
        ).strip()
        url_val = str(
            node.get("url")
            or node.get("href")
            or node.get("slug")
            or node.get("permalink")
            or node.get("vdpUrl")
            or node.get("lotUrl")
            or ""
        ).strip()
        lot_num = str(node.get("lotNumber") or node.get("ln") or node.get("id") or node.get("stockNumber") or "").strip()

        if title_val and _title_matches_make(title_val, make_low) and (url_val or lot_num):
            out.append(node)
            return

        for val in node.values():
            if isinstance(val, (dict, list)):
                _extract_json_vehicle_nodes(val, make_low, out, depth + 1)


def _scrape_generic_portal(
    watchlist: dict[str, Any],
    source_key: str,
    seller_label: str,
    search_urls: list[str],
    base_domain: str,
    link_pattern: str,
    is_auction: bool = False,
) -> list[dict[str, Any]]:
    """Generic multi-strategy scraper (JSON-LD + NextData/Hydration + HTML cards) for US portals & auction houses."""
    make = (watchlist.get("make") or "").strip()
    primary_kw = (watchlist.get("model_primary") or "").strip()
    if not make:
        return []
    make_low = make.lower()

    results: dict[str, dict[str, Any]] = {}
    session = _get_chrome_session()

    for url in search_urls:
        try:
            resp = session.get(url, timeout=12)
            if resp.status_code != 200:
                continue
            html = resp.text
            soup = BeautifulSoup(html, "lxml")

            # Strategy 1: JSON-LD Vehicle / Product / Offer items
            for script in soup.select("script[type='application/ld+json']"):
                raw = (script.string or "").strip()
                if not raw:
                    continue
                try:
                    data = json.loads(raw)
                except Exception:
                    continue

                candidates = []
                if isinstance(data, list):
                    candidates.extend(data)
                elif isinstance(data, dict):
                    if "itemListElement" in data and isinstance(data["itemListElement"], list):
                        for el in data["itemListElement"]:
                            if isinstance(el, dict):
                                candidates.append(el.get("item") or el)
                    else:
                        candidates.append(data)

                for obj in candidates:
                    if not isinstance(obj, dict):
                        continue
                    title = (obj.get("name") or obj.get("headline") or "").strip()
                    if not title or not _title_matches_make(title, make_low):
                        continue
                    item_url = _normalize_url(obj.get("url") or "", base_domain=base_domain)
                    if not item_url:
                        continue
                    ext_id = re.sub(r"[^a-zA-Z0-9_-]", "", item_url.rstrip("/").split("/")[-1] or item_url[-24:])[:40]
                    if not ext_id or ext_id in results:
                        continue

                    offers = obj.get("offers") if isinstance(obj.get("offers"), dict) else {}
                    raw_price = offers.get("price") or offers.get("highPrice") or offers.get("lowPrice") or obj.get("price")
                    price_usd, price_display = parse_price_to_usd(str(raw_price) if raw_price else None)
                    if is_auction and price_usd is None:
                        price_display = "🔨 Leilão / Sob consulta"
                    if is_likely_part_or_memorabilia(title, price_usd, is_auction_portal=is_auction):
                        continue

                    img = obj.get("image")
                    if isinstance(img, list) and img:
                        first_img = img[0]
                        image_url = str(first_img.get("url") if isinstance(first_img, dict) else first_img)
                    elif isinstance(img, dict):
                        image_url = str(img.get("url") or "")
                    elif isinstance(img, str):
                        image_url = img
                    else:
                        image_url = ""

                    area = offers.get("availableAtOrFrom") or obj.get("availableAtOrFrom") or obj.get("areaServed") or ""
                    loc_str = ""
                    if isinstance(area, dict):
                        addr = area.get("address") if isinstance(area.get("address"), dict) else area
                        loc_str = ", ".join(p for p in [addr.get("addressLocality"), addr.get("addressRegion")] if p)
                    elif isinstance(area, str):
                        loc_str = area
                    city, state_code, zc = parse_location_parts(loc_str)

                    year = extract_year_from_text(str(obj.get("modelDate") or title))
                    if not _matches_watchlist_generation_and_model(title, year, watchlist, str(obj.get("model") or "")):
                        continue
                    norm_item = _normalize_listing_item(
                        {
                            "id": _make_listing_id(watchlist["id"], source_key, ext_id),
                            "watchlist_id": watchlist["id"],
                            "source": source_key,
                            "external_id": ext_id,
                            "title": title,
                            "subtitle": f"🔨 {seller_label}" if is_auction else seller_label,
                            "year": year,
                            "make": make,
                            "model": primary_kw or title[:60],
                            "price_usd": price_usd,
                            "price_display": price_display,
                            "location": loc_str or f"Estados Unidos ({seller_label})",
                            "city": city or "",
                            "state": state_code or "",
                            "zip_code": zc or "",
                            "url": item_url,
                            "image_url": image_url,
                            "description": str(obj.get("description") or title)[:300],
                            "seller_info": seller_label,
                        },
                        watchlist,
                        base_domain=base_domain,
                        seller_fallback=seller_label,
                        is_auction=is_auction,
                    )
                    if norm_item:
                        results[ext_id] = norm_item

            # Strategy 2: Next.js __NEXT_DATA__ & Hydration JSON lot objects
            next_script = soup.find("script", id="__NEXT_DATA__")
            if next_script and next_script.string:
                try:
                    next_json = json.loads(next_script.string)
                    lot_nodes: list[dict[str, Any]] = []
                    _extract_json_vehicle_nodes(next_json, make_low, lot_nodes)
                    for lot in lot_nodes:
                        title = str(
                            lot.get("title") or lot.get("name") or lot.get("lotTitle") or lot.get("heading") or lot.get("ld") or ""
                        ).strip()
                        if not title or not _title_matches_make(title, make_low):
                            continue
                        raw_u = str(lot.get("url") or lot.get("href") or lot.get("slug") or lot.get("permalink") or "").strip()
                        lot_id = str(lot.get("id") or lot.get("lotNumber") or lot.get("ln") or "").strip()
                        if not raw_u and lot_id and source_key == "copart":
                            raw_u = f"https://www.copart.com/lot/{lot_id}"
                        full_url = _normalize_url(raw_u, base_domain=base_domain)
                        if not full_url:
                            continue

                        ext_id = re.sub(r"[^a-zA-Z0-9_-]", "", lot_id or full_url.rstrip("/").split("/")[-1])[:40]
                        if not ext_id or ext_id in results:
                            continue

                        raw_price = (
                            lot.get("currentBid")
                            or lot.get("highBid")
                            or lot.get("price")
                            or lot.get("buyItNowPrice")
                            or lot.get("hammerPrice")
                            or lot.get("estimateLow")
                            or lot.get("hb")
                        )
                        price_usd, price_display = parse_price_to_usd(raw_price)
                        if is_auction and price_usd:
                            price_display = f"${price_usd:,} (Lance/Leilão)"
                        elif is_auction:
                            price_display = "🔨 Leilão / Sob consulta"

                        if is_likely_part_or_memorabilia(title, price_usd, is_auction_portal=is_auction):
                            continue

                        img_raw = lot.get("image") or lot.get("imageUrl") or lot.get("thumbnail") or lot.get("heroImage") or lot.get("tims") or ""
                        if isinstance(img_raw, dict):
                            image_url = str(img_raw.get("url") or img_raw.get("src") or "")
                        elif isinstance(img_raw, list) and img_raw:
                            image_url = str(img_raw[0].get("url") if isinstance(img_raw[0], dict) else img_raw[0])
                        else:
                            image_url = str(img_raw or "")

                        loc_raw = str(lot.get("location") or lot.get("auctionLocation") or lot.get("yn") or "").strip()
                        city, state_code, zc = parse_location_parts(loc_raw)
                        loc_display = loc_raw or f"Estados Unidos ({seller_label})"

                        year = extract_year_from_text(str(lot.get("year") or title))
                        if not _matches_watchlist_generation_and_model(title, year, watchlist, str(lot.get("model") or "")):
                            continue
                        norm_item = _normalize_listing_item(
                            {
                                "id": _make_listing_id(watchlist["id"], source_key, ext_id),
                                "watchlist_id": watchlist["id"],
                                "source": source_key,
                                "external_id": ext_id,
                                "title": title,
                                "subtitle": f"🔨 {seller_label}" if is_auction else seller_label,
                                "year": year,
                                "make": make,
                                "model": primary_kw or title[:60],
                                "price_usd": price_usd,
                                "price_display": price_display,
                                "location": loc_display,
                                "city": city or "",
                                "state": state_code or "",
                                "zip_code": zc or "",
                                "url": full_url,
                                "image_url": image_url,
                                "description": str(lot.get("description") or lot.get("subtitle") or title)[:280],
                                "seller_info": seller_label,
                            },
                            watchlist,
                            base_domain=base_domain,
                            seller_fallback=seller_label,
                            is_auction=is_auction,
                        )
                        if norm_item:
                            results[ext_id] = norm_item
                except Exception:
                    pass

            # Strategy 3: HTML Anchor/Card scanning
            for a_el in soup.select("a[href]"):
                href = (a_el.get("href") or "").strip()
                if not href or not re.search(link_pattern, href, re.I):
                    continue
                full_url = _normalize_url(href, base_domain=base_domain)
                if not full_url:
                    continue
                card = a_el.find_parent(["article", "div", "li"]) or a_el
                card_text = card.get_text(" ", strip=True)
                title_el = card.select_one("h2, h3, h4, .title, .listing-title, [class*='title']")
                title = title_el.get_text(" ", strip=True) if title_el else a_el.get_text(" ", strip=True)
                if not title or len(title) < 8 or not _title_matches_make(title, make_low):
                    continue

                ext_id = re.sub(r"[^a-zA-Z0-9_-]", "", full_url.rstrip("/").split("/")[-1])[:40]
                if not ext_id or ext_id in results:
                    continue

                m_price = re.search(r"\$\s?(\d{1,3}(?:,\d{3})+|\d{3,7})", card_text)
                price_usd, price_display = parse_price_to_usd(m_price.group(0) if m_price else None)
                if is_auction and price_usd:
                    price_display = f"${price_usd:,} (Leilão)"
                elif is_auction and price_usd is None:
                    price_display = "🔨 Leilão / Sob consulta"

                if is_likely_part_or_memorabilia(title, price_usd, is_auction_portal=is_auction):
                    continue

                img_el = card.select_one("img")
                image_url = ""
                if img_el:
                    image_url = img_el.get("src") or img_el.get("data-src") or ""

                m_loc = re.search(r"([A-Z][a-zA-Z\s\.]+,\s*[A-Z]{2})\b", card_text)
                loc_str = m_loc.group(1).strip() if m_loc else f"Estados Unidos ({seller_label})"
                city, state_code, zc = parse_location_parts(loc_str)

                year = extract_year_from_text(title)
                if not _matches_watchlist_generation_and_model(title, year, watchlist):
                    continue
                norm_item = _normalize_listing_item(
                    {
                        "id": _make_listing_id(watchlist["id"], source_key, ext_id),
                        "watchlist_id": watchlist["id"],
                        "source": source_key,
                        "external_id": ext_id,
                        "title": title,
                        "subtitle": f"🔨 {seller_label}" if is_auction else seller_label,
                        "year": year,
                        "make": make,
                        "model": primary_kw or title[:60],
                        "price_usd": price_usd,
                        "price_display": price_display,
                        "location": loc_str,
                        "city": city or "",
                        "state": state_code or "",
                        "zip_code": zc or "",
                        "url": full_url,
                        "image_url": image_url,
                        "description": card_text[:280],
                        "seller_info": seller_label,
                    },
                    watchlist,
                    base_domain=base_domain,
                    seller_fallback=seller_label,
                    is_auction=is_auction,
                )
                if norm_item:
                    results[ext_id] = norm_item
        except Exception as exc:
            print(f"[{source_key.upper()}] Error: {exc}")

    return list(results.values())


# =====================================================================
# 6. EXISTING PORTALS (NATIONWIDE & REGIONAL AWARE)
# =====================================================================
def scrape_bringatrailer(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Scrape Bring a Trailer live auctions using auctionsCurrentInitialData JSON + category fallback."""
    slugs = resolve_portal_slugs(watchlist.get("make") or "", watchlist.get("model_primary") or "")
    make_slug = slugs["make"]["bringatrailer"]
    model_slug = slugs["model"]["bringatrailer"]
    make_ref = (watchlist.get("make") or make_slug).strip()
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    aliases = _get_model_search_aliases(make_ref, watchlist.get("model_primary") or "", y_min, y_max)

    ref_lat, ref_lon = resolve_reference_coords(
        city=watchlist.get("target_city"),
        state=watchlist.get("target_state"),
        zip_code=watchlist.get("target_zip"),
        fallback_lat=float(watchlist.get("target_lat") or DEERFIELD_BEACH_LAT),
        fallback_lon=float(watchlist.get("target_lon") or DEERFIELD_BEACH_LON),
    )

    urls = ["https://bringatrailer.com/auctions/"]
    if make_slug and model_slug:
        urls.append(f"https://bringatrailer.com/{make_slug}/{model_slug}/")
    for alias in aliases[1:3]:
        urls.append(f"https://bringatrailer.com/{make_slug}/{alias}/")

    results: dict[str, dict[str, Any]] = {}
    session = _get_chrome_session()
    decoder = json.JSONDecoder()

    for url in list(dict.fromkeys(urls)):
        try:
            resp = session.get(url, timeout=14)
            if resp.status_code != 200 or not resp.text:
                continue

            found_json = False
            for marker in ("var auctionsCurrentInitialData =", "var auctionsCompletedInitialData ="):
                idx = resp.text.find(marker)
                if idx == -1:
                    continue
                sub = resp.text[resp.text.find("=", idx) + 1:].lstrip()
                try:
                    data, _ = decoder.raw_decode(sub)
                except Exception:
                    continue
                items = data.get("items") or []
                if not items:
                    continue
                found_json = True
                for it in items:
                    # Only include currently active auctions (skip historical sold results)
                    if it.get("active") is False:
                        continue
                    cc = str(it.get("country_code") or "US").upper()
                    if cc not in ("US", "USA", ""):
                        continue

                    title = str(it.get("title") or "").strip()
                    if not title or not _title_matches_make(title, make_ref):
                        continue

                    year = extract_year_from_text(str(it.get("year") or title))
                    if not _matches_watchlist_generation_and_model(title, year, watchlist, str(it.get("excerpt") or "")):
                        continue

                    ext_id = str(it.get("id") or "")
                    full_url = _normalize_url(str(it.get("url") or ""), base_domain="https://bringatrailer.com")
                    if not full_url:
                        continue
                    if not ext_id:
                        ext_id = re.sub(r"[^a-zA-Z0-9_-]", "", full_url.rstrip("/").split("/")[-1])[:40]
                    if not ext_id or ext_id in results:
                        continue

                    raw_bid = it.get("current_bid") or it.get("current_bid_formatted")
                    price_usd, price_display = parse_price_to_usd(raw_bid)
                    if price_usd:
                        price_display = f"${price_usd:,} (Lance/Leilão)"
                    else:
                        price_display = "🔨 Leilão Ao Vivo"

                    if is_likely_part_or_memorabilia(title, price_usd, is_auction_portal=True):
                        continue

                    dist_miles = None
                    try:
                        if it.get("lat") is not None and it.get("lon") is not None:
                            dist_miles = _haversine_miles(float(it["lat"]), float(it["lon"]), ref_lat, ref_lon)
                    except Exception:
                        dist_miles = None

                    loc_str = str(it.get("country") or "").strip()
                    if not loc_str or loc_str.lower() == "united states":
                        loc_str = "Estados Unidos (BaT Live Auction)"

                    norm_item = _normalize_listing_item(
                        {
                            "id": _make_listing_id(watchlist["id"], "bringatrailer", ext_id),
                            "watchlist_id": watchlist["id"],
                            "source": "bringatrailer",
                            "external_id": ext_id,
                            "title": title,
                            "subtitle": "🔨 Bring a Trailer (Ao Vivo)",
                            "year": year,
                            "make": watchlist.get("make", make_ref),
                            "model": watchlist.get("model_primary", model_slug),
                            "price_usd": price_usd,
                            "price_display": price_display,
                            "location": loc_str,
                            "state": "",
                            "distance_miles": dist_miles,
                            "url": full_url,
                            "image_url": str(it.get("thumbnail_url") or ""),
                            "description": str(it.get("excerpt") or title)[:300],
                            "seller_info": "Bring a Trailer (BaT)",
                        },
                        watchlist,
                        base_domain="https://bringatrailer.com",
                        seller_fallback="Bring a Trailer (BaT)",
                        is_auction=True,
                    )
                    if norm_item:
                        results[ext_id] = norm_item
            # Once the live /auctions/ catalog JSON succeeds, no need to re-parse historical category pages
            if found_json and url == "https://bringatrailer.com/auctions/":
                break
        except Exception as exc:
            print(f"[BaT] Error scraping {url}: {exc}")

    return list(results.values())


def _clean_us_model_query(watchlist: dict[str, Any], portal_id: str) -> tuple[str, str]:
    """Return (make_query, model_query) resolved via taxonomy without slash-aliases."""
    slugs = resolve_portal_slugs(watchlist.get("make") or "", watchlist.get("model_primary") or "")
    mk = slugs["make"].get(portal_id) or (watchlist.get("make") or "").strip()
    md = slugs["model"].get(portal_id) or (watchlist.get("model_primary") or "").split("/")[0].strip()
    if "/" in md:
        md = md.split("/")[0].strip()
    return mk, md


def scrape_classiccom(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "classiccom")
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    aliases = _get_model_search_aliases(watchlist.get("make") or make, watchlist.get("model_primary") or model, y_min, y_max)
    q_broad = quote_plus(f"{make} {model}".strip())
    q_yr = quote_plus(f"{y_min} {make} {model}".strip())
    urls = [
        f"https://www.classic.com/search?q={q_broad}&for_sale=true",
        f"https://www.classic.com/search?q={q_yr}&for_sale=true",
    ]
    for alias in aliases[1:5]:
        urls.append(f"https://www.classic.com/search?q={quote_plus(f'{make} {alias}'.strip())}&for_sale=true")
    if y_max != y_min:
        urls.append(f"https://www.classic.com/search?q={quote_plus(f'{y_max} {make} {model}'.strip())}&for_sale=true")
    return _scrape_generic_portal(
        watchlist,
        source_key="classiccom",
        seller_label="Classic.com Market",
        search_urls=list(dict.fromkeys(urls)),
        base_domain="https://www.classic.com",
        link_pattern=r"/veh/",
    )


def scrape_carscom(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "carscom")
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", 1970))
    p_min = max(1, int(watchlist.get("price_min", 1)))
    p_max = min(1_000_000, max(p_min, int(watchlist.get("price_max", 1_000_000))))
    search_scope = (watchlist.get("search_scope") or "nationwide").strip().lower()
    target_zip = (watchlist.get("target_zip") or "33441").strip()
    q = quote_plus(f"{make} {model}".strip())
    dist_qs = f"maximum_distance=500&zip={quote_plus(target_zip)}" if search_scope == "regional" else "maximum_distance=all"
    price_qs = f"&list_price_min={p_min}" + (f"&list_price_max={p_max}" if p_max < 1_000_000 else "")
    return _scrape_generic_portal(
        watchlist,
        source_key="carscom",
        seller_label="Cars.com Nationwide",
        search_urls=[
            f"https://www.cars.com/shopping/results/?keyword={q}&year_min={y_min}&year_max={y_max}&{dist_qs}{price_qs}"
        ],
        base_domain="https://www.cars.com",
        link_pattern=r"/vehicledetail/",
    )


def scrape_cargurus(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "cargurus")
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", 1970))
    p_min = max(1, int(watchlist.get("price_min", 1)))
    p_max = min(1_000_000, max(p_min, int(watchlist.get("price_max", 1_000_000))))
    search_scope = (watchlist.get("search_scope") or "nationwide").strip().lower()
    target_zip = (watchlist.get("target_zip") or "33441").strip()
    dist_qs = f"zip={quote_plus(target_zip)}&distance=500" if search_scope == "regional" else "distance=50000"
    q = quote_plus(f"{make} {model}".strip())
    price_qs = f"&minPrice={p_min}" + (f"&maxPrice={p_max}" if p_max < 1_000_000 else "")
    return _scrape_generic_portal(
        watchlist,
        source_key="cargurus",
        seller_label="CarGurus Nationwide",
        search_urls=[
            f"https://www.cargurus.com/Cars/inventorylisting/viewDetailsFilterViewInventoryListing.action?{dist_qs}&startYear={y_min}&endYear={y_max}{price_qs}&searchText={q}"
        ],
        base_domain="https://www.cargurus.com",
        link_pattern=r"listing=\d+|/Cars/link/",
    )


def scrape_streetside(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "streetside")
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    aliases = _get_model_search_aliases(watchlist.get("make") or make, watchlist.get("model_primary") or model, y_min, y_max)
    urls = [f"https://www.streetsideclassics.com/vehicles?q={quote_plus(f'{make} {model}'.strip())}"]
    for alias in aliases[1:4]:
        urls.append(f"https://www.streetsideclassics.com/vehicles?q={quote_plus(f'{make} {alias}'.strip())}")
    return _scrape_generic_portal(
        watchlist,
        source_key="streetside",
        seller_label="Streetside Classics USA",
        search_urls=list(dict.fromkeys(urls)),
        base_domain="https://www.streetsideclassics.com",
        link_pattern=r"/vehicles/\d+",
    )


def scrape_carsandbids(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "carsandbids")
    q = quote_plus(f"{make} {model}".strip())
    return _scrape_generic_portal(
        watchlist,
        source_key="carsandbids",
        seller_label="Cars & Bids Auction",
        search_urls=[f"https://carsandbids.com/search?q={q}"],
        base_domain="https://carsandbids.com",
        link_pattern=r"/auctions/",
        is_auction=True,
    )


# =====================================================================
# 7. PREMIER US AUCTION SITES (MECUM, BARRETT-JACKSON, RM SOTHEBY'S,
#    BONHAMS, HAGERTY MARKETPLACE, PCARMARKET, COPART, IAAI)
# =====================================================================
def scrape_mecum(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "mecum")
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    q_broad = quote_plus(f"{make} {model}".strip())
    urls = [
        f"https://www.mecum.com/lots/?configure%5Bfilters%5D=taxonomies.run_type%3ACars&q={q_broad}",
        f"https://www.mecum.com/?s={q_broad}&post_type=lot",
    ]
    for yr in _sample_generation_years(y_min, y_max, max_count=2):
        q_yr = quote_plus(f"{yr} {make} {model}".strip())
        urls.append(f"https://www.mecum.com/lots/?configure%5Bfilters%5D=taxonomies.run_type%3ACars&q={q_yr}")
    return _scrape_generic_portal(
        watchlist,
        source_key="mecum",
        seller_label="Mecum Auctions",
        search_urls=list(dict.fromkeys(urls)),
        base_domain="https://www.mecum.com",
        link_pattern=r"/lots/\d+|mecum\.com/lots/[a-z0-9-]+",
        is_auction=True,
    )


def scrape_barrettjackson(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "barrettjackson")
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    q_broad = quote_plus(f"{make} {model}".strip())
    urls = [
        f"https://www.barrett-jackson.com/search?q={q_broad}",
        f"https://www.barrett-jackson.com/Events/Home/Docket?search={q_broad}",
    ]
    for yr in _sample_generation_years(y_min, y_max, max_count=2):
        urls.append(f"https://www.barrett-jackson.com/search?q={quote_plus(f'{yr} {make} {model}'.strip())}")
    return _scrape_generic_portal(
        watchlist,
        source_key="barrettjackson",
        seller_label="Barrett-Jackson Auctions",
        search_urls=list(dict.fromkeys(urls)),
        base_domain="https://www.barrett-jackson.com",
        link_pattern=r"/Archive/Event/Item/|/Events/.*/Docket/|/docket/details/",
        is_auction=True,
    )


def scrape_rmsothebys(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "rmsothebys")
    y_min = int(watchlist.get("year_min", 1960))
    q_broad = quote_plus(f"{make} {model}".strip())
    q_yr = quote_plus(f"{y_min} {make} {model}".strip())
    return _scrape_generic_portal(
        watchlist,
        source_key="rmsothebys",
        seller_label="RM Sotheby's Auctions",
        search_urls=[
            f"https://rmsothebys.com/en/search?q={q_broad}&category=Cars",
            f"https://rmsothebys.com/en/search?q={q_yr}&category=Cars",
        ],
        base_domain="https://rmsothebys.com",
        link_pattern=r"/auctions/[a-z0-9-]+/[a-z0-9-]+/|/lots/",
        is_auction=True,
    )


def scrape_bonhams(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "bonhams")
    y_min = int(watchlist.get("year_min", 1960))
    q_broad = quote_plus(f"{make} {model}".strip())
    q_yr = quote_plus(f"{y_min} {make} {model}".strip())
    return _scrape_generic_portal(
        watchlist,
        source_key="bonhams",
        seller_label="Bonhams Cars Auctions",
        search_urls=[
            f"https://www.bonhams.com/search/?q={q_broad}",
            f"https://cars.bonhams.com/auctions/",
            f"https://www.bonhams.com/search/?q={q_yr}",
        ],
        base_domain="https://cars.bonhams.com",
        link_pattern=r"bonhams\.com/auction/|/lot/\d+|/auctions/",
        is_auction=True,
    )


def scrape_hagerty(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Scrape Hagerty Marketplace live auctions & classifieds via Next.js __APOLLO_STATE__ JSON."""
    make, model = _clean_us_model_query(watchlist, "hagerty")
    make_ref = (watchlist.get("make") or make).strip()
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    q_broad = quote_plus(f"{make} {model}".strip())
    search_urls = [
        f"https://www.hagerty.com/marketplace/search?search={q_broad}&forSale=true",
        f"https://www.hagerty.com/marketplace/search?q={q_broad}&yearFrom={y_min}&yearTo={y_max}",
    ]

    results: dict[str, dict[str, Any]] = {}
    session = _get_chrome_session()
    parsed_apollo = False

    for url in search_urls:
        try:
            resp = session.get(url, timeout=14)
            if resp.status_code != 200 or not resp.text:
                continue
            soup = BeautifulSoup(resp.text, "lxml")
            nd = soup.find("script", id="__NEXT_DATA__")
            if not nd or not nd.string:
                continue
            apollo = json.loads(nd.string).get("props", {}).get("pageProps", {}).get("__APOLLO_STATE__", {})
            if not isinstance(apollo, dict):
                continue

            for _, node in apollo.items():
                if not isinstance(node, dict):
                    continue
                tn = str(node.get("__typename") or "")
                if tn not in ("AuctionVehicleSearchNode", "ClassifiedVehicleSearchNode", "ListingVehicleSearchNode"):
                    continue
                parsed_apollo = True

                title = str(node.get("auctionTitle") or node.get("title") or "").strip()
                n_make = str(node.get("make") or "").strip()
                n_model = str(node.get("model") or "").strip()
                n_year = extract_year_from_text(str(node.get("year") or title))
                if not title:
                    title = f"{n_year or ''} {n_make} {n_model}".strip()
                if not title or not _title_matches_make(f"{title} {n_make}", make_ref):
                    continue
                if not _matches_watchlist_generation_and_model(title, n_year, watchlist, f"{n_model} {node.get('trim') or ''}"):
                    continue

                ext_id = str(node.get("id") or "")
                slug_val = str(node.get("slug") or ext_id).strip("/")
                raw_u = str(node.get("url") or "").strip()
                if not raw_u:
                    kind = "classified" if "Classified" in tn else "auction"
                    raw_u = f"https://www.hagerty.com/marketplace/{kind}/{slug_val}"
                full_url = _normalize_url(raw_u, base_domain="https://www.hagerty.com")
                if not full_url or not ext_id or ext_id in results:
                    continue

                bid_obj = node.get("currentHighestBid") or node.get("price") or node.get("askingPrice") or {}
                raw_price = bid_obj.get("amount") if isinstance(bid_obj, dict) else bid_obj
                price_usd, price_display = parse_price_to_usd(raw_price)
                if "Auction" in tn:
                    price_display = f"${price_usd:,} (Lance/Leilão)" if price_usd else "🔨 Leilão Hagerty"

                if is_likely_part_or_memorabilia(title, price_usd, is_auction_portal=True):
                    continue

                loc_obj = node.get("location") if isinstance(node.get("location"), dict) else {}
                city = str(loc_obj.get("city") or "").strip()
                state_raw = str(loc_obj.get("state") or "").strip()
                state_code = STATE_NAME_TO_CODE.get(state_raw.lower(), state_raw[:2].upper() if len(state_raw) == 2 else "")
                loc_str = f"{city}, {state_code}".strip(" ,") if (city or state_code) else "Estados Unidos (Hagerty)"

                photo_obj = node.get("mainPhoto") if isinstance(node.get("mainPhoto"), dict) else {}
                img_url = str(photo_obj.get("url") or "").strip()

                norm_item = _normalize_listing_item(
                    {
                        "id": _make_listing_id(watchlist["id"], "hagerty", ext_id),
                        "watchlist_id": watchlist["id"],
                        "source": "hagerty",
                        "external_id": ext_id,
                        "title": title,
                        "subtitle": "🔨 Hagerty Marketplace",
                        "year": n_year,
                        "make": n_make or make_ref,
                        "model": n_model or model,
                        "price_usd": price_usd,
                        "price_display": price_display,
                        "location": loc_str,
                        "city": city,
                        "state": state_code,
                        "url": full_url,
                        "image_url": img_url,
                        "description": title,
                        "seller_info": "Hagerty Marketplace Auctions",
                    },
                    watchlist,
                    base_domain="https://www.hagerty.com",
                    seller_fallback="Hagerty Marketplace Auctions",
                    is_auction=True,
                )
                if norm_item:
                    results[ext_id] = norm_item
            if parsed_apollo:
                break
        except Exception as exc:
            print(f"[Hagerty] Error parsing {url}: {exc}")

    return list(results.values())


def scrape_pcarmarket(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "pcarmarket")
    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", y_min))
    aliases = _get_model_search_aliases(watchlist.get("make") or make, watchlist.get("model_primary") or model, y_min, y_max)
    urls = [f"https://www.pcarmarket.com/?s={quote_plus(f'{make} {model}'.strip())}"]
    for alias in aliases[1:3]:
        urls.append(f"https://www.pcarmarket.com/?s={quote_plus(f'{make} {alias}'.strip())}")
    urls.append("https://www.pcarmarket.com/auction/")
    return _scrape_generic_portal(
        watchlist,
        source_key="pcarmarket",
        seller_label="PCarMarket Auctions",
        search_urls=list(dict.fromkeys(urls)),
        base_domain="https://www.pcarmarket.com",
        link_pattern=r"pcarmarket\.com/auction/(?!search)[a-z0-9-]+|/auction/[a-z0-9-]+",
        is_auction=True,
    )


def scrape_copart(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "copart")
    make_slug = resolve_portal_slugs(make, model)["make"]["hemmings"]
    y_min = int(watchlist.get("year_min", 1960))
    q_broad = quote_plus(f"{make} {model}".strip())
    q_yr = quote_plus(f"{y_min} {make} {model}".strip())
    return _scrape_generic_portal(
        watchlist,
        source_key="copart",
        seller_label="Copart Auto Auctions",
        search_urls=[
            f"https://www.copart.com/lotSearchResults?free=true&query={q_broad}",
            f"https://www.copart.com/lotSearchResults?free=true&query={q_yr}",
            f"https://www.copart.com/popular/make/{make_slug}",
        ],
        base_domain="https://www.copart.com",
        link_pattern=r"/lot/\d+",
        is_auction=True,
    )


def scrape_iaai(watchlist: dict[str, Any]) -> list[dict[str, Any]]:
    make, model = _clean_us_model_query(watchlist, "iaai")
    y_min = int(watchlist.get("year_min", 1960))
    q_broad = quote_plus(f"{make} {model}".strip())
    q_yr = quote_plus(f"{y_min} {make} {model}".strip())
    return _scrape_generic_portal(
        watchlist,
        source_key="iaai",
        seller_label="IAAI Auto Auctions",
        search_urls=[
            f"https://www.iaai.com/Search?Keyword={q_broad}",
            f"https://www.iaai.com/Search?Keyword={q_yr}",
        ],
        base_domain="https://www.iaai.com",
        link_pattern=r"/VehicleDetail/\d+|/vehicledetails/\d+",
        is_auction=True,
    )


LEGACY_4_SOURCES = "ebay,autotrader,classiccars,hemmings"
LEGACY_10_SOURCES = "ebay,autotrader,classiccars,hemmings,bringatrailer,classiccom,carscom,cargurus,streetside,carsandbids"
ALL_DEFAULT_SOURCES = ",".join(ALL_PORTAL_IDS)


def run_watchlist_scan(watchlist: dict[str, Any]) -> dict[str, Any]:
    """Run all 18 enabled US classified & auction portal scrapers concurrently with dedup and per-portal diagnostics."""
    raw_sources = (watchlist.get("sources") or ALL_DEFAULT_SOURCES).strip()
    if raw_sources in (LEGACY_4_SOURCES, LEGACY_10_SOURCES):
        raw_sources = ALL_DEFAULT_SOURCES
    enabled = [
        s.strip().lower()
        for s in raw_sources.split(",")
        if s.strip()
    ]

    scrapers = {
        "classiccars": scrape_classiccars,
        "autotrader": scrape_autotrader,
        "hemmings": scrape_hemmings,
        "ebay": scrape_ebay,
        "bringatrailer": scrape_bringatrailer,
        "classiccom": scrape_classiccom,
        "carscom": scrape_carscom,
        "cargurus": scrape_cargurus,
        "streetside": scrape_streetside,
        "carsandbids": scrape_carsandbids,
        "mecum": scrape_mecum,
        "barrettjackson": scrape_barrettjackson,
        "rmsothebys": scrape_rmsothebys,
        "bonhams": scrape_bonhams,
        "hagerty": scrape_hagerty,
        "pcarmarket": scrape_pcarmarket,
        "copart": scrape_copart,
        "iaai": scrape_iaai,
    }

    raw_all_items: list[dict[str, Any]] = []
    source_stats: dict[str, int] = {}
    source_diagnostics: dict[str, dict[str, Any]] = {}

    y_min = int(watchlist.get("year_min", 1960))
    y_max = int(watchlist.get("year_max", 1960))
    primary_kw = (watchlist.get("model_primary") or "").strip().lower()
    broad_model = primary_kw in ("", "all", "todos", "qualquer", "*")

    def _run_single_portal(src_name: str) -> tuple[str, list[dict[str, Any]], float, str]:
        fn = scrapers[src_name]
        t0 = time.time()
        err_msg = ""
        try:
            raw_items = fn(watchlist)
            status = "ok" if raw_items else "empty"
        except Exception as exc:
            err_msg = str(exc)
            print(f"[Hunter] {src_name.upper()} failed: {exc}")
            raw_items = []
            status = "error"

        filtered_items = []
        for it in raw_items:
            yr = it.get("year")
            tier = it.get("match_tier")
            in_gen = yr is not None and y_min <= int(yr) <= y_max
            if not in_gen:
                continue
            if tier in ("exact_target", "coachbuilt", "year_make_budget") or broad_model:
                filtered_items.append(it)
        return src_name, filtered_items, round(time.time() - t0, 2), err_msg or status

    valid_sources = [src for src in enabled if src in scrapers]
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_run_single_portal, src): src for src in valid_sources}
        for fut in as_completed(futures):
            src_name, filtered_items, elapsed, diag_status = fut.result()
            dedup_portal = _deduplicate_listings(filtered_items)
            source_stats[src_name] = len(dedup_portal)
            source_diagnostics[src_name] = {
                "count": len(dedup_portal),
                "elapsed_s": elapsed,
                "status": "ok" if dedup_portal else diag_status,
            }
            print(f"[Hunter] {src_name.upper()}: {len(dedup_portal)} vehicles found in {elapsed}s")
            raw_all_items.extend(dedup_portal)

    all_items = _deduplicate_listings(raw_all_items)
    return {
        "items": all_items,
        "source_stats": source_stats,
        "source_diagnostics": source_diagnostics,
    }
