#!/usr/bin/env python3
"""
Test Apify API connection and actor run
"""
import os
import requests
import json
import time

# Get API token
api_token = os.environ.get("APIFY_API_TOKEN")
if not api_token:
    print("ERROR: APIFY_API_TOKEN not found")
    exit(1)

print(f"✓ API Token found (length: {len(api_token)})")

# Test basic API connection
print("\n1. Testing API connection...")
url = f"https://api.apify.com/v2/acts?token={api_token}&limit=1"
response = requests.get(url)
print(f"   Status: {response.status_code}")
if response.status_code == 200:
    print("   ✓ API connection successful")
else:
    print(f"   ✗ API error: {response.text}")
    exit(1)

# Test the specific actor
print("\n2. Testing tri_angle/airbnb-scraper actor...")
actor_id = "tri_angle~airbnb-scraper"
actor_url = f"https://api.apify.com/v2/acts/{actor_id}?token={api_token}"
response = requests.get(actor_url)
print(f"   Status: {response.status_code}")
if response.status_code == 200:
    actor_info = response.json()
    print(f"   ✓ Actor found: {actor_info.get('data', {}).get('name', 'Unknown')}")
    versions = actor_info.get('data', {}).get('versions')
    if isinstance(versions, dict):
        print(f"   Latest version: {versions.get('latest', {}).get('versionNumber', 'Unknown')}")
    else:
        print(f"   Versions info: {type(versions)}")
else:
    print(f"   ✗ Actor not found: {response.text}")

# Try running the actor with minimal input
print("\n3. Running actor with test URL...")
listing_url = "https://www.airbnb.com/rooms/1302891853935819700"

# Try different input formats
input_formats = [
    # Format 1: Direct URL in startUrls
    {
        "name": "startUrls format",
        "input": {
            "startUrls": [listing_url],
            "maxListings": 1
        }
    },
    # Format 2: Object with url property
    {
        "name": "startUrls with object",
        "input": {
            "startUrls": [{"url": listing_url}],
            "maxListings": 1
        }
    },
    # Format 3: Simple URL list
    {
        "name": "simple URLs",
        "input": {
            "urls": [listing_url]
        }
    }
]

for format_test in input_formats:
    print(f"\n   Testing {format_test['name']}...")
    
    run_url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={api_token}"
    response = requests.post(run_url, json=format_test["input"])
    
    if response.status_code == 201:
        run_data = response.json()
        run_id = run_data.get("data", {}).get("id")
        print(f"   ✓ Actor run started: {run_id}")
        
        # Wait for completion (max 30 seconds)
        print("   Waiting for completion...")
        for i in range(15):
            time.sleep(2)
            status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={api_token}"
            status_response = requests.get(status_url)
            if status_response.status_code == 200:
                status_data = status_response.json()
                status = status_data.get("data", {}).get("status")
                print(f"   Status: {status}")
                
                if status == "SUCCEEDED":
                    # Get results
                    dataset_url = f"https://api.apify.com/v2/actor-runs/{run_id}/dataset/items?token={api_token}"
                    results_response = requests.get(dataset_url)
                    if results_response.status_code == 200:
                        results = results_response.json()
                        print(f"   ✓ Got {len(results)} results")
                        if results:
                            print(f"   First result keys: {list(results[0].keys())[:10]}")
                            break
                    else:
                        print(f"   ✗ Failed to get results: {results_response.status_code}")
                        break
                elif status in ["FAILED", "ABORTED", "TIMED-OUT"]:
                    # Get error logs
                    log_url = f"https://api.apify.com/v2/actor-runs/{run_id}/log?token={api_token}"
                    log_response = requests.get(log_url, headers={"Accept": "text/plain"})
                    if log_response.status_code == 200:
                        log_text = log_response.text
                        # Find error in logs
                        lines = log_text.split('\n')
                        error_lines = [l for l in lines if 'ERROR' in l or 'error' in l][-5:]
                        print(f"   ✗ Actor failed. Last error lines:")
                        for line in error_lines:
                            print(f"      {line[:200]}")
                    break
        break  # Only test the first successful format
    else:
        print(f"   ✗ Failed to start: {response.status_code}")
        print(f"   Error: {response.text[:200]}")

print("\n✅ Test complete!")