#!/usr/bin/env python3
"""
Test script to verify Google Street View integration
"""
import os
import sys
import logging
from scraper import get_street_view_metadata

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_street_view_locations():
    """Test street view for known locations"""
    
    test_locations = [
        {
            "name": "Times Square, New York",
            "lat": 40.758896,
            "lng": -73.985130,
            "expected": True  # Street view should be available
        },
        {
            "name": "Golden Gate Bridge, San Francisco",
            "lat": 37.819929,
            "lng": -122.478255,
            "expected": True  # Street view should be available
        },
        {
            "name": "Remote Ocean Location",
            "lat": 0.0,
            "lng": 0.0,
            "expected": False  # Street view likely not available
        },
        {
            "name": "Miami Beach, Florida",
            "lat": 25.790654,
            "lng": -80.130045,
            "expected": True  # Street view should be available
        }
    ]
    
    print("=" * 60)
    print("Google Street View Integration Test")
    print("=" * 60)
    
    # Check if API key is present
    api_key = os.environ.get('GOOGLE_MAPS_API_KEY')
    if not api_key:
        print("❌ GOOGLE_MAPS_API_KEY not found in environment")
        return
    else:
        print(f"✅ Google Maps API key found (length: {len(api_key)})")
    
    print("\nTesting street view availability for various locations:\n")
    
    all_passed = True
    
    for location in test_locations:
        print(f"Testing: {location['name']}")
        print(f"  Coordinates: ({location['lat']}, {location['lng']})")
        
        # Get street view metadata
        metadata = get_street_view_metadata(location['lat'], location['lng'])
        
        # Check results
        is_available = metadata.get('available', False)
        status = metadata.get('status', 'UNKNOWN')
        
        print(f"  Status: {status}")
        print(f"  Available: {is_available}")
        
        if is_available:
            print(f"  Panorama ID: {metadata.get('panorama_id', 'N/A')}")
            print(f"  Date: {metadata.get('date', 'N/A')}")
            if metadata.get('static_image_url'):
                print(f"  Static Image URL: {metadata['static_image_url'][:80]}...")
        
        # Check if result matches expectation
        if location['expected'] == is_available:
            print(f"  ✅ Result matches expectation")
        else:
            print(f"  ❌ Result doesn't match expectation (expected: {location['expected']})")
            all_passed = False
        
        print("-" * 40)
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ All tests passed!")
    else:
        print("⚠️ Some tests didn't match expectations")
    print("=" * 60)
    
    # Return the metadata for inspection
    return metadata

if __name__ == "__main__":
    test_street_view_locations()