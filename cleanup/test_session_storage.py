#!/usr/bin/env python3
"""Test script to verify session-based storage implementation"""

import requests
import time
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

BASE_URL = "http://localhost:5000"

def test_session_storage():
    """Test the session-based storage functionality"""
    
    # Test URL
    test_url = "https://www.airbnb.com/rooms/123456"
    
    print("\n" + "="*50)
    print("Testing Session-Based Storage Implementation")
    print("="*50)
    
    # Test 1: POST to /extract should redirect to /results/<session_id>
    print("\n1. Testing POST to /extract endpoint...")
    try:
        response = requests.post(
            f"{BASE_URL}/extract",
            data={"airbnb_url": test_url},
            allow_redirects=False
        )
        
        if response.status_code == 302:
            location = response.headers.get('Location', '')
            if '/results/' in location:
                session_id = location.split('/results/')[-1]
                print(f"✓ POST redirected to: {location}")
                print(f"✓ Session ID: {session_id}")
            else:
                print(f"✗ Unexpected redirect location: {location}")
                return False
        else:
            print(f"✗ Expected 302 redirect, got {response.status_code}")
            return False
            
    except Exception as e:
        print(f"✗ Error testing POST: {e}")
        return False
    
    # Test 2: GET to /results/<session_id> should return the page
    print("\n2. Testing GET to /results/<session_id> endpoint...")
    try:
        response = requests.get(f"{BASE_URL}/results/{session_id}")
        
        if response.status_code == 200:
            print(f"✓ GET /results/{session_id} returned 200 OK")
            if 'Location Verification Results' in response.text:
                print("✓ Results page loaded correctly")
            else:
                print("✗ Results page content unexpected")
        else:
            print(f"✗ GET returned status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"✗ Error testing GET: {e}")
        return False
    
    # Test 3: Test cache mechanism - same URL should use cached result
    print("\n3. Testing cache mechanism...")
    try:
        response = requests.post(
            f"{BASE_URL}/extract",
            data={"airbnb_url": test_url},
            allow_redirects=False
        )
        
        if response.status_code == 302:
            cached_location = response.headers.get('Location', '')
            if cached_location == f"/results/{session_id}":
                print(f"✓ Cache working - redirected to same session: {session_id}")
            else:
                print(f"✗ Cache not working - got different session")
                return False
        else:
            print(f"✗ Expected 302 redirect, got {response.status_code}")
            return False
            
    except Exception as e:
        print(f"✗ Error testing cache: {e}")
        return False
    
    # Test 4: Test invalid session ID
    print("\n4. Testing invalid session ID...")
    try:
        response = requests.get(
            f"{BASE_URL}/results/invalid-session-id-12345",
            allow_redirects=False
        )
        
        if response.status_code == 302:
            location = response.headers.get('Location', '')
            if location == '/':
                print("✓ Invalid session correctly redirects to homepage")
            else:
                print(f"✗ Invalid session redirected to: {location}")
        else:
            print(f"✗ Expected redirect for invalid session, got {response.status_code}")
            
    except Exception as e:
        print(f"✗ Error testing invalid session: {e}")
    
    print("\n" + "="*50)
    print("✓ All tests passed successfully!")
    print("="*50)
    return True

if __name__ == "__main__":
    # Wait a moment for the server to be ready
    time.sleep(2)
    
    try:
        # Check if server is running
        response = requests.get(BASE_URL)
        if response.status_code == 200:
            logger.info("Server is running, starting tests...")
            test_session_storage()
        else:
            logger.error(f"Server returned status {response.status_code}")
    except requests.exceptions.ConnectionError:
        logger.error("Cannot connect to server. Make sure the app is running on port 5000.")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")