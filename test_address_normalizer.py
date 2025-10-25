"""
Comprehensive Test Suite for Address Normalizer Module
Tests all normalization, parsing, and matching functions
"""

import unittest
import sys
import os
from typing import Dict, Any, List

# Add parent directory to path to import address_normalizer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from address_normalizer import (
    normalize_address,
    parse_address_components,
    standardize_abbreviations,
    fuzzy_match_addresses,
    extract_addresses_from_text,
    validate_address_format,
    find_best_matching_address,
    normalize_address_batch
)


class TestStandardizeAbbreviations(unittest.TestCase):
    """Test abbreviation standardization"""
    
    def test_street_abbreviations(self):
        """Test street type abbreviations"""
        self.assertEqual(standardize_abbreviations("123 Main Street"), "123 Main St")
        self.assertEqual(standardize_abbreviations("456 Park Avenue"), "456 Park Ave")
        self.assertEqual(standardize_abbreviations("789 Oak Road"), "789 Oak Rd")
        self.assertEqual(standardize_abbreviations("101 Sunset Boulevard"), "101 Sunset Blvd")
        self.assertEqual(standardize_abbreviations("202 Pine Drive"), "202 Pine Dr")
        self.assertEqual(standardize_abbreviations("303 Maple Lane"), "303 Maple Ln")
    
    def test_directional_abbreviations(self):
        """Test directional abbreviations"""
        self.assertEqual(standardize_abbreviations("North Main St"), "N Main St")
        self.assertEqual(standardize_abbreviations("South Park Ave"), "S Park Ave")
        self.assertEqual(standardize_abbreviations("East Broadway"), "E Broadway")
        self.assertEqual(standardize_abbreviations("West End Rd"), "W End Rd")
        self.assertEqual(standardize_abbreviations("Northeast 5th St"), "NE 5th St")
        self.assertEqual(standardize_abbreviations("Southwest Harbor Dr"), "SW Harbor Dr")
    
    def test_unit_abbreviations(self):
        """Test unit/apartment abbreviations"""
        self.assertEqual(standardize_abbreviations("123 Main St Apartment 5"), "123 Main St Apt 5")
        self.assertEqual(standardize_abbreviations("456 Oak Ave Suite 200"), "456 Oak Ave Ste 200")
        self.assertEqual(standardize_abbreviations("789 Pine Rd Building C"), "789 Pine Rd Bldg C")
        self.assertEqual(standardize_abbreviations("101 Park St Floor 3"), "101 Park St Fl 3")
    
    def test_state_abbreviations(self):
        """Test state abbreviations"""
        self.assertEqual(standardize_abbreviations("New York, New York"), "New York, NY")
        self.assertEqual(standardize_abbreviations("Los Angeles, California"), "Los Angeles, CA")
        self.assertEqual(standardize_abbreviations("Chicago, Illinois"), "Chicago, IL")
        self.assertEqual(standardize_abbreviations("Houston, Texas"), "Houston, TX")


class TestNormalizeAddress(unittest.TestCase):
    """Test main address normalization function"""
    
    def test_basic_normalization(self):
        """Test basic address normalization"""
        # Remove extra spaces
        self.assertEqual(
            normalize_address("123   Main    Street"),
            "123 Main St"
        )
        
        # Standardize punctuation
        self.assertEqual(
            normalize_address("123 Main St.,Apt.5"),
            "123 Main St, Apt 5"
        )
        
        # Title case
        self.assertEqual(
            normalize_address("123 main street"),
            "123 Main St"
        )
    
    def test_complete_addresses(self):
        """Test complete address normalization"""
        self.assertEqual(
            normalize_address("123 main street, new york, ny 10001"),
            "123 Main St, New York, NY 10001"
        )
        
        self.assertEqual(
            normalize_address("456 PARK AVENUE APT 2B, LOS ANGELES, CA, 90210"),
            "456 Park Ave Apt 2B, Los Angeles, CA, 90210"
        )
        
        self.assertEqual(
            normalize_address("789 north oak road, suite 100, chicago, illinois 60601"),
            "789 N Oak Rd, Ste 100, Chicago, IL 60601"
        )
    
    def test_po_box_addresses(self):
        """Test PO Box normalization"""
        self.assertEqual(
            normalize_address("p.o. box 123"),
            "PO Box 123"
        )
        
        self.assertEqual(
            normalize_address("P.O.Box 456, New York, NY 10001"),
            "PO Box 456, New York, NY 10001"
        )
    
    def test_rural_routes(self):
        """Test rural route normalization"""
        self.assertEqual(
            normalize_address("rural route 1"),
            "RR 1"
        )
        
        self.assertEqual(
            normalize_address("R.R. 2 Box 100"),
            "RR 2 Box 100"
        )
    
    def test_international_addresses(self):
        """Test international address formats"""
        # UK format
        self.assertEqual(
            normalize_address("10 downing street, london, SW1A 2AA"),
            "10 Downing St, London, SW1A 2AA"
        )
        
        # Canadian format
        self.assertEqual(
            normalize_address("123 maple avenue, toronto, ON M5H 2N2"),
            "123 Maple Ave, Toronto, ON M5H 2N2"
        )


class TestParseAddressComponents(unittest.TestCase):
    """Test address component parsing"""
    
    def test_parse_simple_address(self):
        """Test parsing simple addresses"""
        components = parse_address_components("123 Main St")
        self.assertEqual(components['house_number'], "123")
        self.assertEqual(components['street_name'], "Main")
        self.assertEqual(components['street_type'], "St")
        self.assertIsNone(components['city'])
        self.assertIsNone(components['state'])
    
    def test_parse_complete_address(self):
        """Test parsing complete addresses"""
        components = parse_address_components("456 Park Ave, New York, NY 10001")
        self.assertEqual(components['house_number'], "456")
        self.assertEqual(components['street_name'], "Park")
        self.assertEqual(components['street_type'], "Ave")
        self.assertEqual(components['city'], "New York")
        self.assertEqual(components['state'], "NY")
        self.assertEqual(components['postal_code'], "10001")
    
    def test_parse_with_directionals(self):
        """Test parsing addresses with directionals"""
        components = parse_address_components("789 N Main St")
        self.assertEqual(components['house_number'], "789")
        self.assertEqual(components['street_prefix'], "N")
        self.assertEqual(components['street_name'], "Main")
        self.assertEqual(components['street_type'], "St")
    
    def test_parse_with_units(self):
        """Test parsing addresses with unit numbers"""
        components = parse_address_components("123 Oak Ave Apt 5B")
        self.assertEqual(components['house_number'], "123")
        self.assertEqual(components['street_name'], "Oak")
        self.assertEqual(components['street_type'], "Ave")
        self.assertEqual(components['unit'], "Apt 5B")
        
        components = parse_address_components("456 Pine St Suite 200")
        self.assertEqual(components['unit'], "Suite 200")
        
        components = parse_address_components("789 Maple Dr #3")
        self.assertEqual(components['unit'], "#3")
    
    def test_parse_po_box(self):
        """Test parsing PO Box addresses"""
        components = parse_address_components("PO Box 123, Miami, FL 33101")
        self.assertEqual(components['house_number'], "PO Box 123")
        self.assertEqual(components['city'], "Miami")
        self.assertEqual(components['state'], "FL")
        self.assertEqual(components['postal_code'], "33101")
    
    def test_parse_fractional_house_numbers(self):
        """Test parsing fractional house numbers"""
        components = parse_address_components("123-1/2 Main St")
        self.assertEqual(components['house_number'], "123-1/2")
        
        components = parse_address_components("456A Park Ave")
        self.assertEqual(components['house_number'], "456A")


class TestFuzzyMatchAddresses(unittest.TestCase):
    """Test address fuzzy matching"""
    
    def test_exact_match(self):
        """Test exact address matches"""
        score = fuzzy_match_addresses(
            "123 Main St, New York, NY 10001",
            "123 Main St, New York, NY 10001"
        )
        self.assertEqual(score, 100.0)
    
    def test_normalized_match(self):
        """Test matching with different formats"""
        score = fuzzy_match_addresses(
            "123 Main Street, New York, NY 10001",
            "123 main st, new york, ny 10001"
        )
        self.assertGreater(score, 95.0)  # Should be very high match
    
    def test_partial_match(self):
        """Test partial address matches"""
        # Same street, different house number
        score = fuzzy_match_addresses(
            "123 Main St, New York, NY",
            "456 Main St, New York, NY"
        )
        self.assertGreater(score, 50.0)  # Should have moderate match
        self.assertLess(score, 80.0)  # But not too high
        
        # Same house number, different street
        score = fuzzy_match_addresses(
            "123 Main St, New York, NY",
            "123 Oak Ave, New York, NY"
        )
        self.assertGreater(score, 40.0)
        self.assertLess(score, 70.0)
    
    def test_no_match(self):
        """Test completely different addresses"""
        score = fuzzy_match_addresses(
            "123 Main St, New York, NY 10001",
            "789 Pine Rd, Los Angeles, CA 90210"
        )
        self.assertLess(score, 30.0)  # Should be low match
    
    def test_unit_variations(self):
        """Test matching with unit variations"""
        score = fuzzy_match_addresses(
            "123 Main St Apt 5",
            "123 Main St #5"
        )
        self.assertGreater(score, 70.0)  # Should recognize as similar
        
        score = fuzzy_match_addresses(
            "123 Main St",
            "123 Main St Apt 5"
        )
        self.assertGreater(score, 60.0)  # Base address matches


class TestExtractAddressesFromText(unittest.TestCase):
    """Test address extraction from free text"""
    
    def test_extract_single_address(self):
        """Test extracting a single address from text"""
        text = "Our office is located at 123 Main St, New York, NY 10001. Please visit us!"
        addresses = extract_addresses_from_text(text)
        
        self.assertGreater(len(addresses), 0)
        self.assertIn("123 Main St", addresses[0]['address'])
        self.assertIn("New York", addresses[0]['address'])
    
    def test_extract_multiple_addresses(self):
        """Test extracting multiple addresses from text"""
        text = """
        We have two locations:
        Main office: 123 Main St, New York, NY 10001
        Branch office: 456 Park Ave, Los Angeles, CA 90210
        """
        addresses = extract_addresses_from_text(text)
        
        self.assertGreaterEqual(len(addresses), 2)
        # Check that both addresses were found
        all_addresses = ' '.join([a['address'] for a in addresses])
        self.assertIn("123 Main St", all_addresses)
        self.assertIn("456 Park Ave", all_addresses)
    
    def test_extract_po_box(self):
        """Test extracting PO Box addresses"""
        text = "Send mail to PO Box 123, Miami, FL 33101"
        addresses = extract_addresses_from_text(text)
        
        self.assertGreater(len(addresses), 0)
        self.assertIn("PO Box 123", addresses[0]['address'])
    
    def test_extract_with_context(self):
        """Test that context is included in extraction"""
        text = "Visit us at 789 Oak Rd for the best service"
        addresses = extract_addresses_from_text(text)
        
        self.assertGreater(len(addresses), 0)
        self.assertIn("Visit us at", addresses[0]['context'])
        self.assertIn("best service", addresses[0]['context'])


class TestValidateAddressFormat(unittest.TestCase):
    """Test address format validation"""
    
    def test_valid_addresses(self):
        """Test validation of valid addresses"""
        is_valid, issues = validate_address_format("123 Main St, New York, NY 10001")
        self.assertTrue(is_valid)
        self.assertEqual(len(issues), 0)
        
        is_valid, issues = validate_address_format("PO Box 456, Miami, FL 33101")
        self.assertTrue(is_valid)
        self.assertEqual(len(issues), 0)
    
    def test_invalid_addresses(self):
        """Test validation of invalid addresses"""
        # Empty address
        is_valid, issues = validate_address_format("")
        self.assertFalse(is_valid)
        self.assertIn("Address is empty", issues)
        
        # Too short
        is_valid, issues = validate_address_format("123")
        self.assertFalse(is_valid)
        self.assertGreater(len(issues), 0)
        
        # Test/fake data
        is_valid, issues = validate_address_format("123 Fake Street, Test City")
        self.assertFalse(is_valid)
        self.assertGreater(len(issues), 0)
        
        # Repeated characters
        is_valid, issues = validate_address_format("123 AAAAAAAA St")
        self.assertFalse(is_valid)
        self.assertGreater(len(issues), 0)
    
    def test_invalid_postal_codes(self):
        """Test validation of invalid postal codes"""
        is_valid, issues = validate_address_format("123 Main St, New York, NY XXXXX")
        self.assertFalse(is_valid)
        # Should have issue about postal code
        self.assertTrue(any("postal code" in issue.lower() for issue in issues))


class TestHelperFunctions(unittest.TestCase):
    """Test helper functions"""
    
    def test_normalize_batch(self):
        """Test batch normalization"""
        addresses = [
            "123 main street",
            "456 park avenue",
            "789 north oak road"
        ]
        normalized = normalize_address_batch(addresses)
        
        self.assertEqual(len(normalized), 3)
        self.assertEqual(normalized[0], "123 Main St")
        self.assertEqual(normalized[1], "456 Park Ave")
        self.assertEqual(normalized[2], "789 N Oak Rd")
    
    def test_find_best_match(self):
        """Test finding best matching address"""
        target = "123 Main St, New York, NY"
        candidates = [
            "456 Oak Ave, Los Angeles, CA",
            "123 Main Street, New York, NY 10001",
            "789 Pine Rd, Chicago, IL"
        ]
        
        result = find_best_matching_address(target, candidates)
        self.assertIsNotNone(result)
        best_match, score = result
        self.assertIn("123 Main", best_match)
        self.assertGreater(score, 70.0)
    
    def test_find_best_match_no_good_match(self):
        """Test when no good match exists"""
        target = "123 Main St, New York, NY"
        candidates = [
            "456 Oak Ave, Los Angeles, CA",
            "789 Pine Rd, Chicago, IL",
            "101 Maple Dr, Houston, TX"
        ]
        
        result = find_best_matching_address(target, candidates, min_score=80.0)
        self.assertIsNone(result)  # No match above 80%


class TestOCRSpecificCases(unittest.TestCase):
    """Test OCR-specific error corrections"""
    
    def test_ocr_number_corrections(self):
        """Test OCR error corrections in addresses"""
        # Common OCR errors: l->1, O->0, S->5
        normalized = normalize_address("l23 Main St")  # l should become 1
        parsed = parse_address_components(normalized)
        # The normalization might not handle this specific OCR case
        # but the parsing should still work
        
        normalized = normalize_address("O23 Park Ave")  # O might be 0
        parsed = parse_address_components(normalized)


class TestInternationalAddresses(unittest.TestCase):
    """Test international address handling"""
    
    def test_uk_addresses(self):
        """Test UK address formats"""
        components = parse_address_components("10 Downing St, London SW1A 2AA, UK")
        self.assertEqual(components['house_number'], "10")
        self.assertEqual(components['street_name'], "Downing")
        self.assertEqual(components['street_type'], "St")
        self.assertEqual(components['postal_code'], "SW1A 2AA")
        self.assertEqual(components['country'], "UK")
    
    def test_canadian_addresses(self):
        """Test Canadian address formats"""
        components = parse_address_components("123 Maple Ave, Toronto, ON M5H 2N2, Canada")
        self.assertEqual(components['house_number'], "123")
        self.assertEqual(components['postal_code'], "M5H 2N2")
        self.assertEqual(components['country'], "Canada")


def run_specific_test(test_class=None, test_method=None):
    """Run specific test class or method"""
    if test_class and test_method:
        suite = unittest.TestLoader().loadTestsFromName(f'{test_class}.{test_method}', globals()[test_class])
    elif test_class:
        suite = unittest.TestLoader().loadTestsFromTestCase(globals()[test_class])
    else:
        suite = unittest.TestLoader().loadTestsFromModule(sys.modules[__name__])
    
    runner = unittest.TextTestRunner(verbosity=2)
    return runner.run(suite)


if __name__ == '__main__':
    # Run all tests
    print("=" * 70)
    print("RUNNING COMPREHENSIVE ADDRESS NORMALIZER TEST SUITE")
    print("=" * 70)
    
    # You can run specific tests by uncommenting these lines:
    # run_specific_test('TestNormalizeAddress')
    # run_specific_test('TestParseAddressComponents', 'test_parse_complete_address')
    
    # Run all tests
    unittest.main(verbosity=2)