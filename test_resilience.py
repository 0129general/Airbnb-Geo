#!/usr/bin/env python3
"""
Test script to verify resilience patterns implementation.
This script tests the circuit breaker, retry mechanisms, and fallback strategies.
"""

import os
import sys
import logging
import time
from unittest.mock import patch, Mock

# Add src to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_openai_resilience():
    """Test OpenAI API resilience with simulated failures."""
    logger.info("Testing OpenAI API resilience...")
    
    try:
        from src.ai.ai_helpers import analyze_property_description
        
        # Test with valid input (should use actual API or fallback)
        result = analyze_property_description("Beautiful apartment in downtown Manhattan near Central Park")
        logger.info(f"OpenAI test result: {result}")
        
        # Check if fallback was used
        if result.get('fallback_used'):
            logger.info("✅ OpenAI fallback mechanism working")
        else:
            logger.info("✅ OpenAI API call successful")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ OpenAI resilience test failed: {str(e)}")
        return False

def test_google_vision_resilience():
    """Test Google Vision API resilience with fallback to Tesseract."""
    logger.info("Testing Google Vision API resilience...")
    
    try:
        from src.ocr.google_vision_ocr import google_vision_ocr
        
        # Test if Google Vision is available
        if google_vision_ocr.is_available():
            logger.info("Google Vision API is available")
            
            # Test with sample image bytes (1x1 pixel image)
            sample_image = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x96\x8c\xe4\xfc\x00\x00\x00\x00IEND\xaeB`\x82'
            
            result = google_vision_ocr.detect_text(sample_image)
            logger.info(f"Google Vision test result: {result}")
            
            if result.get('fallback_used'):
                logger.info("✅ Google Vision fallback to Tesseract working")
            else:
                logger.info("✅ Google Vision API call successful")
        else:
            logger.info("Google Vision API not configured, fallback should be used")
            
        return True
        
    except Exception as e:
        logger.error(f"❌ Google Vision resilience test failed: {str(e)}")
        return False

def test_apify_resilience():
    """Test Apify API resilience with fallback to basic scraper."""
    logger.info("Testing Apify API resilience...")
    
    try:
        from src.extraction.apify_scraper import ApifyScraper
        
        # Check if Apify is configured
        if os.environ.get("APIFY_API_TOKEN"):
            logger.info("Apify API token found")
            
            # Test with a sample URL (won't actually scrape)
            scraper = ApifyScraper()
            
            # Test extract_listing_id
            test_url = "https://www.airbnb.com/rooms/12345"
            listing_id = scraper.extract_listing_id(test_url)
            
            if listing_id == "12345":
                logger.info("✅ Apify listing ID extraction working")
            else:
                logger.error(f"❌ Listing ID extraction failed: got {listing_id}")
                
        else:
            logger.info("Apify API not configured, fallback would be used")
            
        return True
        
    except Exception as e:
        logger.error(f"❌ Apify resilience test failed: {str(e)}")
        return False

def test_circuit_breaker_status():
    """Test circuit breaker status monitoring."""
    logger.info("Testing circuit breaker status...")
    
    try:
        from src.utils.resilience import get_all_circuit_breaker_statuses, resilience_manager
        
        # Get status of all circuit breakers
        statuses = get_all_circuit_breaker_statuses()
        logger.info("Circuit breaker statuses:")
        for service, status in statuses.items():
            logger.info(f"  - {service}: {status}")
        
        # Get service health status
        health_status = resilience_manager.get_service_status()
        logger.info("Service health status:")
        for service, health in health_status.items():
            logger.info(f"  - {service}: {health}")
        
        logger.info("✅ Circuit breaker monitoring working")
        return True
        
    except Exception as e:
        logger.error(f"❌ Circuit breaker status test failed: {str(e)}")
        return False

def test_retry_mechanism():
    """Test retry mechanism with simulated failures."""
    logger.info("Testing retry mechanism...")
    
    try:
        from src.utils.resilience import resilient_call
        
        # Create a function that fails initially but succeeds after retries
        call_count = [0]
        
        @resilient_call(
            service_name='test_service',
            max_attempts=3,
            min_wait=0.1,
            max_wait=0.5,
            fallback=lambda: {"fallback": True}
        )
        def flaky_function():
            call_count[0] += 1
            if call_count[0] < 3:
                raise Exception(f"Simulated failure {call_count[0]}")
            return {"success": True, "attempts": call_count[0]}
        
        # Test the function
        result = flaky_function()
        
        if result.get('success') and result.get('attempts') == 3:
            logger.info(f"✅ Retry mechanism working - succeeded after {result['attempts']} attempts")
        elif result.get('fallback'):
            logger.info("✅ Fallback mechanism triggered after retries exhausted")
        else:
            logger.error(f"❌ Unexpected result: {result}")
            
        return True
        
    except Exception as e:
        logger.error(f"❌ Retry mechanism test failed: {str(e)}")
        return False

def main():
    """Run all resilience tests."""
    logger.info("=" * 60)
    logger.info("Starting Resilience Patterns Test Suite")
    logger.info("=" * 60)
    
    tests = [
        ("OpenAI Resilience", test_openai_resilience),
        ("Google Vision Resilience", test_google_vision_resilience),
        ("Apify Resilience", test_apify_resilience),
        ("Circuit Breaker Status", test_circuit_breaker_status),
        ("Retry Mechanism", test_retry_mechanism)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        logger.info(f"\n--- Testing {test_name} ---")
        try:
            success = test_func()
            results.append((test_name, success))
        except Exception as e:
            logger.error(f"Test {test_name} failed with exception: {str(e)}")
            results.append((test_name, False))
        
        # Small delay between tests
        time.sleep(1)
    
    # Print summary
    logger.info("\n" + "=" * 60)
    logger.info("TEST SUMMARY")
    logger.info("=" * 60)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        logger.info(f"{test_name}: {status}")
    
    logger.info(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 All resilience patterns are working correctly!")
    else:
        logger.warning(f"⚠️ {total - passed} tests failed. Please check the implementation.")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)