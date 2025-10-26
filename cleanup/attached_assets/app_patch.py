# Normalize and validate Airbnb URL (airbnb.* incl. m., country TLDs)
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

if not url:
    flash("Please enter an Airbnb listing URL", "danger")
    return redirect(url_for("index"))

parsed = urlparse(url.strip())
if not parsed.netloc or "airbnb." not in parsed.netloc:
    flash("Please enter a valid Airbnb URL (airbnb.*)", "danger")
    return redirect(url_for("index"))

# Keep only meaningful query, drop fragments/tracking
allowed_params = {"adults","children","check_in","check_out","rooms","guests"}
kept = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k in allowed_params]
cleaned = parsed._replace(fragment="", query=urlencode(kept, doseq=True))
url = urlunparse(cleaned)
