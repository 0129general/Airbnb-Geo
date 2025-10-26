#!/usr/bin/env python3
"""
Create a downloadable archive of the project files
"""
import zipfile
import os
import json
from datetime import datetime

def create_project_archive():
    """Create a zip file with all project files"""
    
    # Define files to include
    files_to_include = [
        'app.py', 'main.py', 'models.py', 'scraper.py',
        'vision_analyzer.py', 'google_vision_ocr.py', 'tesseract_ocr.py',
        'nlp_extractor.py', 'multi_signal_scorer.py', 'address_normalizer.py',
        'real_estate_searcher.py', 'ai_helpers.py', 'streetview_matcher.py',
        'background_worker.py', 'apify_scraper.py', 'requirements.txt'
    ]
    
    # Template files
    template_files = [
        'templates/layout.html', 'templates/index.html', 
        'templates/quick_result.html', 'templates/result.html',
        'templates/listing_unavailable.html', 'templates/queue_dashboard.html',
        'templates/queue_offer.html', 'templates/bulk_upload.html',
        'templates/processing_status.html'
    ]
    
    # Static files
    static_files = [
        'static/css/custom.css',
        'static/js/main.js'
    ]
    
    # Create timestamp for unique filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    zip_filename = f'airbnb_verifier_{timestamp}.zip'
    
    print(f"Creating archive: {zip_filename}")
    
    with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
        # Add main files
        for file in files_to_include:
            if os.path.exists(file):
                zipf.write(file)
                print(f"  Added: {file}")
        
        # Add template files
        for file in template_files:
            if os.path.exists(file):
                zipf.write(file)
                print(f"  Added: {file}")
        
        # Add static files
        for file in static_files:
            if os.path.exists(file):
                zipf.write(file)
                print(f"  Added: {file}")
        
        # Add project documentation
        if os.path.exists('replit.md'):
            zipf.write('replit.md')
            print(f"  Added: replit.md")
    
    # Get file size
    file_size = os.path.getsize(zip_filename)
    size_mb = file_size / (1024 * 1024)
    
    print(f"\n✅ Archive created successfully!")
    print(f"📦 File: {zip_filename}")
    print(f"📏 Size: {size_mb:.2f} MB")
    print(f"\n📥 To download:")
    print(f"   1. Click on '{zip_filename}' in the Files pane")
    print(f"   2. Click the three dots (⋮) next to it")
    print(f"   3. Select 'Download'")
    
    return zip_filename

if __name__ == "__main__":
    create_project_archive()