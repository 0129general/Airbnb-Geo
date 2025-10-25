#!/usr/bin/env python3
"""
Simple test script to verify the real estate search integration
"""

import requests
import json

# Test URL
test_airbnb_url = "https://www.airbnb.com/rooms/1302989420085179012"

# Test the extract endpoint
def test_extract_endpoint():
    url = "http://localhost:5000/extract"
    data = {"airbnb_url": test_airbnb_url}
    
    print(f"Testing with URL: {test_airbnb_url}")
    print("Sending POST request to /extract...")
    
    try:
        response = requests.post(url, data=data, allow_redirects=False)
        
        if response.status_code == 200:
            print("✅ Success! Received HTML response")
            
            # Check if key sections are present in the response
            html_content = response.text
            
            checks = [
                ("Real Estate Database Verification" in html_content, "Real Estate Database section"),
                ("Property Features Analysis" in html_content or "visual_analysis_results" in html_content, "Property Features section"),
                ("Web Search Results" in html_content or "Google Search Results" in html_content, "Web Search Results section"),
                ("Location Information" in html_content, "Location Information section"),
            ]
            
            for check, name in checks:
                if check:
                    print(f"✅ Found: {name}")
                else:
                    print(f"❌ Missing: {name}")
                    
        elif response.status_code == 302:
            print(f"⚠️ Redirect detected to: {response.headers.get('Location')}")
            print("This might indicate an error or missing data")
        else:
            print(f"❌ Error: Status code {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to the server at http://localhost:5000")
        print("Make sure the Flask application is running")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    test_extract_endpoint()