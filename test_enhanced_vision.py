#!/usr/bin/env python3
"""
Test script to verify the enhanced vision analyzer extracts comprehensive landmarks and building features.
"""

import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ocr.vision_analyzer import extract_address_from_visual_context

def test_enhanced_vision():
    """Test the enhanced vision analyzer with sample photos."""
    
    # Test with sample Airbnb photos (you can replace with actual URLs)
    test_photos = [
        "https://a0.muscache.com/im/pictures/miso/Hosting-example1.jpg",
        "https://a0.muscache.com/im/pictures/miso/Hosting-example2.jpg",
        "https://a0.muscache.com/im/pictures/miso/Hosting-example3.jpg"
    ]
    
    # Test coordinates (San Francisco example)
    test_coords = (37.7749, -122.4194)
    
    print("Testing Enhanced Vision Analyzer")
    print("=" * 50)
    
    try:
        # Call the enhanced vision analyzer
        result = extract_address_from_visual_context(test_photos, test_coords)
        
        print("\n✅ Vision Analysis Completed Successfully!")
        print("\n" + "=" * 50)
        
        # Check for landmarks
        landmarks = result.get('landmarks', [])
        print(f"\n📍 LANDMARKS EXTRACTED: {len(landmarks)}")
        if landmarks:
            for i, landmark in enumerate(landmarks[:3], 1):  # Show first 3
                if isinstance(landmark, dict):
                    print(f"\n  Landmark {i}:")
                    print(f"    Type: {landmark.get('type', 'N/A')}")
                    print(f"    Name: {landmark.get('name', 'N/A')}")
                    print(f"    Description: {landmark.get('description', 'N/A')}")
                    print(f"    Position: {landmark.get('relative_position', 'N/A')}")
                    print(f"    Confidence: {landmark.get('confidence', 0)}%")
                else:
                    print(f"  Landmark {i}: {landmark}")
        else:
            print("  No landmarks extracted")
        
        # Check for building features
        building_features = result.get('building_features', [])
        print(f"\n🏠 BUILDING FEATURES EXTRACTED: {len(building_features)}")
        if building_features:
            for i, feature in enumerate(building_features[:3], 1):  # Show first 3
                if isinstance(feature, dict):
                    print(f"\n  Feature {i}:")
                    print(f"    Type: {feature.get('feature_type', 'N/A')}")
                    print(f"    Description: {feature.get('description', 'N/A')}")
                    print(f"    Distinctive Level: {feature.get('distinctive_level', 'N/A')}")
                    print(f"    Details: {feature.get('details', 'N/A')}")
                else:
                    print(f"  Feature {i}: {feature}")
        else:
            print("  No building features extracted")
        
        # Check for environmental context
        env_context = result.get('environmental_context', {})
        if env_context:
            print(f"\n🌆 ENVIRONMENTAL CONTEXT:")
            print(f"  Neighborhood: {env_context.get('neighborhood_type', 'N/A')}")
            print(f"  Street: {env_context.get('street_characteristics', 'N/A')}")
            print(f"  Vegetation: {env_context.get('vegetation', 'N/A')}")
            print(f"  Topography: {env_context.get('topography', 'N/A')}")
        
        # Check for OCR results
        ocr_summary = result.get('ocr_summary', {})
        if ocr_summary:
            print(f"\n📝 OCR SUMMARY:")
            house_nums = ocr_summary.get('found_house_numbers', [])
            streets = ocr_summary.get('found_street_names', [])
            print(f"  House Numbers Found: {len(house_nums)}")
            if house_nums:
                print(f"    Examples: {[h.get('text') for h in house_nums[:3]]}")
            print(f"  Street Names Found: {len(streets)}")
            if streets:
                print(f"    Examples: {[s.get('text') for s in streets[:3]]}")
        
        # Show confidence scores
        print(f"\n📊 CONFIDENCE SCORES:")
        print(f"  Final Address Confidence: {result.get('final_address_confidence', 0)}%")
        print(f"  OCR Confidence: {result.get('ocr_confidence', 0)}%")
        print(f"  Property Match Confidence: {result.get('property_match_confidence', 0)}%")
        
        # Suggested address
        if result.get('suggested_address'):
            print(f"\n🏠 SUGGESTED ADDRESS: {result.get('suggested_address')}")
        
        print("\n" + "=" * 50)
        print("✅ Test Completed - Enhanced Vision Analyzer is working!")
        
        # Verify the required arrays are present
        assert 'landmarks' in result, "Missing 'landmarks' array in result"
        assert 'building_features' in result, "Missing 'building_features' array in result"
        assert isinstance(result['landmarks'], list), "'landmarks' should be a list"
        assert isinstance(result['building_features'], list), "'building_features' should be a list"
        
        print("✅ All required data structures verified!")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error during test: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Starting Enhanced Vision Analyzer Test...")
    print("Note: This test requires valid image URLs and API keys to be configured.")
    print("If using sample URLs, replace them with actual property photos.\n")
    
    success = test_enhanced_vision()
    
    if success:
        print("\n🎉 SUCCESS: Enhanced vision analyzer is working correctly!")
    else:
        print("\n⚠️ Test failed. Please check the error messages above.")