# ---- Add/confirm these imports near the top of scraper.py ----
import os, re, json, time, logging
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse
import requests
from requests.adapters import HTTPAdapter, Retry
from bs4 import BeautifulSoup
from geopy.distance import geodesic
try:
    import googlemaps
except Exception:
    googlemaps = None
from geopy.geocoders import Nominatim

# ---- Logging + resilient HTTP session ----
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=logging.INFO)

def _session_with_retries() -> requests.Session:
    s = requests.Session()
    retries = Retry(total=4, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retries)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    })
    return s

# ---- URL canonicalization ----
def canonicalize_airbnb_url(url: str) -> str:
    p = urlparse(url)
    scheme = "https"
    netloc = p.netloc.replace("m.airbnb.", "www.airbnb.")
    return f"{scheme}://{netloc}{p.path}"

# ---- Structured data parsers ----
def _extract_from_json_ld(soup: BeautifulSoup) -> Dict[str, Any]:
    out = {}
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "{}")
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict):
                continue
            addr = item.get("address") or {}
            if isinstance(addr, dict):
                parts = [addr.get("streetAddress"), addr.get("addressLocality"),
                         addr.get("addressRegion"), addr.get("postalCode"),
                         addr.get("addressCountry")]
                address = ", ".join([x for x in parts if x])
                if address:
                    out["address"] = address
            geo = item.get("geo") or {}
            lat = geo.get("latitude"); lng = geo.get("longitude")
            if lat and lng:
                try:
                    out["latitude"] = float(lat); out["longitude"] = float(lng)
                except Exception:
                    pass
    return out

def _search_dict_for_keys(obj: Any) -> Dict[str, Any]:
    found = {}
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            for k, v in cur.items():
                lk = k.lower()
                if lk in ("lat","latitude"):
                    try: found["latitude"] = float(v)
                    except: pass
                if lk in ("lng","lon","longitude"):
                    try: found["longitude"] = float(v)
                    except: pass
                if "address" in lk and isinstance(v, str):
                    if len(v) > len(found.get("address","")) and ("," in v or " " in v):
                        found["address"] = v.strip()
                if isinstance(v, (dict, list)): stack.append(v)
        elif isinstance(cur, list):
            stack.extend(cur)
    return found

def _extract_from_next_data(soup: BeautifulSoup) -> Dict[str, Any]:
    candidates = []
    for tag in soup.find_all("script"):
        if tag.get("id") in ("__NEXT_DATA__", "data-state"):
            candidates.append(tag)
        elif tag.get("type") == "application/json" and tag.string and len(tag.string) > 2000:
            candidates.append(tag)
    for tag in candidates:
        try:
            data = json.loads(tag.string)
        except Exception:
            continue
        found = _search_dict_for_keys(data)
        if found.get("latitude") and found.get("longitude"):
            return found
    return {}

# ---- Geocoding + verification ----
def _reverse_geocode(lat: float, lng: float) -> Optional[str]:
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if googlemaps and api_key:
        try:
            gm = googlemaps.Client(key=api_key)
            gr = gm.reverse_geocode((lat, lng))
            if gr and isinstance(gr, list) and gr[0].get("formatted_address"):
                return gr[0]["formatted_address"]
        except Exception as e:
            logger.warning(f"Google reverse geocode failed: {e}")
    try:
        geocoder = Nominatim(user_agent="airbnb-geolocator")
        location = geocoder.reverse((lat, lng), timeout=10, language="en")
        if location and location.address:
            return location.address
    except Exception as e:
        logger.warning(f"Nominatim reverse geocode failed: {e}")
    return None

def _verify_address_proximity(address: str, lat: float, lng: float, threshold_m=400) -> Tuple[bool, Optional[float]]:
    try:
        geocoder = Nominatim(user_agent="airbnb-geolocator-verify")
        loc = geocoder.geocode(address, timeout=10, language="en")
        if not loc:
            return False, None
        dist_m = geodesic((lat, lng), (loc.latitude, loc.longitude)).meters
        return dist_m <= threshold_m, dist_m
    except Exception as e:
        logger.warning(f"Proximity check failed: {e}")
        return False, None

def get_google_search_results(address: str) -> Dict[str, str]:
    if not address:
        return {}
    q = requests.utils.quote(address)
    return {
        "search_url": f"https://www.google.com/search?q={q}",
        "maps_search_url": f"https://www.google.com/maps/search/?api=1&query={q}",
    }

# ---- Replace the body of get_airbnb_location_data(url) with this ----
def get_airbnb_location_data(url):
    url = canonicalize_airbnb_url(url)
    sess = _session_with_retries()
    resp = sess.get(url, timeout=15)
    resp.raise_for_status()

    html = resp.text
    soup = BeautifulSoup(html, "html.parser")

    data: Dict[str, Any] = {}

    # 1) JSON-LD (precise when present)
    try:
        data.update({k: v for k, v in _extract_from_json_ld(soup).items() if v})
    except Exception as e:
        logger.debug(f"JSON-LD parse error: {e}")

    # 2) __NEXT_DATA__/data-state fallback
    if not data.get("latitude") or not data.get("longitude") or not data.get("address"):
        try:
            nd = _extract_from_next_data(soup)
            for k in ("latitude","longitude","address"):
                if nd.get(k) and not data.get(k):
                    data[k] = nd[k]
        except Exception as e:
            logger.debug(f"NEXT_DATA parse error: {e}")

    # 3) Regex fallback for coords
    if not data.get("latitude") or not data.get("longitude"):
        m = re.search(r'(-?\d{1,2}\.\d{4,7})\s*[, ]\s*(-?\d{1,3}\.\d{4,7})', html)
        if m:
            try:
                data["latitude"] = float(m.group(1))
                data["longitude"] = float(m.group(2))
            except Exception:
                pass

    # 4) Reverse geocode if coords exist but address missing
    if data.get("latitude") and data.get("longitude") and not data.get("address"):
        addr = _reverse_geocode(data["latitude"], data["longitude"])
        if addr:
            data["address"] = addr

    # 5) Proximity verification
    verification = {"proximity_ok": None, "distance_m": None}
    if data.get("address") and data.get("latitude") and data.get("longitude"):
        ok, dist = _verify_address_proximity(data["address"], data["latitude"], data["longitude"])
        verification["proximity_ok"] = ok
        verification["distance_m"] = round(dist, 1) if isinstance(dist, (int,float)) else None

    # 6) Sanity
    if data.get("latitude") == 0 or data.get("longitude") == 0:
        data.pop("latitude", None); data.pop("longitude", None)

    return {
        "address": data.get("address"),
        "latitude": data.get("latitude"),
        "longitude": data.get("longitude"),
        "verification": verification,
        "source_url": url
    }
