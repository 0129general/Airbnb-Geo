#!/usr/bin/env python3
"""
Test script for multi-signal scoring algorithm
"""

import json
from multi_signal_scorer import (
    calculate_proximity_score,
    calculate_location_type_score,
    calculate_house_number_score,
    calculate_street_name_score,
    calculate_hoa_poi_score,
    calculate_visual_features_score,
    calculate_multi_signal_score,
    select_best_address
)

def test_proximity_score():
    """Test proximity scoring"""
    print("Testing proximity score...")
    
    # Test exact location
    score = calculate_proximity_score((40.7128, -74.0060), (40.7128, -74.0060))
    print(f"  Same location: {score} (expected 100)")
    
    # Test 200m distance
    score = calculate_proximity_score((40.7128, -74.0060), (40.7146, -74.0060))
    print(f"  ~200m distance: {score} (expected 80)")
    
    # Test 1.5km distance
    score = calculate_proximity_score((40.7128, -74.0060), (40.7263, -74.0060))
    print(f"  ~1.5km distance: {score} (expected 40)")
    print()

def test_location_type_score():
    """Test location type scoring"""
    print("Testing location type score...")
    
    print(f"  ROOFTOP: {calculate_location_type_score('ROOFTOP')} (expected 100)")
    print(f"  RANGE_INTERPOLATED: {calculate_location_type_score('RANGE_INTERPOLATED')} (expected 70)")
    print(f"  GEOMETRIC_CENTER: {calculate_location_type_score('GEOMETRIC_CENTER')} (expected 50)")
    print(f"  APPROXIMATE: {calculate_location_type_score('APPROXIMATE')} (expected 30)")
    print()

def test_house_number_score():
    """Test house number scoring"""
    print("Testing house number score...")
    
    ocr_data = {'house_numbers': ['123', '125']}
    
    # Exact match
    score = calculate_house_number_score('123', ocr_data)
    print(f"  Exact match (123): {score} (expected 100)")
    
    # Partial match
    ocr_data = {'house_numbers': ['123A']}
    score = calculate_house_number_score('123', ocr_data)
    print(f"  Partial match (123 vs 123A): {score} (expected 50)")
    
    # No match
    score = calculate_house_number_score('456', ocr_data)
    print(f"  No match (456): {score} (expected 0)")
    print()

def test_street_name_score():
    """Test street name scoring"""
    print("Testing street name score...")
    
    nlp_data = {'street_names': [{'street_name': 'Main Street'}]}
    ocr_data = {'street_names': ['Broadway']}
    
    # Exact match with NLP
    score = calculate_street_name_score('Main Street', nlp_data, ocr_data)
    print(f"  Exact match: {score} (expected 100)")
    
    # Fuzzy match
    score = calculate_street_name_score('Main St', nlp_data, ocr_data)
    print(f"  Fuzzy match (Main St vs Main Street): {score} (expected high)")
    
    # No match
    score = calculate_street_name_score('Oak Avenue', nlp_data, ocr_data)
    print(f"  No match: {score} (expected 0)")
    print()

def test_hoa_poi_score():
    """Test HOA/POI scoring"""
    print("Testing HOA/POI score...")
    
    nlp_data = {
        'hoa_names': [{'hoa_name': 'Sunset Hills Community'}],
        'pois': [{'poi_name': 'Central Park'}]
    }
    
    # HOA match
    score = calculate_hoa_poi_score('123 Main St, Sunset Hills Community', nlp_data)
    print(f"  HOA match: {score} (expected 100)")
    
    # POI match
    score = calculate_hoa_poi_score('Near Central Park', nlp_data)
    print(f"  POI match: {score} (expected 100)")
    
    # No match
    score = calculate_hoa_poi_score('456 Oak Avenue', nlp_data)
    print(f"  No match: {score} (expected 0)")
    print()

def test_visual_features_score():
    """Test visual features scoring"""
    print("Testing visual features score...")
    
    candidate = {'bedrooms': 3, 'bathrooms': 2, 'property_type': 'House'}
    vision = {'bedrooms': 3, 'bathrooms': 2, 'property_type': 'House'}
    
    # Full match
    score = calculate_visual_features_score(candidate, vision)
    print(f"  Full match: {score} (expected 100)")
    
    # Partial match
    vision = {'bedrooms': 3, 'bathrooms': 1, 'property_type': 'House'}
    score = calculate_visual_features_score(candidate, vision)
    print(f"  Partial match: {score} (expected 50)")
    
    # No match
    vision = {'bedrooms': 1, 'bathrooms': 1, 'property_type': 'Apartment'}
    score = calculate_visual_features_score(candidate, vision)
    print(f"  No match: {score} (expected 0)")
    print()

def test_multi_signal_scoring():
    """Test complete multi-signal scoring"""
    print("Testing complete multi-signal scoring...")
    
    # Set up test data
    scraped_coordinates = (40.7128, -74.0060)
    
    ocr_data = {
        'house_numbers': ['123'],
        'street_names': ['Main St'],
        'suggested_address': '123 Main St, New York, NY'
    }
    
    nlp_data = {
        'street_names': [{'street_name': 'Main Street', 'confidence': 90}],
        'hoa_names': [{'hoa_name': 'Downtown Manhattan'}],
        'pois': [{'poi_name': 'Central Park'}]
    }
    
    geocode_result = {
        'formatted_address': '123 Main Street, New York, NY',
        'location': {'lat': 40.7130, 'lng': -74.0062},
        'location_type': 'ROOFTOP'
    }
    
    vision_features = {
        'bedrooms': 2,
        'bathrooms': 1,
        'property_type': 'Apartment'
    }
    
    # Test scoring
    result = calculate_multi_signal_score(
        candidate_address='123 Main Street, New York, NY',
        scraped_coordinates=scraped_coordinates,
        ocr_data=ocr_data,
        nlp_data=nlp_data,
        geocode_result=geocode_result,
        vision_features=vision_features
    )
    
    print(f"  Address: {result['address']}")
    print(f"  Overall Score: {result['overall_score']}")
    print(f"  Confidence Level: {result['confidence_level']}")
    print(f"  Evidence: {result['evidence']}")
    print("  Component Scores:")
    for component, score in result['component_scores'].items():
        weight = result['weights'][component]
        print(f"    {component}: {score:.1f} (weight: {weight*100:.0f}%)")
    print()

def test_select_best_address():
    """Test best address selection"""
    print("Testing best address selection...")
    
    scraped_data = {
        'address': '100 Broadway, New York, NY',
        'latitude': 40.7128,
        'longitude': -74.0060,
        'city': 'New York',
        'state': 'NY'
    }
    
    ocr_data = {
        'house_numbers': ['123'],
        'street_names': ['Main Street'],
        'suggested_address': '123 Main Street, New York, NY'
    }
    
    nlp_data = {
        'street_names': [{'street_name': 'Main Street', 'confidence': 85}],
        'hoa_names': [{'hoa_name': 'Manhattan Downtown'}]
    }
    
    result = select_best_address(
        scraped_data=scraped_data,
        ocr_data=ocr_data,
        nlp_data=nlp_data
    )
    
    print(f"  Selected Address: {result['selected_address']}")
    print(f"  Confidence Score: {result['confidence_score']:.1f}%")
    print(f"  Confidence Level: {result['confidence_level']}")
    print(f"  Evidence Used: {result['evidence']}")
    print(f"  Number of Candidates: {len(result['all_candidates'])}")
    
    if result['all_candidates']:
        print("\n  Top 3 Candidates:")
        for i, candidate in enumerate(result['all_candidates'][:3], 1):
            print(f"    {i}. {candidate['address'][:50]}... (score: {candidate['overall_score']:.1f})")
    print()

def main():
    """Run all tests"""
    print("=" * 60)
    print("Multi-Signal Scorer Test Suite")
    print("=" * 60)
    print()
    
    test_proximity_score()
    test_location_type_score()
    test_house_number_score()
    test_street_name_score()
    test_hoa_poi_score()
    test_visual_features_score()
    test_multi_signal_scoring()
    test_select_best_address()
    
    print("=" * 60)
    print("All tests completed!")
    print("=" * 60)

if __name__ == "__main__":
    main()