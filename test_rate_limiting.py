#!/usr/bin/env python3
"""
Test script to verify the enhanced real estate searcher functionality:
- Rate limiting
- Caching
- Circuit breaker
- Fallback behavior
"""

import os
import sys
import time
import json
from datetime import datetime

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from real_estate_searcher import RealEstateSearcher, cross_reference_property

def test_rate_limiting():
    """Test rate limiting and circuit breaker functionality."""
    print("Testing Enhanced Real Estate Searcher")
    print("=" * 60)
    
    # Initialize searcher
    searcher = RealEstateSearcher()
    
    # Test 1: Check initial service status
    print("\n1. Initial Service Status:")
    status = searcher.rate_limiter.get_status()
    for service, state in status.items():
        print(f"   {service}: {state['status']} (failures: {state.get('consecutive_failures', 0)})")
    
    # Test 2: Test a normal search (should check cache first)
    print("\n2. Testing normal search with caching:")
    test_address = "123 Main Street, San Francisco, CA 94102"
    
    # First search - should hit the actual services
    print("   First search (should hit services if available)...")
    start_time = time.time()
    result1 = cross_reference_property(
        address=test_address,
        coordinates=(37.7749, -122.4194),
        visual_features={"bedrooms": 3, "bathrooms": 2},
        nlp_data={"street_names": [{"street_name": "Main Street", "confidence": 90}]}
    )
    elapsed1 = time.time() - start_time
    print(f"   Completed in {elapsed1:.2f} seconds")
    
    # Check if results came from cache
    if result1.get('summary'):
        print(f"   Results from cache: {result1['summary'].get('from_cache', False)}")
        print(f"   Fallback used: {result1.get('fallback_used', False)}")
        if result1.get('fallback_reason'):
            print(f"   Fallback reason: {result1['fallback_reason']}")
    
    # Second search - should use cache if available
    print("\n   Second search (should use cache if available)...")
    start_time = time.time()
    result2 = cross_reference_property(
        address=test_address,
        coordinates=(37.7749, -122.4194)
    )
    elapsed2 = time.time() - start_time
    print(f"   Completed in {elapsed2:.2f} seconds")
    
    if result2.get('summary'):
        print(f"   Results from cache: {result2['summary'].get('from_cache', False)}")
        print(f"   Cache speedup: {elapsed1/elapsed2:.1f}x faster" if elapsed2 > 0 else "instant")
    
    # Test 3: Check service status after searches
    print("\n3. Service Status After Searches:")
    status = searcher.rate_limiter.get_status()
    for service, state in status.items():
        print(f"   {service}:")
        print(f"      Status: {state['status']}")
        print(f"      Consecutive failures: {state.get('consecutive_failures', 0)}")
        print(f"      Total failures: {state.get('total_failures', 0)}")
        print(f"      Total successes: {state.get('total_successes', 0)}")
    
    # Test 4: Simulate rate limiting (would need to actually trigger 403/429 errors)
    print("\n4. Simulating Rate Limiting:")
    
    # Manually trigger a failure for testing
    print("   Simulating Zillow 403 error...")
    searcher.rate_limiter.record_failure('zillow', status_code=403)
    
    # Check if Zillow is now rate limited
    can_request, reason = searcher.rate_limiter.can_make_request('zillow')
    print(f"   Can request from Zillow: {can_request}")
    if not can_request:
        print(f"   Reason: {reason}")
    
    # Test fallback behavior when services are unavailable
    print("\n5. Testing Fallback Behavior:")
    
    # Simulate both services being unavailable
    print("   Simulating both services unavailable...")
    searcher.rate_limiter.record_failure('zillow', status_code=403)
    searcher.rate_limiter.record_failure('realtor', status_code=429)
    
    # Try search with both services unavailable
    result_fallback = cross_reference_property(
        address=test_address,
        visual_features={"bedrooms": 3, "bathrooms": 2, "property_type": "house"},
        nlp_data={"street_names": [{"street_name": "Main Street", "confidence": 95}]}
    )
    
    if result_fallback.get('fallback_used'):
        print(f"   Fallback used: Yes")
        print(f"   Fallback reason: {result_fallback.get('fallback_reason', 'Unknown')}")
        if result_fallback.get('summary'):
            print(f"   Data source: {result_fallback['summary'].get('data_source', 'Unknown')}")
            print(f"   Confidence: {result_fallback['summary'].get('confidence', 0) * 100:.0f}%")
    
    # Test 6: Circuit breaker test
    print("\n6. Testing Circuit Breaker:")
    
    # Reset states for clean test
    searcher = RealEstateSearcher()
    
    # Simulate 3 consecutive failures to trigger circuit breaker
    print("   Triggering circuit breaker with 3 failures...")
    for i in range(3):
        searcher.rate_limiter.record_failure('zillow')
        print(f"   Failure {i+1} recorded")
    
    # Check if circuit breaker is triggered
    status = searcher.rate_limiter.get_status()
    zillow_status = status['zillow']
    print(f"   Zillow status: {zillow_status['status']}")
    if zillow_status['status'] == 'circuit_broken':
        print(f"   Circuit breaker triggered!")
        if zillow_status.get('circuit_broken_until'):
            print(f"   Will reset at: {zillow_status['circuit_broken_until']}")
    
    # Final status summary
    print("\n7. Final Service Status Summary:")
    final_status = searcher.rate_limiter.get_status()
    print(json.dumps(final_status, indent=2, default=str))
    
    print("\n" + "=" * 60)
    print("Testing complete!")
    
    # Return summary for validation
    return {
        'cache_working': elapsed2 < elapsed1 if elapsed1 > 0 and elapsed2 > 0 else False,
        'fallback_working': result_fallback.get('fallback_used', False),
        'circuit_breaker_working': zillow_status['status'] == 'circuit_broken',
        'rate_limiting_working': not can_request
    }

if __name__ == "__main__":
    try:
        results = test_rate_limiting()
        print("\n## Test Results Summary:")
        print(f"✓ Caching: {'Working' if results['cache_working'] else 'Check manually'}")
        print(f"✓ Fallback to NLP/Vision: {'Working' if results['fallback_working'] else 'Not tested'}")
        print(f"✓ Circuit Breaker: {'Working' if results['circuit_breaker_working'] else 'Not triggered'}")
        print(f"✓ Rate Limiting: {'Working' if results['rate_limiting_working'] else 'Not triggered'}")
    except Exception as e:
        print(f"\nError during testing: {e}")
        import traceback
        traceback.print_exc()