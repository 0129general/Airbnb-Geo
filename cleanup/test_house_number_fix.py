#!/usr/bin/env python3
"""
Test script to verify the house number parsing bug is fixed.
This script tests the exact scenario from the bug report.
"""

import logging
from vision_analyzer import extract_address_components, normalize_ocr_text
from address_normalizer import parse_address_components as parse_address

# Configure logging to see debug output
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s:%(name)s:%(message)s')

def test_standalone_number():
    """Test that standalone numbers are correctly identified as house numbers."""
    print("\n" + "="*60)
    print("TEST 1: Standalone number '109'")
    print("="*60)
    
    # Test the parse_address function directly
    result = parse_address("109")
    print(f"\nparse_address('109') returns:")
    print(f"  house_number: {result['house_number']}")
    print(f"  street_name: {result['street_name']}")
    assert result['house_number'] == '109', f"Expected house_number='109', got {result['house_number']}"
    assert result['street_name'] is None, f"Expected street_name=None, got {result['street_name']}"
    print("✓ PASS: Standalone '109' correctly identified as house number")
    
def test_ocr_extracted_text():
    """Test the exact scenario from the bug report."""
    print("\n" + "="*60)
    print("TEST 2: OCR extracted text scenario")
    print("="*60)
    
    # Simulate OCR output that contains "house number 109 on front facade"
    # The vision analyzer would have already extracted "109" from this text
    ocr_texts = ["109", "Williams", "Street"]  # Simulating extracted components
    
    print(f"\nInput texts: {ocr_texts}")
    
    # Test extract_address_components
    result = extract_address_components(ocr_texts)
    
    print(f"\nextract_address_components result:")
    print(f"  house_numbers: {result['house_numbers']}")
    print(f"  street_names: {result['street_names']}")
    
    # Verify the fix
    assert '109' in result['house_numbers'], f"Expected '109' in house_numbers, got {result['house_numbers']}"
    assert '109' not in str(result['street_names']), f"'109' should NOT be in street_names, got {result['street_names']}"
    
    print("✓ PASS: '109' correctly placed in house_numbers, not in street_names")
    
def test_full_address_parsing():
    """Test that full addresses still work correctly."""
    print("\n" + "="*60)
    print("TEST 3: Full address parsing")
    print("="*60)
    
    # Test with a complete address
    full_address = "109 Williams Street"
    result = parse_address(full_address)
    
    print(f"\nparse_address('{full_address}') returns:")
    print(f"  house_number: {result['house_number']}")
    print(f"  street_name: {result['street_name']}")
    print(f"  street_type: {result['street_type']}")
    
    assert result['house_number'] == '109', f"Expected house_number='109', got {result['house_number']}"
    assert result['street_name'] == 'Williams', f"Expected street_name='Williams', got {result['street_name']}"
    assert result['street_type'] == 'St', f"Expected street_type='St', got {result['street_type']}"
    
    print("✓ PASS: Full address correctly parsed")
    
def test_mixed_ocr_texts():
    """Test with various OCR text patterns."""
    print("\n" + "="*60)
    print("TEST 4: Mixed OCR text patterns")
    print("="*60)
    
    # Test various patterns that might come from OCR
    test_cases = [
        (["123A"], "house number with letter suffix"),
        (["456", "Main", "St"], "number followed by street name"),
        (["Apt", "5", "789", "Oak", "Avenue"], "apartment number and house number"),
    ]
    
    for texts, description in test_cases:
        print(f"\nTesting: {description}")
        print(f"  Input: {texts}")
        result = extract_address_components(texts)
        print(f"  house_numbers: {result['house_numbers']}")
        print(f"  street_names: {result['street_names']}")
        
        # Check that pure numbers are in house_numbers
        for text in texts:
            if text.strip().replace('A', '').replace('B', '').replace('C', '').isdigit():
                if len(text) <= 5:  # Reasonable house number length
                    assert any(text in str(num) for num in result['house_numbers']), \
                        f"Expected '{text}' to be in house_numbers"
    
    print("✓ PASS: Various OCR patterns handled correctly")

def main():
    """Run all tests."""
    print("\n" + "#"*60)
    print("# TESTING HOUSE NUMBER PARSING FIX")
    print("#"*60)
    
    try:
        test_standalone_number()
        test_ocr_extracted_text()
        test_full_address_parsing()
        test_mixed_ocr_texts()
        
        print("\n" + "="*60)
        print("🎉 ALL TESTS PASSED! The bug is fixed!")
        print("="*60)
        print("\nSummary:")
        print("✓ Standalone numbers like '109' are now correctly identified as house numbers")
        print("✓ OCR-extracted house numbers stay in the house_numbers field")
        print("✓ Full addresses continue to parse correctly")
        print("✓ The fix handles various OCR text patterns")
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        raise

if __name__ == "__main__":
    main()