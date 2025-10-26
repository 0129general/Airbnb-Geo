# Upgraded Airbnb Geoscanner Files

Copy these file contents to save them locally.

## FILE 1: app.py
```python
import os
import logging
from flask import Flask, render_template, request, redirect, url_for, flash
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode
from scraper import get_airbnb_location_data, get_google_search_results

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Import AI helper functions if OpenAI API key is available
ai_neighborhood_insights = None
if os.environ.get("OPENAI_API_KEY"):
    try:
        from ai_helpers import generate_neighborhood_insights
        ai_neighborhood_insights = generate_neighborhood_insights
        logger.info("OpenAI API key found - AI features enabled")
    except ImportError:
        logger.warning("Could not import AI helpers despite API key being present")
else:
    logger.info("OpenAI API key not found - AI features disabled")

# Create Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "airbnb-geolocation-app")

@app.route("/", methods=["GET"])
def index():
    """Render the homepage with the URL input form."""
    return render_template("index.html")

@app.route("/extract", methods=["POST"])
def extract():
    """Extract location data from the provided Airbnb URL."""
    url = request.form.get("airbnb_url", "")
    
    # Normalize and validate Airbnb URL (airbnb.* incl. m., country TLDs)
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
    
    try:
        logger.debug(f"Attempting to extract location data from: {url}")
        location_data = get_airbnb_location_data(url)
        
        if not location_data:
            flash("Could not extract location data from this Airbnb listing", "warning")
            return redirect(url_for("index"))
        
        # Get Google search results for the address
        search_results = {}
        if location_data.get('address'):
            logger.debug(f"Fetching Google search results for address: {location_data['address']}")
            search_results = get_google_search_results(location_data['address'])
        
        # Generate AI-powered neighborhood insights if available
        neighborhood_insights = None
        if ai_neighborhood_insights and location_data.get('address') and location_data.get('latitude') and location_data.get('longitude'):
            try:
                logger.info(f"Generating AI neighborhood insights for {location_data['address']}")
                neighborhood_insights = ai_neighborhood_insights(
                    location_data['address'],
                    location_data['latitude'],
                    location_data['longitude']
                )
                logger.info("Successfully generated neighborhood insights")
            except Exception as ai_error:
                logger.error(f"Error generating neighborhood insights: {str(ai_error)}")
        
        # Add neighborhood insights to the location data
        if neighborhood_insights:
            location_data['neighborhood_insights'] = neighborhood_insights
        
        return render_template("result.html", 
                              location_data=location_data, 
                              original_url=url,
                              google_maps_api_key=os.environ.get('GOOGLE_MAPS_API_KEY', ''),
                              search_results=search_results,
                              ai_enabled=bool(ai_neighborhood_insights))
    
    except Exception as e:
        logger.error(f"Error extracting location data: {str(e)}")
        flash(f"An error occurred while processing the URL: {str(e)}", "danger")
        return redirect(url_for("index"))

@app.errorhandler(404)
def page_not_found(e):
    """Handle 404 errors."""
    return render_template("index.html", error="Page not found"), 404

@app.errorhandler(500)
def server_error(e):
    """Handle 500 errors."""
    logger.error(f"Server error: {str(e)}")
    flash("An internal server error occurred. Please try again later.", "danger")
    return render_template("index.html", error="Server error"), 500

# Main entry point
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
```

## FILE 2: templates/result.html verification block
Add this block after line 141 (after the address details section):

```html
<!-- Verification Status -->
{% if location_data.verification %}
<div class="alert alert-info mt-2 small">
  <strong>Verification:</strong>
  {% if location_data.verification.proximity_ok %}
    Address-to-coordinate distance: {{ location_data.verification.distance_m }} m (PASS)
  {% elif location_data.verification.proximity_ok is not none %}
    Address-to-coordinate distance: {{ location_data.verification.distance_m }} m (Check)
  {% else %}
    Verification not available.
  {% endif %}
</div>
{% endif %}
```

## FILE 3: scraper.py
See the complete file in the next section...