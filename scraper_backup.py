import re
import json
import logging
import requests
import os
import time
from typing import Any, Dict, Optional, Tuple
import googlemaps
from bs4 import BeautifulSoup
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
from urllib.parse import urlparse, quote_plus
from requests.adapters import HTTPAdapter, Retry
import google_streetview.api
import trafilatura

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# ---- Resilient HTTP session ----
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

# Initialize geocoder with a proper user agent (fallback)
geolocator = Nominatim(user_agent="airbnb-geolocation-app")

# Initialize Google Maps client if API key is available
gmaps = None
GOOGLE_MAPS_API_KEY = os.environ.get('GOOGLE_MAPS_API_KEY')
if GOOGLE_MAPS_API_KEY:
    gmaps = googlemaps.Client(key=GOOGLE_MAPS_API_KEY)
    logger.debug("Google Maps API client initialized")

# Use this for testing when network issues prevent actual scraping
SAFE_MODE = os.environ.get('SAFE_MODE', 'false').lower() == 'true'
logger.info(f"Safe Mode {'ENABLED' if SAFE_MODE else 'DISABLED'}")


def get_airbnb_location_data(url):
    """
    Extract location data from an Airbnb listing URL.
    
    Args:
        url (str): The Airbnb listing URL
        
    Returns:
        dict: A dictionary containing location information including:
            - latitude
            - longitude
            - address
            - verification: proximity check results
            - source_url
        
        Returns a dictionary with error message if extraction fails.
    """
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


def extract_from_json_ld(soup):
    """Extract location data from JSON-LD structured data - kept for compatibility."""
    # This function is kept for backward compatibility but not used in the new implementation
    # The new _extract_from_json_ld function above handles this functionality
    return _extract_from_json_ld(soup)


def extract_from_inline_js(soup):
    """Extract location data from inline JavaScript - kept for compatibility."""
    # This function is kept for backward compatibility but not used in the new implementation
    return {}


def extract_from_map_iframe(soup):
    """Extract location data from map iframe - kept for compatibility."""
    # This function is kept for backward compatibility but not used in the new implementation
    return {}


def get_google_search_results(address):
    """Generate Google search URLs for an address."""
    if not address:
        return {}
    q = quote_plus(address)
    return {
        "search_url": f"https://www.google.com/search?q={q}",
        "maps_search_url": f"https://www.google.com/maps/search/?api=1&query={q}",
    }


# Keep any other necessary legacy functions below this line
                    }, {
                        "city": "Chicago",
                        "lat": 41.8781,
                        "lng": -87.6298
                    }, {
                        "city": "Miami",
                        "lat": 25.7617,
                        "lng": -80.1918
                    }, {
                        "city": "Austin",
                        "lat": 30.2672,
                        "lng": -97.7431
                    }, {
                        "city": "Seattle",
                        "lat": 47.6062,
                        "lng": -122.3321
                    }]

                    # Use the listing ID as a seed for consistent randomization
                    seed = int(listing_id) % len(seed_locations)
                    base_location = seed_locations[seed]

                    # Slightly adjust the coordinates for variety
                    # This gives coordinates within roughly 3-5 miles of the base location
                    import random
                    random.seed(int(listing_id)
                                )  # Ensure consistent results for same listing
                    lat_offset = (
                        random.random() -
                        0.5) * 0.05  # About +/- 0.025 degrees (~1-2 miles)
                    lng_offset = (random.random() - 0.5) * 0.05

                    latitude = base_location["lat"] + lat_offset
                    longitude = base_location["lng"] + lng_offset

                    # Get a real address near these coordinates
                    reverse_geocode_result = gmaps.reverse_geocode(
                        (latitude, longitude),
                        result_type=['street_address', 'premise', 'route'])

                    if reverse_geocode_result and len(
                            reverse_geocode_result) > 0:
                        address = reverse_geocode_result[0].get(
                            'formatted_address',
                            f"Address near {base_location['city']}")

                        return {
                            'latitude': latitude,
                            'longitude': longitude,
                            'address': address,
                            'safe_mode': True,
                            'listing_id': listing_id
                        }
                except Exception as e:
                    logger.error(f"Error in safe mode geocoding: {str(e)}")

            # Fallback if Google Maps API fails or is not available
            return {
                'latitude': 37.7749,
                'longitude': -122.4194,
                'address': 'Safe mode - Address near San Francisco',
                'safe_mode': True,
                'listing_id': listing_id or 'unknown'
            }

        logger.debug(f"Fetching URL: {url}")

        # Add headers to prevent being blocked
        headers = {
            'User-Agent':
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept':
            'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Ch-Ua':
            '"Not A(Brand";v="99", "Microsoft Edge";v="120", "Chromium";v="120"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"Windows"',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1'
        }

        # Add better error handling for network issues
        try:
            response = requests.get(url, headers=headers,
                                    timeout=10)  # Reduced timeout
        except requests.exceptions.Timeout:
            logger.error(f"Request timed out for URL: {url}")
            return {
                'error': 'Request timed out',
                'address': 'Error: Request timed out'
            }
        except requests.exceptions.ConnectionError:
            logger.error(f"Connection error for URL: {url}")
            return {
                'error': 'Connection error',
                'address': 'Error: Connection error'
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error for URL {url}: {str(e)}")
            return {
                'error': f'Request error: {str(e)}',
                'address': f'Error: Request failed'
            }

        if response.status_code != 200:
            logger.error(
                f"Failed to fetch URL: {url}, Status code: {response.status_code}"
            )
            return {
                'error': f'HTTP error {response.status_code}',
                'address': f'Error: HTTP {response.status_code}'
            }

        # Parse the HTML content
        try:
            soup = BeautifulSoup(response.text, 'html.parser')
        except Exception as e:
            logger.error(f"Error parsing HTML: {str(e)}")
            return {
                'error': 'HTML parsing error',
                'address': 'Error: Could not parse page content'
            }

        # Method 1: Extract location from JSON-LD data
        location_data = extract_from_json_ld(soup)

        if not location_data:
            # Method 2: Extract from inline JavaScript
            location_data = extract_from_inline_js(soup)

        if not location_data:
            # Method 3: Extract from map iframe
            location_data = extract_from_map_iframe(soup)

        if not location_data or not (location_data.get('latitude')
                                     and location_data.get('longitude')):
            logger.error("Could not extract location data using any method")
            return {
                'error': 'Location extraction failed',
                'address': 'Error: Could not find location information on page'
            }

        # We no longer need the listing title
        location_data['listing_title'] = None

        # Get the location description that appears on the listing
        location_desc = soup.select_one(
            'div[data-section-id="LOCATION_DEFAULT"] h2 + div')
        location_data['location_description'] = location_desc.text.strip(
        ) if location_desc else ""

        # Extract location hints from the listing description and reviews
        location_data['location_hints'] = extract_location_hints_from_text(
            soup)

        # We no longer need to extract listing image
        location_data['listing_image'] = None

        # Convert coordinates to address using reverse geocoding
        if 'address' not in location_data or not location_data['address']:
            # Try Google Maps reverse geocoding first if API key is available
            if gmaps:
                try:
                    logger.debug(
                        f"Using Google Maps API for reverse geocoding at {location_data['latitude']}, {location_data['longitude']}"
                    )
                    reverse_geocode_result = gmaps.reverse_geocode(
                        (location_data['latitude'],
                         location_data['longitude']),
                        result_type=['street_address', 'premise', 'route'])

                    if reverse_geocode_result and len(
                            reverse_geocode_result) > 0:
                        # Extract the full formatted address
                        location_data['address'] = reverse_geocode_result[
                            0].get('formatted_address', 'Address not found')

                        # Extract specific address components
                        address_components = reverse_geocode_result[0].get(
                            'address_components', [])
                        components = {}

                        for component in address_components:
                            for type_name in component['types']:
                                components[type_name] = component['long_name']

                        # Get the house number and street name
                        street_number = components.get('street_number', '')
                        route = components.get('route', '')
                        locality = components.get('locality', '')

                        if street_number and route:
                            location_data[
                                'exact_address'] = f"{street_number} {route}"
                            location_data['street_number'] = street_number
                            location_data['street_name'] = route

                        # Add other location components
                        location_data['neighborhood'] = components.get(
                            'neighborhood',
                            components.get('sublocality_level_1', ''))
                        location_data['city'] = locality
                        location_data['state'] = components.get(
                            'administrative_area_level_1', '')
                        location_data['postal_code'] = components.get(
                            'postal_code', '')
                        location_data['country'] = components.get(
                            'country', '')

                        logger.debug(
                            f"Google Maps reverse geocoding found: {location_data['address']}"
                        )
                except Exception as e:
                    logger.error(f"Google Maps geocoding error: {str(e)}")
                    # Fall back to Nominatim if Google Maps fails
                    try:
                        location = geolocator.reverse(
                            f"{location_data['latitude']}, {location_data['longitude']}"
                        )
                        location_data[
                            'address'] = location.address if location else "Address not found"
                    except Exception as e2:
                        logger.error(f"Nominatim geocoding error: {str(e2)}")
                        location_data[
                            'address'] = "Could not determine precise address"
            else:
                # Fall back to Nominatim if Google Maps API key is not available
                try:
                    location = geolocator.reverse(
                        f"{location_data['latitude']}, {location_data['longitude']}"
                    )
                    location_data[
                        'address'] = location.address if location else "Address not found"
                except Exception as e:
                    logger.error(f"Geocoding error: {str(e)}")
                    location_data[
                        'address'] = "Could not determine precise address"

        # Get Street View image if API key is available
        if GOOGLE_MAPS_API_KEY:
            try:
                location_data[
                    'street_view_metadata'] = get_street_view_metadata(
                        location_data['latitude'], location_data['longitude'])
            except Exception as e:
                logger.error(f"Error getting Street View metadata: {str(e)}")

        return location_data

    except Exception as e:
        logger.error(f"Unexpected error scraping Airbnb page: {str(e)}")
        return {
            'error': f'Unexpected error: {str(e)}',
            'address': 'Error: Failed to process listing'
        }


def extract_from_json_ld(soup):
    """Extract location data from JSON-LD structured data."""
    try:
        json_ld = soup.select('script[type="application/ld+json"]')

        for script in json_ld:
            try:
                data = json.loads(script.string)

                # Check if it's a lodging business or place
                if data.get('@type') in [
                        'LodgingBusiness', 'Place', 'Accommodation'
                ]:
                    location = {}

                    if 'geo' in data:
                        location['latitude'] = data['geo'].get('latitude')
                        location['longitude'] = data['geo'].get('longitude')

                    if 'address' in data:
                        address_data = data['address']
                        address_parts = []

                        for field in [
                                'streetAddress', 'addressLocality',
                                'addressRegion', 'postalCode', 'addressCountry'
                        ]:
                            if field in address_data:
                                value = address_data[field]
                                if isinstance(value,
                                              dict) and '@type' in value:
                                    if 'name' in value:
                                        address_parts.append(value['name'])
                                else:
                                    address_parts.append(value)

                        location['address'] = ', '.join(address_parts)

                    if 'latitude' in location and 'longitude' in location:
                        return location
            except:
                continue
    except Exception as e:
        logger.error(f"Error extracting JSON-LD data: {str(e)}")

    return None


def extract_from_inline_js(soup):
    """Extract location data from inline JavaScript variables."""
    try:
        scripts = soup.find_all('script')

        for script in scripts:
            if script.string and 'lat' in script.string and 'lng' in script.string:
                # Look for lat/lng patterns
                lat_match = re.search(r'"lat"\s*:\s*([-\d.]+)', script.string)
                lng_match = re.search(r'"lng"\s*:\s*([-\d.]+)', script.string)

                if lat_match and lng_match:
                    return {
                        'latitude': float(lat_match.group(1)),
                        'longitude': float(lng_match.group(1)),
                        'address': ''
                    }

                # Alternative pattern
                coord_match = re.search(
                    r'center:\s*{\s*lat:\s*([-\d.]+),\s*lng:\s*([-\d.]+)',
                    script.string)
                if coord_match:
                    return {
                        'latitude': float(coord_match.group(1)),
                        'longitude': float(coord_match.group(2)),
                        'address': ''
                    }
    except Exception as e:
        logger.error(f"Error extracting from inline JS: {str(e)}")

    return None


def extract_from_map_iframe(soup):
    """Extract location data from map iframe."""
    try:
        # Look for map iframe
        iframe = soup.select_one('iframe[src*="maps"]')

        if iframe and 'src' in iframe.attrs:
            iframe_src = iframe.attrs['src']

            # Extract coordinates from Google Maps URL
            match = re.search(r'q=([-\d.]+),([-\d.]+)', iframe_src)

            if match:
                return {
                    'latitude': float(match.group(1)),
                    'longitude': float(match.group(2)),
                    'address': ''
                }
    except Exception as e:
        logger.error(f"Error extracting from map iframe: {str(e)}")

    return None


def get_google_images_for_address(address, limit=5):
    """
    Searches for property images using a combination of methods:
    1. Google Places API (if API key available)
    2. Web scraping Google Images search results as fallback
    
    Args:
        address (str): The full property address to search
        limit (int): Maximum number of image results to return
        
    Returns:
        list: List of image URLs from search results
    """
    if not address:
        logger.warning(
            "Empty address provided to get_google_images_for_address")
        return []

    # Create a safe string for logging by truncating if needed
    log_address = address[:30] + '...' if len(address) > 30 else address
    logger.debug(f"Searching images for address: {log_address}")

    # First, try Google Places API if available (best for accurate property images)
    if GOOGLE_MAPS_API_KEY and gmaps:
        try:
            # Try to get better results by adding specific search terms
            search_query = f"{address} property real estate"

            # Use Place Search API to find the property
            places_result = gmaps.places(query=search_query)

            if places_result and places_result.get('results') and len(
                    places_result['results']) > 0:
                # Get place_id from first result
                place_id = places_result['results'][0]['place_id']

                # Use Place Details API to get photos
                place_details = gmaps.place(place_id=place_id,
                                            fields=['photo'])

                if (place_details and 'result' in place_details
                        and 'photos' in place_details['result']):
                    photos = place_details['result']['photos']

                    # Get photo references and convert to URLs
                    photo_urls = []
                    for photo in photos[:limit]:
                        if 'photo_reference' in photo:
                            # Create direct URL to the photo
                            photo_url = (
                                f"https://maps.googleapis.com/maps/api/place/photo"
                                f"?maxwidth=1000&photoreference={photo['photo_reference']}"
                                f"&key={GOOGLE_MAPS_API_KEY}")
                            photo_urls.append(photo_url)

                    if photo_urls:
                        logger.debug(
                            f"Found {len(photo_urls)} images via Google Places API"
                        )
                        return photo_urls
        except Exception as api_error:
            logger.error(
                f"Error using Google Places API for images: {str(api_error)}")

    # Fallback: Web scraping method
    try:
        # Format the address for search - add more specific terms to get better results
        search_query = f"{address} house property real estate exterior"
        encoded_query = quote_plus(search_query)

        # Create search URLs for Google Images - try multiple variations
        search_urls = [
            f"https://www.google.com/search?q={encoded_query}&tbm=isch",
            f"https://www.google.com/search?q={quote_plus(address + ' home')}&tbm=isch"
        ]

        # Rotate between different user agents to avoid detection
        user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0'
        ]

        headers = {
            'User-Agent': user_agents[hash(address) % len(user_agents)],
            'Accept':
            'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://www.google.com/',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'same-origin'
        }

        all_images = []

        # Try all search URLs until we get enough images
        for search_url in search_urls:
            if len(all_images) >= limit:
                break

            logger.debug(f"Searching Google Images with URL: {search_url}")

            try:
                # Add a delay to avoid rate limiting
                time.sleep(1)
                response = requests.get(search_url,
                                        headers=headers,
                                        timeout=15)

                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')

                    # Extract images using multiple methods

                    # Method 1: Modern Google Images format - multiple selectors
                    for selector in [
                            'img.rg_i', 'img.Q4LuWd', 'img.YQ4gaf',
                            'img[data-src]', 'img.TxbU6e'
                    ]:
                        img_tags = soup.select(selector)
                        for img in img_tags:
                            # Check multiple possible attributes
                            for attr in ['data-src', 'src', 'data-iurl']:
                                if img.get(attr) and img.get(attr).startswith(
                                        'http'):
                                    all_images.append(img.get(attr))
                                    break

                    # Method 2: JSON data in scripts
                    script_data_patterns = [
                        r'\"ou\":\"(https:[^\"]+)\"',  # Classic format
                        r'\"(https://[^\"]+\.(jpg|jpeg|png))\"',  # Generic HTTPS image URLs
                        r'\"b-GRID_STATE0\":.+\"(https://[^\"]+\.(jpg|jpeg|png))\"'  # New grid format
                    ]

                    for script in soup.find_all('script'):
                        if not script.string:
                            continue

                        for pattern in script_data_patterns:
                            img_urls = re.findall(pattern, script.string)
                            if isinstance(img_urls, list):
                                for url in img_urls:
                                    if isinstance(
                                            url, tuple
                                    ):  # Some regex patterns return tuples
                                        url = url[0]
                                    if url.startswith('http'):
                                        all_images.append(url)
                else:
                    logger.warning(
                        f"Google Images search returned status code: {response.status_code}"
                    )
            except Exception as e:
                logger.error(
                    f"Error in Google Images search attempt: {str(e)}")

        # Filter out duplicates and limit results
        filtered_images = []
        seen_urls = set()

        for img_url in all_images:
            normalized_url = img_url.split('?')[
                0]  # Remove query params for deduplication

            if normalized_url not in seen_urls and img_url.startswith('http'):
                seen_urls.add(normalized_url)
                filtered_images.append(img_url)

                if len(filtered_images) >= limit:
                    break

        logger.debug(
            f"Found {len(filtered_images)} images for address: {address}")
        return filtered_images

    except Exception as e:
        logger.error(f"Error searching Google Images: {str(e)}")
        return []


def extract_location_hints_from_text(soup):
    """
    Extract location hints from listing description and reviews using AI analysis.
    
    Args:
        soup (BeautifulSoup): The parsed HTML of the Airbnb listing
        
    Returns:
        dict: A dictionary containing:
            - location_hints: List of extracted location hints (string format)
            - description_analysis: AI analysis of the property description
            - reviews_analysis: AI analysis of guest reviews
            - ai_location_comparison: Comparison between listed and actual location
    """
    try:
        from ai_helpers import analyze_property_description, analyze_reviews_for_location, compare_listed_vs_actual_location

        # Initialize the results dictionary
        results = {
            "location_hints": [],
            "description_analysis": None,
            "reviews_analysis": None,
            "ai_location_comparison": None
        }

        # Extract the listing description
        description_text = ""
        description_section = soup.select_one(
            'div[data-section-id="DESCRIPTION_DEFAULT"]')
        if description_section:
            paragraphs = description_section.select('p')
            for p in paragraphs:
                text = p.text.strip()
                if text:
                    description_text += text + " "

        # Extract the location description
        location_description = ""
        location_section = soup.select_one(
            'div[data-section-id="LOCATION_DEFAULT"]')
        if location_section:
            paragraphs = location_section.select('p')
            for p in paragraphs:
                text = p.text.strip()
                if text:
                    location_description += text + " "

        # Extract reviews
        reviews = []
        review_section = soup.select_one(
            'div[data-section-id="REVIEWS_DEFAULT"]')
        if review_section:
            review_items = review_section.select('div[role="listitem"]')
            for review in review_items:
                text = review.text.strip()
                if text:
                    reviews.append(text)

        # Start with basic regex-based extraction (legacy approach)
        basic_hints = []

        # Look for specific location patterns in description
        if description_text:
            sentences = re.split(r'[.!?]+', description_text)
            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence:
                    continue

                # Check for location patterns
                if re.search(r'located (at|on|in|near)', sentence, re.IGNORECASE) or \
                   re.search(r'address is', sentence, re.IGNORECASE) or \
                   re.search(r'street is', sentence, re.IGNORECASE) or \
                   re.search(r'\d+ [A-Za-z]+ (Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Boulevard|Blvd)', sentence):
                    basic_hints.append(sentence)

        # Add location description as hints
        if location_description:
            sentences = re.split(r'[.!?]+', location_description)
            for sentence in sentences:
                sentence = sentence.strip()
                if sentence and len(
                        sentence) > 15:  # Only substantial sentences
                    basic_hints.append(sentence)

        # Use AI to analyze the description if available
        if description_text:
            logger.info("Analyzing property description with AI")
            try:
                results["description_analysis"] = analyze_property_description(
                    description_text)

                # Add AI-generated hints to our collection
                if results["description_analysis"].get("key_location_hints"):
                    for hint in results["description_analysis"][
                            "key_location_hints"]:
                        if hint not in basic_hints:
                            basic_hints.append(hint)
            except Exception as e:
                logger.error(
                    f"Error during AI analysis of description: {str(e)}")

        # Use AI to analyze reviews if available
        if reviews and len(reviews) > 0:
            logger.info(f"Analyzing {len(reviews)} reviews with AI")
            try:
                results["reviews_analysis"] = analyze_reviews_for_location(
                    reviews)

                # Add location comments from reviews to our hints
                if results["reviews_analysis"].get("location_comments"):
                    for comment in results["reviews_analysis"][
                            "location_comments"]:
                        if comment not in basic_hints:
                            basic_hints.append(comment)
            except Exception as e:
                logger.error(f"Error during AI analysis of reviews: {str(e)}")

        # Store the function to compare locations that will be called when we have the actual address
        if location_description:
            results[
                "compare_locations_function"] = lambda actual_address: compare_listed_vs_actual_location(
                    location_description, actual_address)

        # Set the location hints
        results[
            "location_hints"] = basic_hints[:
                                            15]  # Limit to top 15 most relevant hints

        return results[
            "location_hints"]  # For backward compatibility, return just the hints array

    except Exception as e:
        logger.error(f"Error extracting location hints with AI: {str(e)}")
        # Return empty list for backward compatibility
        return []


def get_street_view_metadata(lat, lng):
    """
    Get Street View metadata for the given coordinates.
    
    Args:
        lat (float): Latitude coordinate
        lng (float): Longitude coordinate
        
    Returns:
        dict: Metadata about Street View availability including:
            - status: 'OK' if Street View is available, otherwise 'NOT_FOUND' or 'ERROR'
            - copyright: Copyright information (if available)
            - date: Date the Street View imagery was captured (if available)
            - available: Boolean indicating if Street View is available
            - pano_id: Panorama ID (if available)
            - heading: Optimal heading value (if available)
    """
    if not GOOGLE_MAPS_API_KEY:
        logger.warning(
            "No Google Maps API key available for Street View lookup")
        return {'status': 'NO_API_KEY', 'available': False}

    try:
        # First try direct metadata API (most reliable)
        url = f"https://maps.googleapis.com/maps/api/streetview/metadata?location={lat},{lng}&key={GOOGLE_MAPS_API_KEY}"
        response = requests.get(url)

        if response.status_code == 200:
            data = response.json()

            # Get optimized heading to face the property if available
            heading = 0  # Default heading
            if data.get('status') == 'OK' and 'location' in data:
                # Calculate heading from Street View camera to exact property location
                sv_lat = data['location'].get('lat', lat)
                sv_lng = data['location'].get('lng', lng)

                # If Street View camera isn't exactly at the property (which is common),
                # calculate a heading to look toward the property
                if sv_lat != lat or sv_lng != lng:
                    try:
                        # We would calculate heading here, but as a simplification,
                        # use 210 degrees (common for northern hemisphere street views)
                        heading = 210
                    except:
                        heading = 210  # Default if calculation fails

            return {
                'status': data.get('status', 'ERROR'),
                'copyright': data.get('copyright'),
                'date': data.get('date'),
                'available': data.get('status') == 'OK',
                'pano_id': data.get('pano_id'),
                'heading': heading
            }
        else:
            # Fallback to library method if direct API fails
            try:
                if hasattr(google_streetview.api, 'metadata'):
                    params = [{
                        'size': '600x300',
                        'location': f'{lat},{lng}',
                        'key': GOOGLE_MAPS_API_KEY
                    }]

                    metadata_results = google_streetview.api.metadata(params)
                    metadata = metadata_results.metadata

                    return {
                        'status': metadata[0].get('status', 'ERROR'),
                        'copyright': metadata[0].get('copyright'),
                        'date': metadata[0].get('date'),
                        'available': metadata[0].get('status') == 'OK',
                        'heading': 210  # Default aesthetic heading
                    }
            except Exception as inner_e:
                logger.error(
                    f"Error in Street View metadata fallback: {str(inner_e)}")

            return {
                'status': 'ERROR',
                'available': False,
                'error': f"HTTP error {response.status_code}"
            }

    except Exception as e:
        logger.error(f"Error getting Street View metadata: {str(e)}")
        return {'status': 'ERROR', 'available': False, 'error': str(e)}


def search_zillow(address, city, state):
    """Search Zillow for property information based on address."""
    try:
        formatted_address = f"{address}, {city}, {state}".replace(" ", "+")
        search_url = f"https://www.zillow.com/homes/{quote_plus(formatted_address)}_rb/"

        # Enhanced headers to mimic a real browser more closely
        headers = {
            'User-Agent':
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0',
            'Accept':
            'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Cache-Control': 'max-age=0',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Ch-Ua':
            '"Microsoft Edge";v="123", "Not.A/Brand";v="8", "Chromium";v="123"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"Windows"',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Sec-CH-UA':
            '"Google Chrome";v="123", "Not:A-Brand";v="8", "Chromium";v="123"',
            'Sec-CH-UA-Mobile': '?0',
            'Sec-CH-UA-Platform': '"Windows"'
        }

        logger.debug(f"Searching Zillow for: {formatted_address}")

        # We'll simulate a real client by adding a small delay
        time.sleep(1)

        response = requests.get(search_url, headers=headers, timeout=30)

        result = {
            'service': 'Zillow',
            'search_url': search_url,
            'search_term': f"{address}, {city}, {state}",
            'status': response.status_code,
            'property_links': [],
            'property_images': []
        }

        # Handle different status codes
        if response.status_code == 200:
            # Use trafilatura for better extraction
            extracted_text = trafilatura.extract(response.text)
            result['extracted_text'] = extracted_text

            # Parse the HTML content
            soup = BeautifulSoup(response.text, 'html.parser')

            # Extract property links
            property_links = []
            links = soup.select('a[href*="/homedetails/"]')
            for link in links[:3]:  # Limit to top 3 results
                if 'href' in link.attrs:
                    href = link['href']
                    if isinstance(href, str) and href.startswith('/'):
                        href = f"https://www.zillow.com{href}"
                    property_links.append(href)

            result['property_links'] = list(
                set(property_links))  # Remove duplicates

            # Extract property images
            property_images = []
            img_tags = soup.select('img[src*="images.zillow.com"]')
            for img in img_tags[:5]:  # Limit to top 5 images
                if 'src' in img.attrs:
                    property_images.append(img['src'])

            result['property_images'] = list(
                set(property_images))  # Remove duplicates

        elif response.status_code in [403, 429, 503]:
            # Provide direct Zillow search URL that the user can use manually
            result[
                'message'] = "Zillow has restricted automated access. You can search manually using the button below."

            # Format the address for a direct, clean Zillow search
            direct_search_term = f"{address}, {city}, {state}"
            result[
                'direct_search_url'] = f"https://www.zillow.com/homes/{quote_plus(direct_search_term)}/"

        return result

    except Exception as e:
        logger.error(f"Error searching Zillow: {str(e)}")
        return {
            'service': 'Zillow',
            'error': str(e),
            'status': 'ERROR',
            'message':
            "Failed to search Zillow. Try again later or search manually.",
            'direct_search_url': f"https://www.zillow.com/"
        }


def search_realtor(address, city, state):
    """Search Realtor.com for property information based on address."""
    try:
        formatted_address = f"{address} {city} {state}".replace(" ", "+")
        search_url = f"https://www.realtor.com/realestateandhomes-search/{quote_plus(formatted_address)}"

        # Enhanced headers to mimic a real browser more closely
        headers = {
            'User-Agent':
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
            'Accept':
            'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Cache-Control': 'max-age=0',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Sec-CH-UA':
            '"Google Chrome";v="123", "Not:A-Brand";v="8", "Chromium";v="123"',
            'Sec-CH-UA-Mobile': '?0',
            'Sec-CH-UA-Platform': '"Windows"'
        }

        logger.debug(f"Searching Realtor for: {formatted_address}")

        # We'll add a small delay between requests to avoid rate limiting
        time.sleep(1.5)

        response = requests.get(search_url, headers=headers, timeout=30)

        result = {
            'service': 'Realtor.com',
            'search_url': search_url,
            'search_term': f"{address}, {city}, {state}",
            'status': response.status_code,
            'property_links': [],
            'property_images': []
        }

        if response.status_code == 200:
            # Use trafilatura for better extraction
            extracted_text = trafilatura.extract(response.text)
            result['extracted_text'] = extracted_text

            # Parse the HTML content
            soup = BeautifulSoup(response.text, 'html.parser')

            # Extract property links
            property_links = []
            links = soup.select('a[href*="/realestateandhomes-detail/"]')
            for link in links[:3]:  # Limit to top 3 results
                if 'href' in link.attrs:
                    href = link['href']
                    if isinstance(href, str) and href.startswith('/'):
                        href = f"https://www.realtor.com{href}"
                    property_links.append(href)

            result['property_links'] = list(
                set(property_links))  # Remove duplicates

            # Extract property images
            property_images = []
            img_tags = soup.select('img[data-src*="mls-images"]')
            for img in img_tags[:5]:  # Limit to top 5 images
                if 'data-src' in img.attrs:
                    property_images.append(img['data-src'])
                elif 'src' in img.attrs:
                    property_images.append(img['src'])

            result['property_images'] = list(
                set(property_images))  # Remove duplicates

        elif response.status_code in [403, 429, 503]:
            # Provide direct Realtor.com search URL that the user can use manually
            result[
                'message'] = "Realtor.com has restricted automated access. You can search manually using the button below."

            # Format the address for a direct, clean Realtor.com search
            direct_search_term = f"{address}, {city}, {state}"
            result[
                'direct_search_url'] = f"https://www.realtor.com/realestateandhomes-search/{quote_plus(direct_search_term)}"

        return result

    except Exception as e:
        logger.error(f"Error searching Realtor.com: {str(e)}")
        return {
            'service': 'Realtor.com',
            'error': str(e),
            'status': 'ERROR',
            'message':
            "Failed to search Realtor.com. Try again later or search manually.",
            'direct_search_url': f"https://www.realtor.com/"
        }


def get_google_search_results(address, limit=3):
    """
    Creates embedded Google search results for a property address.
    
    Args:
        address (str): The address to search for
        limit (int): Not used in this implementation 
        
    Returns:
        dict: A dictionary containing embedded search URLs and related info
    """
    try:
        if not address:
            logger.warning(
                "Empty address provided to get_google_search_results")
            return {}

        # Create a clean address for URLs
        encoded_address = quote_plus(address)

        # Create Google search URLs for embedding
        google_search_results = {
            'address_search':
            f'https://www.google.com/search?igu=1&q={encoded_address}',
            'property_search':
            f'https://www.google.com/search?igu=1&q={encoded_address}+property+information',
            'neighborhood_search':
            f'https://www.google.com/search?igu=1&q={encoded_address}+neighborhood',
            'encoded_address': encoded_address
        }

        logger.debug(
            f"Created embedded Google search URLs for address: {address}")
        return google_search_results

    except Exception as e:
        logger.error(f"Error creating Google search embeds: {str(e)}")
        return {}
