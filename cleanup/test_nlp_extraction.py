#!/usr/bin/env python3
"""
Test script for NLP extraction functionality
Tests the extraction of street names, HOA names, and POIs from property descriptions
"""

import json
from nlp_extractor import (
    extract_street_names, 
    extract_hoa_names, 
    extract_pois, 
    extract_nlp_location_data
)

def test_street_extraction():
    """Test street name extraction"""
    print("\n=== Testing Street Name Extraction ===\n")
    
    test_texts = [
        "Beautiful home located on Main Street near downtown area.",
        "This property sits at the corner of Oak Avenue and Maple Drive.",
        "Just off Pacific Coast Highway, this beach house offers stunning views.",
        "Located on prestigious 5th Avenue with easy access to shops.",
        "Nestled on quiet Willow Lane in the heart of the neighborhood.",
        "Property situated at North Beach Boulevard near the pier.",
        "Walk to restaurants on Washington Street and enjoy the nightlife.",
    ]
    
    for text in test_texts:
        print(f"Text: {text}")
        streets = extract_street_names(text)
        if streets:
            for street in streets[:3]:  # Show top 3
                print(f"  - {street['street_name']} (confidence: {street['confidence']}%)")
        else:
            print("  No streets found")
        print()

def test_hoa_extraction():
    """Test HOA/community name extraction"""
    print("\n=== Testing HOA/Community Name Extraction ===\n")
    
    test_texts = [
        "Located in the exclusive Sunset Hills Community with 24/7 security.",
        "This home is in Ocean View Estates, a gated neighborhood.",
        "Part of the prestigious Harbor Village development.",
        "Situated within The Pines at Mountain Creek subdivision.",
        "Located in the sought-after Riverside Gardens HOA.",
        "This property is in Lakeside Manor, a private community.",
        "Enjoy living in the beautiful Green Valley Villas complex.",
    ]
    
    for text in test_texts:
        print(f"Text: {text}")
        hoas = extract_hoa_names(text)
        if hoas:
            for hoa in hoas[:3]:  # Show top 3
                print(f"  - {hoa['hoa_name']} ({hoa['type']}) - confidence: {hoa['confidence']}%")
        else:
            print("  No HOAs/communities found")
        print()

def test_poi_extraction():
    """Test POI extraction"""
    print("\n=== Testing POI Extraction ===\n")
    
    test_texts = [
        "Just 5 minutes from Central Park and 10 minutes walk to Times Square.",
        "Located near the beach with restaurants and shops within walking distance.",
        "Only 2 miles from LAX Airport and close to Santa Monica Pier.",
        "Walking distance to UCLA campus and Westwood Village shopping center.",
        "Near Disney World theme park, just 15 minutes drive.",
        "Close to Stanford University and downtown Palo Alto restaurants.",
        "Steps from the beach and adjacent to the Marina del Rey harbor.",
    ]
    
    for text in test_texts:
        print(f"Text: {text}")
        pois = extract_pois(text)
        if pois:
            for poi in pois[:3]:  # Show top 3
                print(f"  - {poi['poi_name']} ({poi['type']}) - {poi['distance']} - confidence: {poi['confidence']}%")
        else:
            print("  No POIs found")
        print()

def test_full_description():
    """Test with a full property description"""
    print("\n=== Testing Full Property Description ===\n")
    
    description = """
    Welcome to this stunning beachfront property located on prestigious Ocean Drive in the 
    exclusive Seashore Estates community. This beautiful home is just a 5-minute walk from 
    Main Street's vibrant dining scene and only 10 minutes from Santa Monica Pier.
    
    Nestled in the heart of Pacific Palisades, you'll be minutes from Palisades Village 
    shopping center and close to renowned Will Rogers State Beach. The property sits on a 
    quiet section of Sunset Boulevard, offering both privacy and convenience.
    
    The home is part of the gated Riviera Homeowners Association, featuring 24/7 security, 
    private beach access, and resort-style amenities. You're just 20 minutes from LAX Airport 
    and 15 minutes from UCLA campus, making this an ideal location for professionals and 
    families alike.
    
    Enjoy morning walks to the nearby Palisades Park, grab coffee at the local Starbucks 
    on Montana Avenue, or dine at the exclusive Nobu restaurant just 2 miles away. This 
    property offers the perfect blend of luxury coastal living and urban convenience.
    """
    
    print("Description:")
    print(description[:300] + "...\n")
    
    # Extract all NLP data
    nlp_data = extract_nlp_location_data(description)
    
    print(f"Overall NLP Confidence: {nlp_data['overall_confidence']}%\n")
    
    print("Extracted Street Names:")
    for street in nlp_data['street_names'][:5]:
        print(f"  - {street['street_name']} (confidence: {street['confidence']}%)")
    
    print("\nExtracted HOA/Communities:")
    for hoa in nlp_data['hoa_names'][:5]:
        print(f"  - {hoa['hoa_name']} (confidence: {hoa['confidence']}%)")
    
    print("\nExtracted POIs:")
    for poi in nlp_data['pois'][:5]:
        print(f"  - {poi['poi_name']} ({poi['type']}) - {poi['distance']} - confidence: {poi['confidence']}%")
    
    print("\nExtraction Summary:")
    print(json.dumps(nlp_data['extraction_summary'], indent=2))

def test_edge_cases():
    """Test edge cases and empty inputs"""
    print("\n=== Testing Edge Cases ===\n")
    
    # Test empty text
    print("Testing empty text:")
    result = extract_nlp_location_data("")
    print(f"  Result: {result['extraction_summary']}")
    
    # Test text with no location information
    print("\nTesting text with no location info:")
    result = extract_nlp_location_data("This is a beautiful property with modern amenities.")
    print(f"  Streets found: {len(result['street_names'])}")
    print(f"  HOAs found: {len(result['hoa_names'])}")
    print(f"  POIs found: {len(result['pois'])}")
    
    # Test text with ambiguous patterns
    print("\nTesting ambiguous text:")
    text = "It feels like Main Street but it's actually very quiet."
    streets = extract_street_names(text)
    if streets:
        print(f"  Found: {streets[0]['street_name']} with confidence {streets[0]['confidence']}%")
        print(f"  (Should have lower confidence due to 'feels like')")

def main():
    """Run all tests"""
    print("=" * 60)
    print("NLP EXTRACTION TEST SUITE")
    print("=" * 60)
    
    test_street_extraction()
    test_hoa_extraction()
    test_poi_extraction()
    test_full_description()
    test_edge_cases()
    
    print("\n" + "=" * 60)
    print("All tests completed successfully!")
    print("=" * 60)

if __name__ == "__main__":
    main()