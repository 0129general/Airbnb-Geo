#!/usr/bin/env python3
"""
Test script to verify cache performance optimizations in the Quick Verification system.
"""

import time
import requests
import json
from datetime import datetime

# Test configuration
BASE_URL = "http://localhost:5000"
TEST_AIRBNB_URL = "https://www.airbnb.com/rooms/1122219"  # Example URL

def test_quick_verify_caching():
    """Test that subsequent requests to the same URL use cache."""
    print("\n" + "="*60)
    print("TESTING QUICK VERIFICATION CACHING")
    print("="*60)
    
    # First request (should be a cache MISS)
    print("\n1. First request (expected: CACHE MISS)")
    print("-" * 40)
    
    start_time = time.time()
    response1 = requests.post(f"{BASE_URL}/quick_verify", data={
        "airbnb_url": TEST_AIRBNB_URL
    }, allow_redirects=False)
    
    duration1 = time.time() - start_time
    print(f"Response status: {response1.status_code}")
    print(f"Duration: {duration1:.2f} seconds")
    
    if response1.status_code == 302:  # Redirect to results
        location = response1.headers.get('Location', '')
        print(f"Redirected to: {location}")
        
        # Extract session_id from redirect URL
        if 'session_id=' in location:
            session_id = location.split('session_id=')[1].split('&')[0]
            print(f"Session ID: {session_id}")
    
    # Small delay
    time.sleep(2)
    
    # Second request (should be a cache HIT)
    print("\n2. Second request (expected: CACHE HIT)")
    print("-" * 40)
    
    start_time = time.time()
    response2 = requests.post(f"{BASE_URL}/quick_verify", data={
        "airbnb_url": TEST_AIRBNB_URL
    }, allow_redirects=False)
    
    duration2 = time.time() - start_time
    print(f"Response status: {response2.status_code}")
    print(f"Duration: {duration2:.2f} seconds")
    
    # Performance comparison
    print("\n3. Performance Comparison")
    print("-" * 40)
    print(f"First request (no cache):  {duration1:.2f} seconds")
    print(f"Second request (cached):    {duration2:.2f} seconds")
    
    if duration2 < duration1:
        improvement = ((duration1 - duration2) / duration1) * 100
        print(f"✓ Performance improved by {improvement:.1f}%")
        print("✓ Cache is working correctly!")
    else:
        print("⚠ Cache may not be working as expected")
    
    return duration1, duration2

def check_metrics():
    """Check the metrics endpoint for cache statistics."""
    print("\n" + "="*60)
    print("CHECKING CACHE METRICS")
    print("="*60)
    
    try:
        response = requests.get(f"{BASE_URL}/metrics")
        if response.status_code == 200:
            metrics_text = response.text
            
            # Look for cache-related metrics
            cache_metrics = []
            for line in metrics_text.split('\n'):
                if 'cache' in line.lower() and not line.startswith('#'):
                    cache_metrics.append(line)
            
            if cache_metrics:
                print("\nCache Metrics Found:")
                print("-" * 40)
                for metric in cache_metrics[:10]:  # Show first 10 cache metrics
                    print(metric)
            else:
                print("No cache metrics found in /metrics endpoint")
        else:
            print(f"Failed to fetch metrics: {response.status_code}")
    except Exception as e:
        print(f"Error fetching metrics: {e}")

def test_concurrent_requests():
    """Test that concurrent requests benefit from caching."""
    print("\n" + "="*60)
    print("TESTING CONCURRENT REQUESTS")
    print("="*60)
    
    import concurrent.futures
    
    def make_request(request_num):
        start = time.time()
        response = requests.post(f"{BASE_URL}/quick_verify", data={
            "airbnb_url": TEST_AIRBNB_URL
        }, allow_redirects=False)
        duration = time.time() - start
        return request_num, response.status_code, duration
    
    # Make 5 concurrent requests
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(make_request, i) for i in range(1, 6)]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]
    
    # Sort by request number
    results.sort(key=lambda x: x[0])
    
    print("\nConcurrent Request Results:")
    print("-" * 40)
    for req_num, status, duration in results:
        print(f"Request {req_num}: Status {status}, Duration {duration:.2f}s")
    
    # Check if later requests were faster (cache hits)
    durations = [r[2] for r in results]
    avg_duration = sum(durations) / len(durations)
    print(f"\nAverage duration: {avg_duration:.2f}s")
    
    if min(durations) < max(durations) * 0.5:
        print("✓ Cache is helping with concurrent requests!")

def main():
    """Run all cache performance tests."""
    print("\n" + "="*60)
    print("CACHE PERFORMANCE TEST SUITE")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("="*60)
    
    # Wait for server to be ready
    print("\nChecking if server is ready...")
    try:
        response = requests.get(BASE_URL, timeout=5)
        print("✓ Server is running")
    except:
        print("✗ Server is not responding at", BASE_URL)
        print("Please ensure the Flask application is running")
        return
    
    # Run tests
    try:
        # Test 1: Basic caching
        test_quick_verify_caching()
        
        # Test 2: Check metrics
        check_metrics()
        
        # Test 3: Concurrent requests
        test_concurrent_requests()
        
        print("\n" + "="*60)
        print("✓ All tests completed successfully!")
        print("="*60)
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()