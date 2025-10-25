#!/usr/bin/env python3
"""
Test script to verify OCR house number correction is working properly
"""

import logging
from multi_signal_scorer import (
    replace_house_number_in_address,
    generate_address_candidates,
    select_best_address,
    calculate_house_number_score
)

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def test_replace_house_number():
    """Test the replace_house_number_in_address function"""
    print("\n=== Testing replace_house_number_in_address ===")
    
    # Test case 1: Replace existing house number
    address1 = "119 Williams St, Santa Rosa Beach, FL 32459"
    new_num1 = "109"
    result1 = replace_house_number_in_address(address1, new_num1)
    print(f"Input: {address1}")
    print(f"New number: {new_num1}")
    print(f"Result: {result1}")
    assert result1 == "109 Williams St, Santa Rosa Beach, FL 32459", f"Expected '109 Williams St...', got '{result1}'"
    print("✓ Test 1 passed")
    
    # Test case 2: Handle address without house number
    address2 = "Williams St, Santa Rosa Beach, FL 32459"
    new_num2 = "109"
    result2 = replace_house_number_in_address(address2, new_num2)
    print(f"\nInput: {address2}")
    print(f"New number: {new_num2}")
    print(f"Result: {result2}")
    assert result2 == "109 Williams St, Santa Rosa Beach, FL 32459", f"Expected '109 Williams St...', got '{result2}'"
    print("✓ Test 2 passed")
    
    # Test case 3: Handle complex house number
    address3 = "123-A Main St, City, ST"
    new_num3 = "456-B"
    result3 = replace_house_number_in_address(address3, new_num3)
    print(f"\nInput: {address3}")
    print(f"New number: {new_num3}")
    print(f"Result: {result3}")
    assert result3 == "456-B Main St, City, ST", f"Expected '456-B Main St...', got '{result3}'"
    print("✓ Test 3 passed")
    
def test_ocr_house_number_extraction():
    """Test OCR house number scoring with new format"""
    print("\n\n=== Testing OCR House Number Scoring ===")
    
    # Simulate OCR data with high confidence house number
    ocr_data = {
        'ocr_address_data': {
            'house_numbers': [
                {'text': '109', 'confidence': 95, 'location': 'front facade'}
            ],
            'confidence_scores': {
                'house_numbers': 95,
                'street_signs': 0,
                'mailbox_text': 0,
                'building_markers': 0
            }
        }
    }
    
    # Test exact match with high confidence
    score1 = calculate_house_number_score('109', ocr_data)
    print(f"Candidate: '109', OCR detected: '109' (confidence: 95%)")
    print(f"Score: {score1}")
    assert score1 >= 95, f"Expected score >= 95 for exact match with high confidence, got {score1}"
    print("✓ High confidence exact match test passed")
    
    # Test wrong number with high confidence OCR
    score2 = calculate_house_number_score('119', ocr_data)
    print(f"\nCandidate: '119', OCR detected: '109' (confidence: 95%)")
    print(f"Score: {score2}")
    assert score2 < 50, f"Expected low score for non-match, got {score2}"
    print("✓ Non-match test passed")
    
def test_generate_candidates_with_ocr():
    """Test that generate_address_candidates creates OCR-corrected candidates"""
    print("\n\n=== Testing Address Candidate Generation with OCR ===")
    
    scraped_data = {
        'address': '119 Williams St, Santa Rosa Beach, FL 32459',
        'city': 'Santa Rosa Beach',
        'state': 'FL',
        'latitude': 30.3960,
        'longitude': -86.2288
    }
    
    ocr_data = {
        'ocr_address_data': {
            'house_numbers': [
                {'text': '109', 'confidence': 95, 'location': 'front facade'}
            ],
            'confidence_scores': {
                'house_numbers': 95,
                'street_signs': 0,
                'mailbox_text': 0,
                'building_markers': 0
            }
        }
    }
    
    candidates = generate_address_candidates(scraped_data, ocr_data, None, None)
    
    print("Generated candidates:")
    for i, candidate in enumerate(candidates, 1):
        print(f"  {i}. {candidate}")
    
    # Check if OCR-corrected address is in candidates
    expected_corrected = "109 Williams St, Santa Rosa Beach, FL 32459"
    assert any(expected_corrected in candidate for candidate in candidates), \
        f"Expected to find OCR-corrected address '{expected_corrected}' in candidates"
    
    print(f"\n✓ OCR-corrected address found in candidates!")
    
    # The OCR-corrected address should be early in the list (high priority)
    for i, candidate in enumerate(candidates[:3]):
        if expected_corrected in candidate:
            print(f"✓ OCR-corrected address is high priority (position {i+1})")
            break

def test_full_scoring_with_high_confidence_ocr():
    """Test the full address selection with high-confidence OCR"""
    print("\n\n=== Testing Full Address Selection with High-Confidence OCR ===")
    
    scraped_data = {
        'address': '119 Williams St, Santa Rosa Beach, FL 32459',
        'city': 'Santa Rosa Beach',
        'state': 'FL',
        'latitude': 30.3960,
        'longitude': -86.2288
    }
    
    ocr_data = {
        'ocr_address_data': {
            'house_numbers': [
                {'text': '109', 'confidence': 95, 'location': 'front facade'}
            ],
            'confidence_scores': {
                'house_numbers': 95,
                'street_signs': 0,
                'mailbox_text': 0,
                'building_markers': 0
            }
        }
    }
    
    result = select_best_address(scraped_data, ocr_data, None, None, real_estate_enabled=False)
    
    print(f"Selected address: {result['selected_address']}")
    print(f"Confidence score: {result['confidence_score']:.1f}%")
    print(f"Confidence level: {result['confidence_level']}")
    
    # The selected address should have house number 109, not 119
    assert '109' in result['selected_address'], \
        f"Expected '109' in selected address, got: {result['selected_address']}"
    assert '119' not in result['selected_address'], \
        f"Should not have '119' in selected address, got: {result['selected_address']}"
    
    print("\n✓ HIGH CONFIDENCE OCR CORRECTLY REPLACED HOUSE NUMBER!")
    print("✓ Bug fix verified: OCR-detected '109' correctly replaces '119' in the address")
    
    # Show all candidates with scores for debugging
    print("\nAll candidates with scores:")
    for candidate in result.get('all_candidates', [])[:5]:
        print(f"  - {candidate['address']}: {candidate['overall_score']:.1f}")

if __name__ == "__main__":
    print("=" * 60)
    print("Testing OCR House Number Correction Fix")
    print("=" * 60)
    
    try:
        test_replace_house_number()
        test_ocr_house_number_extraction()
        test_generate_candidates_with_ocr()
        test_full_scoring_with_high_confidence_ocr()
        
        print("\n" + "=" * 60)
        print("✓✓✓ ALL TESTS PASSED! ✓✓✓")
        print("The OCR house number correction is working correctly!")
        print("=" * 60)
        
    except AssertionError as e:
        print(f"\n✗ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()