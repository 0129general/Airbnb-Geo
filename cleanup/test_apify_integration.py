#!/usr/bin/env python3
"""
Test the updated Apify integration end-to-end
"""
import os
import sys
import json
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Test URL
TEST_URL = "https://www.airbnb.com/rooms/1302891853935819700"

def test_apify_scraper():
    """Test the ApifyScraper with the new actor"""
    print("\n" + "="*60)
    print("Testing ApifyScraper Integration")
    print("="*60)
    
    try:
        # Import the scraper
        from apify_scraper import ApifyScraper
        
        # Initialize the scraper
        print("\n1. Initializing ApifyScraper...")
        scraper = ApifyScraper()
        print("   ✓ ApifyScraper initialized successfully")
        
        # Extract enhanced data
        print(f"\n2. Extracting data from: {TEST_URL}")
        print("   (This may take up to 60 seconds...)")
        
        enhanced_data = scraper.extract_enhanced_data(TEST_URL)
        
        if not enhanced_data:
            print("   ✗ No data returned")
            return False
        
        if not enhanced_data.get('apify_success'):
            print(f"   ✗ Apify failed: {enhanced_data.get('error', 'Unknown error')}")
            return False
        
        print("   ✓ Data extraction successful!")
        
        # Verify key fields
        print("\n3. Verifying extracted data:")
        
        critical_fields = {
            'listing_id': 'Listing ID',
            'title': 'Title',
            'full_description': 'Description',
            'combined_description': 'Combined Description',
            'amenities': 'Amenities',
            'location': 'Location Data'
        }
        
        all_good = True
        for field, label in critical_fields.items():
            value = enhanced_data.get(field)
            if value:
                if isinstance(value, str):
                    print(f"   ✓ {label}: {len(value)} chars")
                elif isinstance(value, list):
                    print(f"   ✓ {label}: {len(value)} items")
                elif isinstance(value, dict):
                    print(f"   ✓ {label}: {len(value)} fields")
                else:
                    print(f"   ✓ {label}: Present")
            else:
                print(f"   ✗ {label}: Missing or empty")
                all_good = False
        
        # Show sample of description
        if enhanced_data.get('full_description'):
            print(f"\n4. Sample of extracted description:")
            desc = enhanced_data['full_description']
            print(f"   \"{desc[:200]}...\"")
        
        # Show location data
        if enhanced_data.get('location'):
            print(f"\n5. Location data:")
            loc = enhanced_data['location']
            if loc.get('lat') and loc.get('lng'):
                print(f"   Coordinates: {loc.get('lat')}, {loc.get('lng')}")
            if loc.get('city'):
                print(f"   City: {loc.get('city')}")
            if loc.get('country'):
                print(f"   Country: {loc.get('country')}")
        
        # Check combined description
        combined = enhanced_data.get('combined_description', '')
        if combined:
            print(f"\n6. Combined description for AI analysis:")
            print(f"   Total length: {len(combined)} characters")
            print(f"   Contains location clues: {any(word in combined.lower() for word in ['beach', 'street', 'avenue', 'road', 'park', 'near', 'close to', 'walking distance'])}")
        
        # Save results for inspection
        output_file = 'test_apify_results.json'
        with open(output_file, 'w') as f:
            # Remove raw_data for cleaner output
            save_data = {k: v for k, v in enhanced_data.items() if k != 'raw_data'}
            json.dump(save_data, f, indent=2)
        print(f"\n7. Full results saved to: {output_file}")
        
        return all_good
        
    except ImportError as e:
        print(f"   ✗ Failed to import ApifyScraper: {e}")
        return False
    except Exception as e:
        print(f"   ✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_scraper_integration():
    """Test that the main scraper module integrates with Apify correctly"""
    print("\n" + "="*60)
    print("Testing Main Scraper Integration")
    print("="*60)
    
    try:
        # Import the main scraper
        from scraper import scrape_airbnb_listing
        
        print(f"\n1. Testing main scraper with: {TEST_URL}")
        print("   (This tests the full pipeline including fallback)")
        
        result = scrape_airbnb_listing(TEST_URL)
        
        if not result:
            print("   ✗ No result returned")
            return False
        
        print("   ✓ Main scraper returned data")
        
        # Check if Apify was used
        if result.get('apify_enhanced_data'):
            print("   ✓ Apify enhancement was used")
            apify_data = result['apify_enhanced_data']
            if apify_data.get('apify_success'):
                print("   ✓ Apify extraction successful")
            else:
                print("   ⚠ Apify failed, using fallback scraper")
        else:
            print("   ⚠ Apify enhancement not available")
        
        # Check basic fields
        print("\n2. Checking main scraper output:")
        fields_to_check = ['title', 'address', 'description', 'photos']
        for field in fields_to_check:
            value = result.get(field)
            if value:
                if isinstance(value, str):
                    print(f"   ✓ {field}: {len(value)} chars")
                elif isinstance(value, list):
                    print(f"   ✓ {field}: {len(value)} items")
                else:
                    print(f"   ✓ {field}: Present")
            else:
                print(f"   ⚠ {field}: Missing")
        
        return True
        
    except ImportError as e:
        print(f"   ✗ Failed to import scraper: {e}")
        return False
    except Exception as e:
        print(f"   ✗ Error during scraping: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # Check for API token
    if not os.environ.get("APIFY_API_TOKEN"):
        print("ERROR: APIFY_API_TOKEN not found in environment")
        sys.exit(1)
    
    print(f"✓ APIFY_API_TOKEN found")
    
    # Test ApifyScraper directly
    apify_success = test_apify_scraper()
    
    # Test main scraper integration
    scraper_success = test_scraper_integration()
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    if apify_success and scraper_success:
        print("✅ ALL TESTS PASSED!")
        print("The Apify integration is working correctly.")
        print("Enhanced description data is being extracted.")
    elif apify_success:
        print("⚠️ PARTIAL SUCCESS")
        print("ApifyScraper works but main scraper integration has issues.")
    else:
        print("❌ TESTS FAILED")
        print("Please check the error messages above.")
    print("="*60)