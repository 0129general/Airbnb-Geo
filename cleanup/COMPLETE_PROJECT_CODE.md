# 🏠 Airbnb Location Verifier - Complete Codebase

## Project Overview
Advanced Airbnb location verification system using multi-signal analysis including OCR (GPT-4 Vision + Tesseract), NLP extraction, geocoding, and weighted scoring to achieve Verified (≥70%), Approximate (50-69%), or Low Confidence (<50%) accuracy levels.

## 📁 Core Application Files

### 1. app.py - Main Flask Application
```python
import os
import logging
import time
import threading
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode
from scraper import get_airbnb_location_data, get_google_search_results, get_street_view_metadata
from real_estate_searcher import RealEstateSearcher
from models import db, VerificationResult
from multi_signal_scorer import select_best_address

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Check if real estate search is enabled (default: False)
ENABLE_REAL_ESTATE_SEARCH = os.environ.get("ENABLE_REAL_ESTATE_SEARCH", "false").lower() in ["true", "1", "yes", "on"]
if ENABLE_REAL_ESTATE_SEARCH:
    logger.info("Real estate search is ENABLED")
else:
    logger.info("Real estate search is DISABLED - Using Advanced OCR & NLP Analysis")

# Import AI helper functions if OpenAI API key is available
ai_neighborhood_insights = None
ai_property_analyzer = None
vision_analyzer = None
if os.environ.get("OPENAI_API_KEY"):
    try:
        from ai_helpers import generate_neighborhood_insights, analyze_property_description
        ai_neighborhood_insights = generate_neighborhood_insights
        ai_property_analyzer = analyze_property_description
        logger.info("OpenAI API key found - AI neighborhood features enabled")
    except ImportError:
        logger.warning("Could not import AI helpers despite API key being present")
    
    try:
        from vision_analyzer import extract_address_from_visual_context
        vision_analyzer = extract_address_from_visual_context
        logger.info("Vision analysis features enabled")
    except ImportError as e:
        logger.warning(f"Could not import vision analyzer: {e}")
else:
    logger.info("OpenAI API key not found - AI features disabled")

# Create Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET")

# Configure the database
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///verification_results.db")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize the database with the app
db.init_app(app)

# Background cleanup thread
def background_cleanup():
    """Background thread for cleaning up expired sessions."""
    with app.app_context():
        while True:
            time.sleep(3600)  # Run every hour
            try:
                count = VerificationResult.cleanup_expired(expiry_hours=24)
                if count > 0:
                    logger.info(f"Background cleanup: removed {count} expired sessions")
            except Exception as e:
                logger.error(f"Error in background cleanup: {e}")

# Create database tables and start background cleanup
with app.app_context():
    db.create_all()
    cleanup_thread = threading.Thread(target=background_cleanup, daemon=True)
    cleanup_thread.start()
    logger.info("Background cleanup thread started - runs every hour")

@app.route("/", methods=["GET"])
def index():
    """Render the homepage with the URL input form."""
    return render_template("index.html")

def process_in_background(session_id):
    """Process the extraction in a background thread"""
    import json
    from datetime import datetime
    
    with app.app_context():
        verification_result = VerificationResult.get_by_session(session_id)
        if not verification_result:
            logger.error(f"Session {session_id} not found for background processing")
            return
        
        try:
            # Update status to processing
            verification_result.processing_status = 'processing'
            verification_result.processing_started_at = datetime.utcnow()
            db.session.commit()
            
            # Get the data from the result
            data = verification_result.data
            url = data.get('original_url')
            location_data = data.get('location_data')
            
            # Perform the full analysis without timeout restrictions
            logger.info(f"Background processing starting for session {session_id}")
            
            # Visual analysis (can take as long as needed)
            visual_analysis_results = None
            if vision_analyzer and location_data.get('photos'):
                try:
                    # Update progress
                    verification_result.processing_progress = json.dumps({'stage': 'vision_analysis', 'message': 'Analyzing property photos with AI vision...'})
                    db.session.commit()
                    
                    # Analyze more photos to ensure we catch house numbers in later images
                    max_photos_to_analyze = 15  # Increased to include all exterior photos
                    photos_to_analyze = location_data['photos'][:max_photos_to_analyze]
                    logger.info(f"[Background] Performing visual analysis on {len(photos_to_analyze)} photos")
                    
                    coords = None
                    if location_data.get('latitude') and location_data.get('longitude'):
                        coords = (location_data['latitude'], location_data['longitude'])
                    
                    start_time = time.time()
                    visual_analysis_results = vision_analyzer(photos_to_analyze, coords)
                    elapsed = time.time() - start_time
                    logger.info(f"[Background] Vision analysis completed in {elapsed:.2f} seconds")
                    
                    # Update address if visual analysis found a better one
                    if visual_analysis_results and visual_analysis_results.get('suggested_address'):
                        confidence_val = visual_analysis_results.get('final_address_confidence', 0)
                        if isinstance(confidence_val, (int, float)) and confidence_val > 70:
                            new_address = visual_analysis_results['suggested_address']
                            current_address = location_data.get('address', '')
                            
                            if new_address and isinstance(new_address, str):
                                location_data['original_address'] = location_data.get('address', 'Unknown')
                                location_data['address'] = new_address
                                location_data['address_source'] = 'visual_analysis'
                                logger.info(f"[Background] Updated address from visual analysis: {new_address}")
                    
                    # Add visual clues to location data
                    if visual_analysis_results:
                        location_data['visual_clues'] = visual_analysis_results.get('visual_analysis', {})
                        
                except Exception as vision_error:
                    logger.error(f"[Background] Error in visual analysis: {str(vision_error)}")
                    visual_analysis_results = None
            
            # Street View metadata
            street_view_metadata = None
            if location_data.get('latitude') and location_data.get('longitude'):
                try:
                    verification_result.processing_progress = json.dumps({'stage': 'street_view', 'message': 'Fetching Street View data...'})
                    db.session.commit()
                    
                    logger.info(f"[Background] Fetching Street View metadata")
                    street_view_metadata = get_street_view_metadata(
                        location_data['latitude'],
                        location_data['longitude']
                    )
                    location_data['street_view_metadata'] = street_view_metadata
                    
                    if street_view_metadata.get('available'):
                        logger.info(f"[Background] Street View available - Panorama ID: {street_view_metadata.get('panorama_id')}")
                        
                except Exception as sv_error:
                    logger.error(f"[Background] Error getting Street View metadata: {str(sv_error)}")
                    street_view_metadata = {
                        'available': False,
                        'status': 'ERROR',
                        'error_message': str(sv_error)
                    }
                    location_data['street_view_metadata'] = street_view_metadata
            
            # Multi-signal scoring
            multi_signal_result = None
            try:
                verification_result.processing_progress = json.dumps({'stage': 'scoring', 'message': 'Performing multi-signal scoring...'})
                db.session.commit()
                
                logger.info(f"[Background] Starting multi-signal scoring")
                multi_signal_result = select_best_address(
                    scraped_data=location_data,
                    ocr_data=visual_analysis_results,
                    nlp_data=location_data.get('nlp_extraction'),
                    vision_data=visual_analysis_results,
                    airbnb_photos=location_data.get('photos', []),
                    real_estate_enabled=False
                )
                
                if multi_signal_result and multi_signal_result.get('selected_address'):
                    original_address = location_data.get('address', 'Unknown')
                    selected_address = multi_signal_result['selected_address']
                    confidence_score = multi_signal_result.get('confidence_score', 0)
                    
                    if confidence_score > 30 and selected_address != original_address:
                        location_data['original_scraped_address'] = original_address
                        location_data['address'] = selected_address
                        location_data['address_source'] = 'multi_signal_scoring'
                        location_data['address_confidence'] = confidence_score
                        location_data['confidence_level'] = multi_signal_result.get('confidence_level', 'Unknown')
                        logger.info(f"[Background] Updated address via multi-signal scoring: {selected_address} (confidence: {confidence_score:.1f}%)")
                    
                    location_data['multi_signal_scoring'] = {
                        'selected_address': multi_signal_result.get('selected_address'),
                        'confidence_score': multi_signal_result.get('confidence_score'),
                        'confidence_level': multi_signal_result.get('confidence_level'),
                        'evidence': multi_signal_result.get('evidence', {}),
                        'contributions': multi_signal_result.get('contributions', {}),
                        'component_scores': multi_signal_result.get('component_scores', {}),
                        'all_candidates': multi_signal_result.get('all_candidates', [])[:5]
                    }
                    
            except Exception as scoring_error:
                logger.error(f"[Background] Error in multi-signal scoring: {str(scoring_error)}")
            
            # Update the verification result with all the processed data
            result_data = {
                'location_data': location_data,
                'original_url': url,
                'google_maps_api_key': os.environ.get('GOOGLE_MAPS_API_KEY', ''),
                'search_results': {},
                'real_estate_matches': {},
                'visual_analysis_results': visual_analysis_results,
                'multi_signal_result': multi_signal_result,
                'ai_enabled': bool(ai_neighborhood_insights),
                'real_estate_enabled': False
            }
            
            verification_result.extracted_data = json.dumps(result_data, default=str)
            verification_result.processing_status = 'completed'
            verification_result.processing_completed_at = datetime.utcnow()
            verification_result.processing_progress = json.dumps({'stage': 'completed', 'message': 'Processing completed successfully!'})
            db.session.commit()
            
            logger.info(f"[Background] Processing completed for session {session_id}")
            
        except Exception as e:
            logger.error(f"[Background] Error processing session {session_id}: {str(e)}")
            verification_result.processing_status = 'error'
            verification_result.processing_error = str(e)
            verification_result.processing_completed_at = datetime.utcnow()
            db.session.commit()

@app.route("/extract", methods=["GET", "POST"])
def extract():
    """Extract location data from the provided Airbnb URL."""
    if request.method == "GET":
        flash("Please enter an Airbnb URL on the homepage first.", "info")
        return redirect(url_for("index"))
    
    url = request.form.get("airbnb_url", "").strip()
    
    # URL validation
    if not url:
        flash("Please enter an Airbnb listing URL", "danger")
        return redirect(url_for("index"))
    
    # Validate URL format and domain
    try:
        parsed = urlparse(url)
    except Exception as e:
        logger.error(f"Invalid URL format: {e}")
        flash("Invalid URL format. Please enter a valid web address.", "danger")
        return redirect(url_for("index"))
    
    # Check for valid Airbnb domains
    valid_domains = [
        'airbnb.com', 'airbnb.co.uk', 'airbnb.ca', 'airbnb.com.au',
        'airbnb.de', 'airbnb.fr', 'airbnb.es', 'airbnb.it', 'airbnb.jp',
        'airbnb.com.br', 'airbnb.mx', 'airbnb.nl', 'airbnb.pt'
    ]
    
    domain_valid = any(domain in parsed.netloc for domain in valid_domains)
    if not domain_valid:
        flash(f"This doesn't appear to be an Airbnb URL. Please use a URL from airbnb.com or other Airbnb domains.", "danger")
        return redirect(url_for("index"))
    
    # Check if it's a listing URL
    if '/rooms/' not in parsed.path:
        flash("Please provide a specific Airbnb listing URL (should contain '/rooms/' in the path)", "warning")
        return redirect(url_for("index"))
    
    # Clean up URL
    allowed_params = {"adults", "children", "check_in", "check_out", "rooms", "guests"}
    kept = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k in allowed_params]
    cleaned = parsed._replace(fragment="", query=urlencode(kept, doseq=True))
    url = urlunparse(cleaned)
    
    try:
        # Check for cached results
        use_cache = request.args.get('fresh') != '1'
        cache_duration = 1  # hours
        
        if use_cache:
            cached_result = VerificationResult.get_cached(url, cache_hours=cache_duration)
            if cached_result:
                logger.info(f"Using cached result for URL: {url}")
                return redirect(url_for("results", session_id=cached_result.session_id))
        
        # Get location data from scraper
        logger.debug(f"Attempting to extract location data from: {url}")
        location_data = get_airbnb_location_data(url)
        
        if not location_data:
            flash("Could not extract location data from this Airbnb listing.", "warning")
            return redirect(url_for("index"))
        
        # Store initial data and start background processing
        session_id = VerificationResult.create_session(url, location_data)
        
        # Start background processing thread
        processing_thread = threading.Thread(
            target=process_in_background,
            args=(session_id,),
            daemon=True
        )
        processing_thread.start()
        logger.info(f"Started background processing for session {session_id}")
        
        # Redirect to processing page
        return redirect(url_for("processing", session_id=session_id))
        
    except Exception as e:
        logger.error(f"Error during extraction: {str(e)}", exc_info=True)
        flash("An error occurred while extracting data from the listing. Please try again.", "danger")
        return redirect(url_for("index"))

@app.route("/processing/<session_id>")
def processing(session_id):
    """Show processing status page."""
    verification_result = VerificationResult.get_by_session(session_id)
    if not verification_result:
        abort(404)
    
    # Check if processing is complete
    if verification_result.processing_status == 'completed':
        return redirect(url_for("results", session_id=session_id))
    
    # Get progress information
    progress_data = {}
    if verification_result.processing_progress:
        try:
            import json
            progress_data = json.loads(verification_result.processing_progress)
        except:
            progress_data = {}
    
    return render_template("processing.html", 
                         session_id=session_id,
                         status=verification_result.processing_status,
                         progress=progress_data)

@app.route("/processing/status/<session_id>")
def processing_status(session_id):
    """API endpoint to check processing status."""
    import json
    verification_result = VerificationResult.get_by_session(session_id)
    if not verification_result:
        return json.dumps({"error": "Session not found"}), 404
    
    progress_data = {}
    if verification_result.processing_progress:
        try:
            progress_data = json.loads(verification_result.processing_progress)
        except:
            pass
    
    return json.dumps({
        "status": verification_result.processing_status,
        "progress": progress_data,
        "error": verification_result.processing_error
    })

@app.route("/results/<session_id>")
def results(session_id):
    """Display extracted location data and map."""
    verification_result = VerificationResult.get_by_session(session_id)
    if not verification_result:
        abort(404)
    
    # If still processing, redirect to processing page
    if verification_result.processing_status in ['pending', 'processing']:
        return redirect(url_for("processing", session_id=session_id))
    
    # Get the processed data
    if verification_result.extracted_data:
        import json
        try:
            result_data = json.loads(verification_result.extracted_data)
        except:
            result_data = verification_result.data
    else:
        result_data = verification_result.data
    
    location_data = result_data.get('location_data', {})
    
    # Pass all the data to the template
    return render_template("result.html",
                         location=location_data,
                         original_url=result_data.get('original_url'),
                         google_maps_api_key=result_data.get('google_maps_api_key'),
                         search_results=result_data.get('search_results', {}),
                         real_estate_matches=result_data.get('real_estate_matches', {}),
                         visual_analysis_results=result_data.get('visual_analysis_results'),
                         multi_signal_result=result_data.get('multi_signal_result'),
                         ai_enabled=result_data.get('ai_enabled', False),
                         real_estate_enabled=result_data.get('real_estate_enabled', False))

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
```

### 2. models.py - Database Models
```python
import json
import uuid
from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Text

db = SQLAlchemy()

class VerificationResult(db.Model):
    __tablename__ = 'verification_results'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(36), unique=True, nullable=False)
    airbnb_url = db.Column(db.String(500), nullable=False)
    extracted_data = db.Column(Text)  # JSON string of all extracted data
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Background processing fields
    processing_status = db.Column(db.String(20), default='pending')  # pending, processing, completed, error
    processing_started_at = db.Column(db.DateTime)
    processing_completed_at = db.Column(db.DateTime)
    processing_error = db.Column(Text)
    processing_progress = db.Column(Text)  # JSON string of progress info
    
    @classmethod
    def create_session(cls, url, location_data):
        """Create a new session for URL verification."""
        session = cls(
            session_id=str(uuid.uuid4()),
            airbnb_url=url,
            extracted_data=json.dumps({
                'location_data': location_data,
                'original_url': url
            }, default=str)
        )
        db.session.add(session)
        db.session.commit()
        return session.session_id
    
    @classmethod
    def get_by_session(cls, session_id):
        """Get verification result by session ID."""
        return cls.query.filter_by(session_id=session_id).first()
    
    @classmethod
    def get_cached(cls, url, cache_hours=1):
        """Get cached result for URL if within cache period."""
        cutoff = datetime.utcnow() - timedelta(hours=cache_hours)
        return cls.query.filter_by(airbnb_url=url)\
                       .filter(cls.created_at > cutoff)\
                       .filter(cls.processing_status == 'completed')\
                       .order_by(cls.created_at.desc())\
                       .first()
    
    @classmethod
    def cleanup_expired(cls, expiry_hours=24):
        """Remove expired sessions."""
        cutoff = datetime.utcnow() - timedelta(hours=expiry_hours)
        expired = cls.query.filter(cls.created_at < cutoff).all()
        count = len(expired)
        for session in expired:
            db.session.delete(session)
        if count > 0:
            db.session.commit()
        return count
    
    @property
    def data(self):
        """Get extracted data as dictionary."""
        if self.extracted_data:
            try:
                return json.loads(self.extracted_data)
            except:
                return {}
        return {}
```

### 3. main.py - Application Entry Point
```python
from app import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
```

## 📁 Core Modules

### 4. scraper.py - Web Scraping Module
[File is too long - see project files for complete code]

### 5. vision_analyzer.py - GPT-4 Vision Analysis
[File is too long - see project files for complete code]

### 6. tesseract_ocr.py - Tesseract OCR Module
```python
import os
import logging
import re
import cv2
import numpy as np
import pytesseract
from PIL import Image
import requests
from io import BytesIO
from typing import List, Dict, Any, Optional

# Configure logging
logger = logging.getLogger(__name__)

class TesseractHouseNumberDetector:
    """Enhanced house number detection using Tesseract OCR"""
    
    def __init__(self):
        """Initialize the Tesseract detector"""
        # Verify Tesseract is installed
        try:
            pytesseract.get_tesseract_version()
            logger.info("Tesseract OCR is available")
        except Exception as e:
            logger.error(f"Tesseract not found: {e}")
            raise RuntimeError("Tesseract is not installed. Please install tesseract-ocr package.")
    
    def preprocess_image_for_ocr(self, image: np.ndarray) -> List[np.ndarray]:
        """
        Apply multiple preprocessing techniques optimized for house number detection
        Returns list of preprocessed images to try
        """
        preprocessed = []
        
        # 1. Grayscale conversion
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
        preprocessed.append(gray)
        
        # 2. CLAHE (Contrast Limited Adaptive Histogram Equalization) for better contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        preprocessed.append(enhanced)
        
        # 3. Adaptive threshold for text regions
        adaptive = cv2.adaptiveThreshold(enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                       cv2.THRESH_BINARY, 11, 2)
        preprocessed.append(adaptive)
        
        return preprocessed
    
    def extract_regions_of_interest(self, image: np.ndarray) -> List[np.ndarray]:
        """
        Extract regions likely to contain house numbers
        Focus on areas where house numbers typically appear
        """
        height, width = image.shape[:2]
        regions = []
        
        # Full image
        regions.append(image)
        
        # Upper half (house numbers often at top of building)
        upper_half = image[:height//2, :]
        regions.append(upper_half)
        
        # Middle-right region (common for house numbers near doors)
        middle_right = image[height//4:3*height//4, width//2:]
        regions.append(middle_right)
        
        return regions
    
    def download_image(self, url: str) -> Optional[np.ndarray]:
        """Download image from URL and convert to numpy array"""
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                img = Image.open(BytesIO(response.content))
                return np.array(img)
            else:
                logger.error(f"Failed to download image: {url}")
                return None
        except Exception as e:
            logger.error(f"Error downloading image {url}: {e}")
            return None
    
    def detect_house_numbers(self, image: np.ndarray) -> Dict[str, Any]:
        """
        Detect house numbers in an image using multiple OCR strategies
        
        Args:
            image: Input image as numpy array
            
        Returns:
            Dictionary with detected house numbers and confidence scores
        """
        all_text_found = []
        found_numbers = set()
        confidence_scores = []
        
        # Apply different preprocessing methods
        preprocessed_images = self.preprocess_image_for_ocr(image)
        
        for idx, processed_img in enumerate(preprocessed_images):
            try:
                # Extract regions of interest
                regions = self.extract_regions_of_interest(processed_img)
                
                for region_idx, region in enumerate(regions):
                    # Skip if region is too small
                    if region.shape[0] < 20 or region.shape[1] < 20:
                        continue
                        
                    # Run Tesseract with ONLY the best PSM modes for house numbers
                    for psm_mode in [8, 11]:  # Only 2 modes: single word and sparse text
                        config = f'--oem 3 --psm {psm_mode}'
                        
                        try:
                            # Get detailed OCR data
                            data = pytesseract.image_to_data(region, config=config, output_type=pytesseract.Output.DICT)
                            
                            # Extract text with confidence
                            for i in range(len(data['text'])):
                                text = str(data['text'][i]).strip()
                                conf = int(data['conf'][i])
                                
                                if text and conf > 30:  # Lower threshold to catch more
                                    all_text_found.append({
                                        'text': text,
                                        'confidence': conf,
                                        'preprocessing': idx,
                                        'region': region_idx,
                                        'psm': psm_mode
                                    })
                                    
                                    # Check if it looks like a house number
                                    if self.is_house_number(text):
                                        found_numbers.add(text)
                                        confidence_scores.append(conf)
                                        logger.info(f"Found potential house number: {text} (confidence: {conf})")
                                        
                        except Exception as e:
                            continue
                            
            except Exception as e:
                logger.error(f"Error in OCR preprocessing {idx}: {str(e)}")
                continue
        
        # Find the most likely house number
        house_number_candidates = []
        for text_item in all_text_found:
            if self.is_house_number(text_item['text']):
                house_number_candidates.append(text_item)
        
        # Sort by confidence
        house_number_candidates.sort(key=lambda x: x['confidence'], reverse=True)
        
        return {
            'house_numbers_found': list(found_numbers),
            'best_candidate': house_number_candidates[0] if house_number_candidates else None,
            'all_candidates': house_number_candidates[:5],  # Top 5 candidates
            'all_text': all_text_found[:20],  # First 20 text items found
            'average_confidence': np.mean(confidence_scores) if confidence_scores else 0
        }
    
    def is_house_number(self, text: str) -> bool:
        """Check if text looks like a house number"""
        if not text:
            return False
            
        # Clean the text
        text = text.strip()
        
        # Patterns for house numbers
        patterns = [
            r'^\d{1,5}[A-Z]?$',  # 1-5 digits optionally followed by a letter
            r'^\d{1,4}-?\d{0,2}$',  # Numbers with optional dash
            r'^\d{1,3}\s?[A-Z]$',  # Number with space and letter
        ]
        
        for pattern in patterns:
            if re.match(pattern, text, re.IGNORECASE):
                # Additional validation: should be a reasonable house number
                try:
                    # Extract just the numeric part
                    num_part = re.findall(r'\d+', text)[0]
                    num_val = int(num_part)
                    # House numbers are typically between 1 and 99999
                    if 1 <= num_val <= 99999:
                        return True
                except:
                    pass
        
        return False
    
    def analyze_photos(self, photo_urls: List[str], focus_indices: Optional[List[int]] = None) -> Dict[str, Any]:
        """Analyze multiple photos for house numbers"""
        all_results = []
        combined_house_numbers = set()
        best_overall_candidate = None
        best_confidence = 0
        
        # If specific indices are provided, focus on those
        if focus_indices:
            photos_to_analyze = [(i, photo_urls[i]) for i in focus_indices if i < len(photo_urls)]
        else:
            photos_to_analyze = list(enumerate(photo_urls))
        
        for idx, url in photos_to_analyze:
            logger.info(f"Analyzing photo {idx + 1}/{len(photo_urls)} with Tesseract OCR")
            
            # Download image
            image = self.download_image(url)
            if image is None:
                continue
            
            # Detect house numbers
            results = self.detect_house_numbers(image)
            results['photo_index'] = idx + 1
            results['url'] = url
            
            all_results.append(results)
            combined_house_numbers.update(results['house_numbers_found'])
            
            # Track best candidate
            if results['best_candidate'] and results['best_candidate']['confidence'] > best_confidence:
                best_overall_candidate = results['best_candidate']
                best_overall_candidate['photo_index'] = idx + 1
                best_confidence = results['best_candidate']['confidence']
        
        return {
            'all_house_numbers': list(combined_house_numbers),
            'best_house_number': best_overall_candidate,
            'photo_results': all_results,
            'summary': {
                'photos_analyzed': len(all_results),
                'house_numbers_found': len(combined_house_numbers),
                'best_confidence': best_confidence
            }
        }

# Create singleton instance
tesseract_detector = TesseractHouseNumberDetector()

def enhance_with_tesseract(photo_urls: List[str], focus_on_photo_11: bool = False) -> Dict[str, Any]:
    """
    Enhanced OCR using Tesseract to find house numbers in exterior photos
    
    Args:
        photo_urls: List of photo URLs from Airbnb
        focus_on_photo_11: Legacy parameter (kept for compatibility)
    
    Returns:
        Dictionary with Tesseract OCR results
    """
    # Analyze first 15 photos - matching GPT-4 Vision coverage for comprehensive detection
    # This ensures we don't miss house numbers that appear later in the listing
    # Performance: 15 photos * 3 regions * 3 preprocessings * 2 PSM = 270 attempts
    focus_indices = list(range(min(15, len(photo_urls))))
    
    logger.info(f"Tesseract analyzing {len(focus_indices)} photos for house numbers (first {len(focus_indices)} photos)")
    return tesseract_detector.analyze_photos(photo_urls, focus_indices)
```

### 7. multi_signal_scorer.py - Weighted Scoring Algorithm
[File is too long - see project files for complete code]

### 8. nlp_extractor.py - NLP Text Extraction
[File is too long - see project files for complete code]

### 9. apify_scraper.py - Apify Integration
[File is too long - see project files for complete code]

### 10. address_normalizer.py - Address Parsing & Normalization
[File is too long - see project files for complete code]

### 11. ai_helpers.py - OpenAI Integration
[File is too long - see project files for complete code]

### 12. real_estate_searcher.py - Real Estate Cross-Reference (Disabled)
[File is too long - see project files for complete code]

### 13. streetview_matcher.py - Street View Matching (Disabled)
[File is too long - see project files for complete code]

## 📁 Template Files

### templates/layout.html
[See project files]

### templates/index.html
[See project files]

### templates/result.html
[See project files]

### templates/processing.html
[See project files]

## 📁 Static Files

### static/custom.css
[See project files]

### static/main.js
[See project files]

## 📁 Configuration Files

### pyproject.toml
```toml
[project]
name = "airbnb-location-verifier"
version = "2.0.0"
description = "Advanced Airbnb location verification with multi-signal analysis"
dependencies = [
    "flask",
    "flask-sqlalchemy",
    "requests",
    "beautifulsoup4",
    "geopy",
    "googlemaps",
    "openai",
    "opencv-python-headless",
    "pytesseract",
    "pillow",
    "pandas",
    "openpyxl",
    "psycopg2-binary",
    "gunicorn",
    "trafilatura",
    "werkzeug"
]
```

## 🚀 Deployment Instructions

1. **Environment Variables Required:**
   - `SESSION_SECRET` - Flask session security key
   - `DATABASE_URL` - PostgreSQL database connection string
   - `OPENAI_API_KEY` - For GPT-4 Vision analysis
   - `GOOGLE_MAPS_API_KEY` - For geocoding and Street View
   - `APIFY_API_TOKEN` - For enhanced Airbnb data extraction
   - `GOOGLE_SEARCH_API_KEY` - For Google Custom Search
   - `GOOGLE_CUSTOM_SEARCH_ID` - For Google Custom Search

2. **Start the Application:**
   ```bash
   gunicorn --bind 0.0.0.0:5000 --reuse-port --reload main:app
   ```

3. **Key Features:**
   - Background processing to avoid timeouts
   - Dual OCR (GPT-4 Vision + Tesseract) analyzing 15 photos
   - NLP extraction from descriptions
   - Multi-signal weighted scoring
   - Session-based caching
   - Confidence levels: Verified (≥70%), Approximate (50-69%), Low (<50%)

## 📊 System Architecture

- **Primary OCR**: GPT-4 Vision analyzing 15 photos
- **Secondary OCR**: Tesseract analyzing 15 photos with optimized preprocessing
- **NLP Engine**: Regex-based extraction of streets, HOAs, POIs
- **Scoring Algorithm**: Weighted contributions from multiple signals
- **Background Processing**: Handles long-running tasks without timeout
- **Database**: PostgreSQL with session-based result storage

---

*Note: Some files are too large to include in full. Access the complete project files directly for the full implementation.*