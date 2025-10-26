# Airbnb Location Verifier - Complete Code

This document contains all the code for the Airbnb Location Verifier application. It's a Flask web application that extracts and verifies the exact location of Airbnb properties.

## Table of Contents
1. [Backend Python Files](#backend-python-files)
   - app.py
   - main.py
   - models.py
   - scraper.py
   - ai_helpers.py
2. [HTML Templates](#html-templates)
   - layout.html
   - index.html
   - result.html
3. [Static Files](#static-files)
   - custom.css
   - main.js
4. [Environment Variables](#environment-variables)
5. [Installation & Setup](#installation--setup)

---

## Backend Python Files

### app.py
Main Flask application with routing and request handling.

```python
import os
import logging
from flask import Flask, render_template, request, redirect, url_for, flash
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
    
    if not url:
        flash("Please enter an Airbnb listing URL", "danger")
        return redirect(url_for("index"))
    
    if not url.startswith("https://www.airbnb.com/") and not url.startswith("http://www.airbnb.com/"):
        flash("Please enter a valid Airbnb URL", "danger")
        return redirect(url_for("index"))
    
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

### main.py
Application entry point for production deployment.

```python
from app import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
```

### models.py
Database models (minimal implementation).

```python
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

db = SQLAlchemy()
```

### scraper.py
Web scraping logic for extracting Airbnb location data. **Note: This file is 1100+ lines. See the actual file in your project.**

Key functions:
- `get_airbnb_location_data(url)` - Extracts location from Airbnb URL
- `extract_from_json_ld(soup)` - Extracts from JSON-LD structured data
- `extract_from_inline_js(soup)` - Extracts from JavaScript variables
- `get_street_view_metadata(lat, lng)` - Gets Street View availability
- `get_google_search_results(address)` - Creates embedded Google search URLs

**See scraper.py in your project for the complete implementation.**

### ai_helpers.py
OpenAI integration for property description analysis.

```python
import json
import logging
import os
from openai import OpenAI

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize the OpenAI client
# the newest OpenAI model is "gpt-4o" which was released May 13, 2024.
# do not change this unless explicitly requested by the user
openai_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

def analyze_property_description(description):
    """
    Analyzes the property description to extract location hints and important details.
    
    Args:
        description (str): The full property description from Airbnb
        
    Returns:
        dict: Analysis results including:
            - key_location_hints: List of extracted location hints
            - distance_mentions: List of mentions of distances to landmarks
            - landmark_mentions: List of mentioned landmarks
            - neighborhood_insights: Insights about the neighborhood
    """
    try:
        if not description or len(description.strip()) < 10:
            logger.warning("Description is too short to analyze")
            return {
                "key_location_hints": [],
                "distance_mentions": [],
                "landmark_mentions": [],
                "neighborhood_insights": "No description provided."
            }
        
        # Create system prompt for the AI
        system_message = """
        You are an expert real estate analyst specializing in extracting precise location information.
        Analyze the Airbnb property description for any location hints, landmarks, 
        or details that could help verify the exact property location.
        
        Please return your analysis in valid JSON format with the following structure:
        {
            "key_location_hints": ["list", "of", "hints"],
            "distance_mentions": ["mentions", "of", "distances"],
            "landmark_mentions": ["landmarks", "mentioned"],
            "neighborhood_insights": "brief summary of neighborhood"
        }
        
        Focus on extracting specific information about:
        1. Nearby streets, intersections, corners
        2. Distance to landmarks (e.g., "5 min to Main Street")
        3. Proximity to specific shops, restaurants, parks
        4. Named buildings, complexes, or developments
        5. Neighborhood characteristics
        
        Be very precise and extract only factual information. Do not include subjective statements.
        Limit each list to a maximum of 5 high-quality items.
        """
        
        # Call the OpenAI API
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": f"Here is the Airbnb property description to analyze:\n\n{description}"}
            ],
            response_format={"type": "json_object"},
            temperature=0.3
        )
        
        # Process the response
        analysis = json.loads(response.choices[0].message.content)
        
        logger.info(f"Successfully analyzed property description, found {len(analysis['key_location_hints'])} location hints")
        return analysis
        
    except Exception as e:
        logger.error(f"Error analyzing property description: {str(e)}")
        return {
            "key_location_hints": [],
            "distance_mentions": [],
            "landmark_mentions": [],
            "neighborhood_insights": f"Analysis failed: {str(e)}"
        }

def analyze_reviews_for_location(reviews):
    """
    Analyzes guest reviews to extract location-related comments and insights.
    
    Args:
        reviews (list): List of review texts
        
    Returns:
        dict: Analysis including:
            - location_comments: Extracted comments specifically about location
            - location_sentiment: Sentiment about the location (positive/negative/neutral)
            - location_accuracy: Assessment of location accuracy based on reviews
            - key_location_mentions: Specific places mentioned in reviews
    """
    try:
        if not reviews or len(reviews) == 0:
            logger.warning("No reviews provided for analysis")
            return {
                "location_comments": [],
                "location_sentiment": "neutral",
                "location_accuracy": "unknown",
                "key_location_mentions": []
            }
        
        # Join reviews with separator for context
        reviews_text = "\n---\n".join(reviews[:20])  # Limit to 20 reviews for API efficiency
        
        # Create system prompt
        system_message = """
        You are an expert in analyzing guest reviews for vacation rentals.
        Focus only on extracting information related to the property's location.
        
        Please return your analysis in valid JSON format with the following structure:
        {
            "location_comments": ["comment1", "comment2", ...],
            "location_sentiment": "positive/negative/neutral",
            "location_accuracy": "accurate/misleading/unknown",
            "key_location_mentions": ["specific", "places", "mentioned"]
        }
        
        Guidelines:
        1. Extract only comments specifically about the property location
        2. Identify whether guests found the location to match the description
        3. Extract any mentions of specific places, landmarks, or streets
        4. Determine overall sentiment about the location (positive/negative/neutral)
        
        Focus on extracting factual information without speculation.
        Limit location_comments to at most 5 most revealing quotes about the location.
        """
        
        # Call the OpenAI API
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": f"Here are guest reviews to analyze for location information:\n\n{reviews_text}"}
            ],
            response_format={"type": "json_object"},
            temperature=0.3
        )
        
        # Process the response
        analysis = json.loads(response.choices[0].message.content)
        
        logger.info(f"Successfully analyzed reviews, found {len(analysis['location_comments'])} location comments")
        return analysis
        
    except Exception as e:
        logger.error(f"Error analyzing reviews: {str(e)}")
        return {
            "location_comments": [],
            "location_sentiment": "neutral",
            "location_accuracy": "unknown",
            "key_location_mentions": []
        }

def generate_neighborhood_insights(address, latitude, longitude):
    """
    Generates insights about the neighborhood based on the address and coordinates.
    
    Args:
        address (str): The full property address
        latitude (float): The latitude coordinate
        longitude (float): The longitude coordinate
        
    Returns:
        dict: Neighborhood insights including:
            - neighborhood_overview: General overview of the area
            - points_of_interest: Notable places in the area
            - area_characteristics: Key characteristics of the neighborhood
            - travel_tips: Travel tips for visitors to the area
    """
    try:
        # Create prompt for the AI
        prompt = f"""
        I need insights about the following location:
        
        Address: {address}
        Coordinates: {latitude}, {longitude}
        
        Please provide a comprehensive analysis of this neighborhood based on publicly available information.
        """
        
        system_message = """
        You are a local area expert with deep knowledge of neighborhoods around the world.
        Based on the provided address and coordinates, generate insights about the neighborhood.
        
        Please return your analysis in valid JSON format with the following structure:
        {
            "neighborhood_overview": "brief overview of the area",
            "points_of_interest": ["point1", "point2", "point3"],
            "area_characteristics": ["characteristic1", "characteristic2", "characteristic3"],
            "travel_tips": ["tip1", "tip2", "tip3"]
        }
        
        Guidelines:
        1. Be factual and informative about the general area
        2. Include notable landmarks, attractions, or natural features
        3. Describe the character and style of the neighborhood
        4. Provide practical tips for travelers to this area
        
        Limit each list to 3-5 items maximum. Keep the overview concise (2-3 sentences).
        Only include information that would be publicly known about the general area.
        """
        
        # Call the OpenAI API
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.7
        )
        
        # Process the response
        insights = json.loads(response.choices[0].message.content)
        
        logger.info(f"Successfully generated neighborhood insights for: {address}")
        return insights
        
    except Exception as e:
        logger.error(f"Error generating neighborhood insights: {str(e)}")
        return {
            "neighborhood_overview": f"Unable to generate neighborhood insights: {str(e)}",
            "points_of_interest": [],
            "area_characteristics": [],
            "travel_tips": []
        }

def compare_listed_vs_actual_location(listed_location, actual_address):
    """
    Compares the listed location from Airbnb with the actual geocoded address
    to identify any discrepancies or potential misleading information.
    
    Args:
        listed_location (str): The location as described on Airbnb
        actual_address (str): The actual geocoded address
        
    Returns:
        dict: Analysis of the comparison including:
            - match_assessment: How well the locations match (exact/close/different)
            - discrepancies: List of specific discrepancies identified
            - verification_notes: Notes about the verification process
    """
    try:
        if not listed_location or not actual_address:
            logger.warning("Missing listed location or actual address for comparison")
            return {
                "match_assessment": "unknown",
                "discrepancies": [],
                "verification_notes": "Insufficient information for comparison."
            }
        
        # Create prompt for the AI
        prompt = f"""
        I need to compare two locations for an Airbnb property:
        
        LISTED LOCATION (from Airbnb): {listed_location}
        
        ACTUAL ADDRESS (geocoded): {actual_address}
        
        Please analyze if these match and identify any discrepancies.
        """
        
        system_message = """
        You are an expert in geographic verification, specializing in comparing listed locations with actual addresses.
        Your task is to analyze whether an Airbnb listed location matches the actual geocoded address.
        
        Please return your analysis in valid JSON format with the following structure:
        {
            "match_assessment": "exact/close/different",
            "discrepancies": ["discrepancy1", "discrepancy2", ...],
            "verification_notes": "detailed notes on the verification"
        }
        
        Guidelines for match_assessment:
        - "exact" = The locations appear to be identical or virtually identical
        - "close" = The locations are in the same general area but have minor differences
        - "different" = The locations have significant differences that could affect a guest's stay
        
        For discrepancies, focus on differences in:
        1. Neighborhood or district names
        2. Proximity to key landmarks or attractions
        3. Geographic features (beach access, mountain views, etc.)
        4. Urban vs. suburban vs. rural character
        
        Be precise and factual. Do not speculate beyond the information provided.
        """
        
        # Call the OpenAI API
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.3
        )
        
        # Process the response
        comparison = json.loads(response.choices[0].message.content)
        
        logger.info(f"Successfully compared locations: match assessment = {comparison['match_assessment']}")
        return comparison
        
    except Exception as e:
        logger.error(f"Error comparing locations: {str(e)}")
        return {
            "match_assessment": "error",
            "discrepancies": [],
            "verification_notes": f"Error during comparison: {str(e)}"
        }
```

---

## HTML Templates

### templates/layout.html
Base template with navigation and common elements.

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Airbnb Location Verifier</title>
    
    <!-- Bootstrap CSS -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    
    <!-- Leaflet CSS -->
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" 
          integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" 
          crossorigin="" />
    
    <!-- Custom CSS -->
    <link rel="stylesheet" href="{{ url_for('static', filename='css/custom.css') }}">
    
    <!-- Google Fonts -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    
    <!-- Google Maps API (only loaded when API key is available) -->
    {% if google_maps_api_key %}
    <script src="https://maps.googleapis.com/maps/api/js?key={{ google_maps_api_key }}&libraries=places"></script>
    {% endif %}
    
    <!-- Font Awesome Icons -->
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
</head>
<body>
    <header>
        <nav class="navbar navbar-expand-lg navbar-dark py-1">
            <div class="container">
                <a class="navbar-brand d-flex align-items-center" href="{{ url_for('index') }}">
                    <i class="fas fa-map-marker-alt me-1"></i>
                    <span class="fs-6">Airbnb Location Verifier</span>
                </a>
                <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                    <span class="navbar-toggler-icon"></span>
                </button>
                <div class="collapse navbar-collapse" id="navbarNav">
                    <ul class="navbar-nav ms-auto">
                        <li class="nav-item">
                            <a class="nav-link small" href="{{ url_for('index') }}">Home</a>
                        </li>
                    </ul>
                </div>
            </div>
        </nav>
    </header>

    <main>
        <!-- Flash messages -->
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                <div class="container mt-3">
                    {% for category, message in messages %}
                        <div class="alert alert-{{ category }} alert-dismissible fade show alert-box" role="alert">
                            {{ message }}
                            <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
                        </div>
                    {% endfor %}
                </div>
            {% endif %}
        {% endwith %}
        
        <!-- Main content -->
        {% block content %}{% endblock %}
    </main>
    
    <footer class="footer">
        <div class="container">
            <div class="row">
                <div class="col-md-6">
                    <p class="mb-0">&copy; 2025 Airbnb Location Verifier</p>
                </div>
                <div class="col-md-6 text-md-end">
                    <p class="mb-0">
                        <a href="#" class="text-white text-decoration-none">
                            <i class="fas fa-info-circle me-1"></i> About This Tool
                        </a>
                    </p>
                </div>
            </div>
        </div>
    </footer>
    
    <!-- Bootstrap JavaScript -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    
    <!-- Leaflet JavaScript -->
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" 
            integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" 
            crossorigin=""></script>
    
    <!-- Custom JavaScript -->
    <script src="{{ url_for('static', filename='js/main.js') }}"></script>
</body>
</html>
```

### templates/index.html
Homepage with single URL input form.

**See index.html in your project for the complete implementation (212 lines).**

### templates/result.html
Location verification results display.

**See result.html in your project for the complete implementation (398 lines).**

---

## Static Files

### static/css/custom.css
Custom styling with consistent color scheme and branding.

**See custom.css in your project for the complete implementation (289 lines).**

### static/js/main.js
Frontend interactivity and map initialization.

```javascript
document.addEventListener('DOMContentLoaded', function() {
    
    // Initialize map if coordinates are available
    const mapContainer = document.getElementById('map');
    if (mapContainer) {
        const lat = parseFloat(mapContainer.dataset.lat);
        const lng = parseFloat(mapContainer.dataset.lng);
        
        if (!isNaN(lat) && !isNaN(lng)) {
            initMap(lat, lng);
        }
    }
    
    // Handle form submission with loading state
    const urlForm = document.getElementById('url-form');
    if (urlForm) {
        urlForm.addEventListener('submit', function(e) {
            // Show loading spinner
            document.getElementById('loading-spinner').classList.remove('d-none');
            document.getElementById('submit-btn').disabled = true;
            
            // Form will submit normally
        });
    }
    
    // Validate URL input
    const urlInput = document.getElementById('airbnb-url');
    if (urlInput) {
        urlInput.addEventListener('input', function() {
            validateUrl(this.value);
        });
    }
    
    // Copy address to clipboard
    const copyBtn = document.getElementById('copy-address');
    if (copyBtn) {
        copyBtn.addEventListener('click', function() {
            const address = document.getElementById('property-address').value;
            copyToClipboard(address);
            
            // Show tooltip
            this.setAttribute('data-bs-original-title', 'Copied!');
            const tooltip = bootstrap.Tooltip.getInstance(this);
            tooltip.show();
            
            // Reset tooltip after 2 seconds
            setTimeout(() => {
                this.setAttribute('data-bs-original-title', 'Copy to clipboard');
            }, 2000);
        });
        
        // Initialize tooltip
        new bootstrap.Tooltip(copyBtn);
    }
    
    // Initialize tooltips everywhere
    const tooltipTriggerList = document.querySelectorAll('[data-bs-toggle="tooltip"]');
    const tooltipList = [...tooltipTriggerList].map(tooltipTriggerEl => new bootstrap.Tooltip(tooltipTriggerEl));
});

function initMap(lat, lng) {
    // Create a map centered at the property's location
    const map = L.map('map').setView([lat, lng], 15);
    
    // Add OpenStreetMap tiles
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(map);
    
    // Add a marker at the property location
    const marker = L.marker([lat, lng]).addTo(map);
    
    // Add a circle to indicate the approximate area (for privacy)
    L.circle([lat, lng], {
        color: 'rgba(66, 133, 244, 0.6)',
        fillColor: 'rgba(66, 133, 244, 0.2)',
        fillOpacity: 0.5,
        radius: 200
    }).addTo(map);
    
    // Make sure the map renders correctly
    setTimeout(() => {
        map.invalidateSize();
    }, 100);
}

function validateUrl(url) {
    const submitBtn = document.getElementById('submit-btn');
    const feedback = document.getElementById('url-feedback');
    
    if (!url) {
        feedback.textContent = 'Please enter an Airbnb URL';
        feedback.classList.add('text-danger');
        submitBtn.disabled = true;
        return false;
    }
    
    if (!url.includes('airbnb.com')) {
        feedback.textContent = 'URL must be from airbnb.com';
        feedback.classList.add('text-danger');
        submitBtn.disabled = true;
        return false;
    }
    
    feedback.textContent = '';
    submitBtn.disabled = false;
    return true;
}

function copyToClipboard(text) {
    // Create a temporary textarea element
    const textarea = document.createElement('textarea');
    textarea.value = text;
    document.body.appendChild(textarea);
    
    // Select and copy the text
    textarea.select();
    document.execCommand('copy');
    
    // Remove the temporary element
    document.body.removeChild(textarea);
}
```

---

## Environment Variables

Required environment variables for the application:

```bash
# Required
SESSION_SECRET=your-session-secret-here

# Optional - enables Google Maps features
GOOGLE_MAPS_API_KEY=your-google-maps-api-key

# Optional - enables AI features
OPENAI_API_KEY=your-openai-api-key

# Optional - enables database features
DATABASE_URL=your-database-url

# Optional - for testing without actual scraping
SAFE_MODE=false
```

---

## Installation & Setup

### 1. Install Python dependencies:
```bash
pip install flask flask-sqlalchemy beautifulsoup4 trafilatura geopy googlemaps google-streetview openai requests psycopg2-binary gunicorn
```

### 2. Set environment variables:
Create a `.env` file with the required variables above.

### 3. Run the application:
```bash
# Development
python main.py

# Production with Gunicorn
gunicorn --bind 0.0.0.0:5000 --reuse-port --reload main:app
```

### 4. Access the application:
Open your browser to `http://localhost:5000`

---

## Key Features

1. **Exact Address Detection** - Finds precise property addresses including house numbers
2. **Street View Verification** - Checks Google Street View availability
3. **Google Search Integration** - Shows embedded search results for the address
4. **Interactive Mapping** - Leaflet.js maps with OpenStreetMap tiles
5. **AI Neighborhood Insights** - Optional OpenAI-powered area analysis
6. **Dual Geocoding** - Uses Google Maps API with Nominatim fallback

---

## Project Structure

```
airbnb-location-verifier/
├── app.py                 # Main Flask application
├── main.py               # Entry point
├── models.py             # Database models
├── scraper.py            # Web scraping logic
├── ai_helpers.py         # OpenAI integration
├── templates/
│   ├── layout.html       # Base template
│   ├── index.html        # Homepage
│   └── result.html       # Results page
└── static/
    ├── css/
    │   └── custom.css    # Custom styles
    └── js/
        └── main.js       # Frontend JavaScript
```

---

## Notes

- The application is **not affiliated with Airbnb**
- Designed to help travelers verify property locations before booking
- Uses multiple extraction methods for maximum reliability
- Gracefully handles missing API keys by disabling optional features
- Bootstrap 5 for responsive design
- Safe Mode available for testing without external API calls

---

*Last Updated: October 2025*
