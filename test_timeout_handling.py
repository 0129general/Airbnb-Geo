#!/usr/bin/env python3
"""
Test script to verify the timeout handling in vision_analyzer.py
"""

import time
import logging
from vision_analyzer import extract_address_from_visual_context

# Configure logging to see detailed output
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def test_timeout_handling():
    """Test that the vision analyzer properly handles timeouts"""
    
    # Sample photo URLs for testing
    test_photos = [
        "https://example.com/photo1.jpg",
        "https://example.com/photo2.jpg", 
        "https://example.com/photo3.jpg",
        "https://example.com/photo4.jpg",
        "https://example.com/photo5.jpg"
    ]
    
    print("\n" + "="*60)
    print("Testing Vision Analyzer Timeout Handling")
    print("="*60 + "\n")
    
    start_time = time.time()
    
    try:
        # Call the function with test data
        result = extract_address_from_visual_context(
            photos=test_photos,
            known_coords=(40.7128, -74.0060)  # Sample NYC coords
        )
        
        elapsed = time.time() - start_time
        
        print(f"\n✓ Function completed in {elapsed:.2f} seconds")
        
        # Check if it completed within our 10-second timeout
        if elapsed < 10.5:  # Allow 0.5s buffer for shutdown
            print("✓ Completed within the 10-second timeout window")
        else:
            print(f"⚠ WARNING: Took {elapsed:.2f}s, exceeding 10-second target")
        
        # Check results structure
        if "visual_analysis" in result:
            print("✓ Visual analysis results present")
        if "tesseract_ocr" in result:
            print("✓ Tesseract OCR results present")
        if "google_vision_ocr" in result:
            print("✓ Google Vision OCR results present")
        
        print(f"\nOCR Confidence: {result.get('ocr_confidence', 0)}%")
        print(f"Final Address Confidence: {result.get('final_address_confidence', 0)}%")
        
        if result.get("suggested_address"):
            print(f"Suggested Address: {result['suggested_address']}")
        
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\n✗ Function failed after {elapsed:.2f} seconds")
        print(f"Error: {str(e)}")
        return False
    
    print("\n" + "="*60)
    print("Test Complete")
    print("="*60 + "\n")
    
    return True

if __name__ == "__main__":
    success = test_timeout_handling()
    exit(0 if success else 1)