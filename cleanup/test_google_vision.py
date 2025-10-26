#!/usr/bin/env python3
"""
Test script to verify Google Cloud Vision OCR is working
Tests the detection of house numbers in property photos
"""

import sys
import logging
from google_vision_ocr import analyze_with_google_vision, is_google_vision_available

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_google_vision():
    """Test Google Cloud Vision OCR with sample property photos"""
    
    print("\n" + "="*60)
    print("GOOGLE CLOUD VISION OCR TEST")
    print("="*60 + "\n")
    
    # Check if Google Vision is available
    if not is_google_vision_available():
        print("❌ Google Cloud Vision is NOT configured!")
        print("   Please ensure GOOGLE_APPLICATION_CREDENTIALS_JSON is set.")
        return False
    
    print("✅ Google Cloud Vision is configured and ready!\n")
    
    # Test photos with house numbers (you can replace with actual Airbnb photos)
    test_photos = [
        # Example photo URLs - replace with actual property photos
        "https://a0.muscache.com/im/pictures/miso/Hosting-21409981/original/a8fa243d-dac8-4238-93e5-f7aa33072ff8.jpeg",
        "https://a0.muscache.com/im/pictures/miso/Hosting-21409981/original/bc9fdbba-d37f-4a23-aeb1-3c2beaef857f.jpeg",
        "https://a0.muscache.com/im/pictures/airflow/Hosting-21409981/original/8f5cea69-be7e-46ce-b43f-a1b90e807dc4.jpg",
    ]
    
    print(f"Testing with {len(test_photos)} sample photos...")
    print("-" * 40)
    
    # Analyze photos
    results = analyze_with_google_vision(test_photos)
    
    # Display results
    if results.get('error'):
        print(f"\n❌ Error: {results['error']}")
        return False
    
    # Show summary
    summary = results.get('summary', {})
    print(f"\n📊 ANALYSIS SUMMARY:")
    print(f"   • Photos analyzed: {summary.get('photos_analyzed', 0)}")
    print(f"   • House numbers found: {summary.get('house_numbers_found', 0)}")
    print(f"   • Best confidence: {summary.get('best_confidence', 0)}%")
    print(f"   • API calls made: {summary.get('api_calls_made', 0)}")
    
    # Show detected house numbers
    house_numbers = results.get('all_house_numbers', [])
    if house_numbers:
        print(f"\n🏠 HOUSE NUMBERS DETECTED:")
        for num in house_numbers:
            print(f"   • {num}")
    else:
        print(f"\n⚠️  No house numbers detected in the test photos")
    
    # Show best candidate
    best = results.get('best_house_number')
    if best:
        print(f"\n🎯 BEST CANDIDATE:")
        print(f"   • Number: {best.get('text', 'N/A')}")
        print(f"   • Confidence: {best.get('confidence', 0)}%")
        print(f"   • Photo: #{best.get('photo_index', 'N/A')}")
        print(f"   • Source: {best.get('source', 'N/A')}")
    
    # Show per-photo results
    print(f"\n📸 PER-PHOTO RESULTS:")
    for i, photo_result in enumerate(results.get('photo_results', []), 1):
        print(f"\n   Photo {i}:")
        if photo_result.get('error'):
            print(f"   ❌ Error: {photo_result['error']}")
        else:
            print(f"   • Text items found: {photo_result.get('text_count', 0)}")
            print(f"   • House numbers: {', '.join(photo_result.get('house_numbers_found', [])) or 'None'}")
            
            # Show sample text detected
            all_text = photo_result.get('all_text', [])
            if all_text:
                print(f"   • Sample text (first 5): {', '.join([t['text'] for t in all_text[:5]])}")
    
    print("\n" + "="*60)
    print("TEST COMPLETE")
    print("="*60 + "\n")
    
    return True

if __name__ == "__main__":
    success = test_google_vision()
    sys.exit(0 if success else 1)