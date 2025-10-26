#!/usr/bin/env python3
"""
Test alternative Apify actors for individual Airbnb listing URLs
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

# Test URL
test_url = "https://www.airbnb.com/rooms/1302891853935819700"
print(f"\nTest URL: {test_url}\n")

# Actors to test
actors_to_test = [
    {
        "id": "tri_angle~airbnb-rooms-urls-scraper",
        "name": "Airbnb Rooms URLs Scraper",
        "description": "Specifically designed for individual room URLs",
        "inputs": [
            # Format 1: Direct URL
            {"urls": [test_url]},
            # Format 2: startUrls with URL object
            {"startUrls": [{"url": test_url}]},
            # Format 3: startUrls with string
            {"startUrls": [test_url]}
        ]
    },
    {
        "id": "red.cars~airbnb-scraper",  
        "name": "Airbnb Scraper Pro",
        "description": "Supports unlimited listing data extraction",
        "inputs": [
            # Format 1: startUrls with object
            {"startUrls": [{"url": test_url}]},
            # Format 2: Direct URL
            {"urls": [test_url]},
            # Format 3: Simple string
            {"startUrls": [test_url]}
        ]
    },
    {
        "id": "curious_coder~airbnb-scraper",
        "name": "Airbnb Scraper (curious_coder)",
        "description": "Complete property details scraper",
        "inputs": [
            # Format 1: startUrls with object
            {"startUrls": [{"url": test_url}], "maxItems": 1},
            # Format 2: Direct URL
            {"urls": [test_url]},
            # Format 3: searchUrls format (their specific format)
            {"searchUrls": [test_url]}
        ]
    }
]

def test_actor(actor_info):
    """Test an actor with different input formats"""
    print(f"\n{'='*60}")
    print(f"Testing: {actor_info['name']}")
    print(f"Actor ID: {actor_info['id']}")
    print(f"Description: {actor_info['description']}")
    print(f"{'='*60}")
    
    # Check if actor exists
    actor_id = actor_info['id']
    actor_url = f"https://api.apify.com/v2/acts/{actor_id}?token={api_token}"
    
    print("\n1. Checking actor availability...")
    response = requests.get(actor_url)
    
    if response.status_code != 200:
        print(f"   ✗ Actor not found or not accessible: {response.status_code}")
        if response.status_code == 404:
            print(f"   Note: Actor might not be available in your region or plan")
        return False
    
    print(f"   ✓ Actor is available")
    
    # Try different input formats
    for i, input_format in enumerate(actor_info['inputs'], 1):
        print(f"\n2. Trying input format {i}: {list(input_format.keys())}")
        
        run_url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={api_token}"
        
        try:
            response = requests.post(run_url, json=input_format, timeout=10)
            
            if response.status_code == 201:
                run_data = response.json()
                run_id = run_data.get("data", {}).get("id")
                
                if not run_id:
                    print(f"   ✗ No run ID returned")
                    continue
                
                print(f"   ✓ Actor run started: {run_id}")
                print(f"   Waiting for completion (max 60 seconds)...")
                
                # Wait for completion
                start_time = time.time()
                max_wait = 60
                check_interval = 2
                
                while time.time() - start_time < max_wait:
                    status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={api_token}"
                    status_response = requests.get(status_url)
                    
                    if status_response.status_code == 200:
                        status_data = status_response.json()
                        status = status_data.get("data", {}).get("status")
                        
                        if status == "SUCCEEDED":
                            # Get results
                            dataset_url = f"https://api.apify.com/v2/actor-runs/{run_id}/dataset/items?token={api_token}"
                            results_response = requests.get(dataset_url)
                            
                            if results_response.status_code == 200:
                                results = results_response.json()
                                print(f"\n   ✓✓✓ SUCCESS! Got {len(results)} results")
                                
                                if results:
                                    result = results[0]
                                    print(f"\n   Result keys: {list(result.keys())[:15]}")
                                    
                                    # Check for important fields
                                    important_fields = ['description', 'name', 'title', 'neighborhood_overview', 
                                                      'transit', 'space', 'amenities', 'photos', 'images']
                                    found_fields = [f for f in important_fields if f in result]
                                    
                                    if found_fields:
                                        print(f"   Found important fields: {found_fields}")
                                    
                                    # Show sample data
                                    if 'description' in result:
                                        desc_len = len(str(result['description']))
                                        print(f"   Description length: {desc_len} chars")
                                        if desc_len > 0:
                                            print(f"   Description preview: {str(result['description'])[:200]}...")
                                    
                                    if 'neighborhood_overview' in result:
                                        neigh_len = len(str(result['neighborhood_overview']))
                                        print(f"   Neighborhood overview length: {neigh_len} chars")
                                    
                                    if 'amenities' in result and isinstance(result['amenities'], list):
                                        print(f"   Amenities count: {len(result['amenities'])}")
                                    
                                    # This format worked!
                                    print(f"\n   🎉 WORKING ACTOR FOUND!")
                                    print(f"   Actor: {actor_info['name']} ({actor_info['id']})")
                                    print(f"   Working input format: {input_format}")
                                    
                                    # Save working config
                                    with open('working_actor_config.json', 'w') as f:
                                        json.dump({
                                            'actor_id': actor_info['id'],
                                            'actor_name': actor_info['name'],
                                            'input_format': input_format,
                                            'sample_result_keys': list(result.keys())
                                        }, f, indent=2)
                                    
                                    return True
                                else:
                                    print(f"   ⚠ Actor succeeded but returned no results")
                            
                            break
                        
                        elif status in ["FAILED", "ABORTED", "TIMED-OUT"]:
                            print(f"   ✗ Actor run failed with status: {status}")
                            
                            # Try to get error logs
                            log_url = f"https://api.apify.com/v2/actor-runs/{run_id}/log?token={api_token}"
                            log_response = requests.get(log_url, headers={"Accept": "text/plain"})
                            
                            if log_response.status_code == 200:
                                log_text = log_response.text
                                error_lines = [l for l in log_text.split('\n') if 'ERROR' in l or 'error' in l][-3:]
                                if error_lines:
                                    print(f"   Last error lines:")
                                    for line in error_lines:
                                        print(f"      {line[:150]}")
                            break
                        
                        else:
                            # Still running
                            elapsed = int(time.time() - start_time)
                            if elapsed % 10 == 0:  # Print every 10 seconds
                                print(f"   Still {status} after {elapsed} seconds...")
                    
                    time.sleep(check_interval)
                
                if time.time() - start_time >= max_wait:
                    print(f"   ✗ Timeout after {max_wait} seconds")
            
            else:
                print(f"   ✗ Failed to start actor: {response.status_code}")
                try:
                    error_data = response.json()
                    if 'error' in error_data:
                        print(f"   Error: {error_data['error'].get('message', error_data['error'])}")
                except:
                    print(f"   Response: {response.text[:200]}")
        
        except Exception as e:
            print(f"   ✗ Exception: {str(e)}")
    
    return False

# Test each actor
working_actor = None
for actor in actors_to_test:
    if test_actor(actor):
        working_actor = actor
        break
    time.sleep(2)  # Small delay between actors

print(f"\n{'='*60}")
if working_actor:
    print(f"✅ SUCCESS! Found working actor: {working_actor['name']}")
    print(f"Check 'working_actor_config.json' for configuration details")
else:
    print(f"⚠️  No suitable Apify actor found for individual listings")
    print(f"Will need to implement generic web scraper solution")
print(f"{'='*60}")