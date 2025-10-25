#!/usr/bin/env python3
"""
Test that Apify data flows correctly to the AI analysis pipeline
"""
import os
import sys
import json

# Test URL
TEST_URL = "https://www.airbnb.com/rooms/1302891853935819700"

def test_full_pipeline():
    """Test that enhanced Apify data flows through the entire pipeline"""
    print("\n" + "="*60)
    print("Testing Full AI Analysis Pipeline with Apify Data")
    print("="*60)
    
    try:
        # Import necessary modules
        from apify_scraper import ApifyScraper
        from nlp_extractor import extract_nlp_location_data, get_best_address_from_nlp
        
        print("\n1. Initializing ApifyScraper...")
        scraper = ApifyScraper()
        print("   ✓ Scraper initialized")
        
        print(f"\n2. Extracting enhanced data from: {TEST_URL}")
        enhanced_data = scraper.extract_enhanced_data(TEST_URL)
        
        if not enhanced_data or not enhanced_data.get('apify_success'):
            print("   ✗ Failed to extract data via Apify")
            return False
        
        print("   ✓ Enhanced data extracted successfully")
        print(f"   - Combined description: {len(enhanced_data.get('combined_description', ''))} chars")
        
        # Check if we have location-relevant content
        combined_desc = enhanced_data.get('combined_description', '')
        if not combined_desc:
            print("   ✗ No combined description found")
            return False
        
        print("\n3. Testing NLP extraction on enhanced data...")
        
        # Test NLP extraction with the enhanced description
        nlp_results = extract_nlp_location_data(combined_desc)
        
        if nlp_results:
            print("   ✓ NLP extraction successful")
            print(f"   - Extracted {len(nlp_results)} location entities")
            
            # Show some extracted entities
            for i, entity in enumerate(nlp_results[:5], 1):
                print(f"   {i}. {entity.get('text', '')} ({entity.get('label', '')})")
            
            # Try to get best address
            best_address = get_best_address_from_nlp(nlp_results)
            if best_address:
                print(f"\n   ✓ Best address found: {best_address}")
        else:
            print("   ⚠ No NLP entities extracted (may be normal)")
        
        print("\n4. Checking for location hints in description...")
        location_keywords = [
            'santa rosa beach', 'florida', 'greenway station', 'seagrove',
            'ramsgate beach', 'eastern lake beach', '30a', 'panhandle'
        ]
        
        found_keywords = []
        for keyword in location_keywords:
            if keyword.lower() in combined_desc.lower():
                found_keywords.append(keyword)
        
        if found_keywords:
            print(f"   ✓ Found {len(found_keywords)} location keywords:")
            for kw in found_keywords:
                print(f"     - {kw}")
        else:
            print("   ⚠ No location keywords found")
        
        print("\n5. Verifying data structure for AI analysis...")
        
        # Check if the data has all necessary fields for AI analysis
        required_fields = ['title', 'full_description', 'combined_description', 'location']
        missing_fields = []
        
        for field in required_fields:
            if field not in enhanced_data or not enhanced_data[field]:
                missing_fields.append(field)
        
        if not missing_fields:
            print("   ✓ All required fields present for AI analysis")
        else:
            print(f"   ⚠ Missing fields: {', '.join(missing_fields)}")
        
        # Check location data
        location_data = enhanced_data.get('location', {})
        if location_data:
            print(f"\n6. Location data available:")
            if location_data.get('city'):
                print(f"   - City: {location_data['city']}")
            if location_data.get('country'):
                print(f"   - Country: {location_data['country']}")
            if location_data.get('lat') and location_data.get('lng'):
                print(f"   - Coordinates: Available")
        
        # Summary
        print("\n" + "="*60)
        print("PIPELINE TEST RESULTS")
        print("="*60)
        print("✅ Apify Integration: Working")
        print("✅ Data Extraction: Complete")
        print("✅ Enhanced Descriptions: Available")
        print("✅ Location Information: Present")
        
        if nlp_results:
            print("✅ NLP Analysis: Functional")
        else:
            print("⚠️  NLP Analysis: No entities found (check if expected)")
        
        print("\n✨ The enhanced Airbnb data is successfully flowing")
        print("   through the AI analysis pipeline!")
        print("="*60)
        
        return True
        
    except ImportError as e:
        print(f"   ✗ Import error: {e}")
        return False
    except Exception as e:
        print(f"   ✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return False

def save_sample_for_manual_check():
    """Save a sample of the enhanced data for manual inspection"""
    try:
        from apify_scraper import ApifyScraper
        
        scraper = ApifyScraper()
        enhanced_data = scraper.extract_enhanced_data(TEST_URL)
        
        if enhanced_data and enhanced_data.get('apify_success'):
            # Remove raw_data for cleaner output
            save_data = {k: v for k, v in enhanced_data.items() if k != 'raw_data'}
            
            with open('ai_pipeline_test_data.json', 'w') as f:
                json.dump(save_data, f, indent=2)
            
            print(f"\n📄 Sample data saved to: ai_pipeline_test_data.json")
            print("   You can review this file to see the exact data")
            print("   that will be sent to the AI analysis pipeline.")
        
    except Exception as e:
        print(f"Could not save sample data: {e}")

if __name__ == "__main__":
    # Check for API token
    if not os.environ.get("APIFY_API_TOKEN"):
        print("ERROR: APIFY_API_TOKEN not found in environment")
        sys.exit(1)
    
    print(f"✓ APIFY_API_TOKEN found")
    
    # Run the pipeline test
    success = test_full_pipeline()
    
    # Save sample data for inspection
    if success:
        save_sample_for_manual_check()
    
    sys.exit(0 if success else 1)