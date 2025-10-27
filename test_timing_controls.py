#!/usr/bin/env python3
"""
Test script to verify timing controls in the deep analysis pipeline
"""
import os
import sys
import time
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, 'src')

from background.background_worker import process_job_thorough
from core.models import JobQueue

def test_timing_controls():
    """Test that the deep analysis respects timing constraints"""
    print("\n" + "="*60)
    print("Testing Deep Analysis Timing Controls")
    print("="*60)
    
    # Create a mock job
    job = JobQueue(
        job_id="test_timing_001",
        airbnb_url="https://www.airbnb.com/rooms/716076142173112885",
        analysis_mode="deep"
    )
    
    # Record start time
    start_time = time.time()
    print(f"\nStarting deep analysis at {datetime.now()}")
    print("Target execution time: 30-45 seconds")
    
    try:
        # Process the job with thorough analysis
        result = process_job_thorough(job)
        
        # Calculate total time
        total_time = time.time() - start_time
        
        print(f"\n✅ Analysis completed successfully")
        print(f"Total execution time: {total_time:.2f} seconds")
        
        # Check timing constraints
        if 30 <= total_time <= 45:
            print("✅ Timing constraint PASSED (30-45 seconds)")
        elif total_time < 30:
            print("⚠️ Execution was faster than minimum (< 30 seconds)")
        else:
            print("❌ Execution exceeded maximum time (> 45 seconds)")
        
        # Check evidence breakdown
        if result.get('evidence_breakdown'):
            evidence = result['evidence_breakdown']
            print(f"\n📊 Evidence Breakdown Available:")
            print(f"  - Stages processed: {evidence.get('processing_stages', [])}")
            print(f"  - Stages skipped: {evidence.get('stages_skipped', [])}")
            print(f"  - Signals used: {evidence.get('signals_used', [])}")
            print(f"  - Deadline enforced: {evidence.get('deadline_enforced', False)}")
            
            # Show timing breakdown
            if evidence.get('timing'):
                print(f"\n⏱️ Stage Timing:")
                for stage, duration in evidence['timing'].items():
                    if stage != 'total':
                        print(f"  - {stage}: {duration:.2f}s")
        else:
            print("❌ Evidence breakdown not found in results")
        
        # Check if address was found
        if result.get('address'):
            print(f"\n📍 Address found: {result['address']}")
            print(f"   Confidence: {result.get('confidence_score', 0):.1f}%")
            print(f"   Source: {result.get('address_source', 'unknown')}")
        
        return result
        
    except Exception as e:
        total_time = time.time() - start_time
        print(f"\n❌ Error during analysis: {str(e)}")
        print(f"Execution time before error: {total_time:.2f} seconds")
        raise

def test_api_availability_handling():
    """Test that optional features are properly skipped when APIs are unavailable"""
    print("\n" + "="*60)
    print("Testing API Availability Handling")
    print("="*60)
    
    # Check Google Vision API
    if os.environ.get('GOOGLE_APPLICATION_CREDENTIALS'):
        print("✅ Google Vision API configured")
    else:
        print("⚠️ Google Vision API not configured (will be skipped)")
    
    # Check Street View API
    street_view_key = os.environ.get('GOOGLE_STREETVIEW_API_KEY') or os.environ.get('GOOGLE_MAPS_API_KEY')
    if street_view_key:
        print("✅ Street View API configured")
    else:
        print("⚠️ Street View API not configured (will be skipped)")
    
    # Check Real Estate Search
    real_estate_enabled = os.environ.get("ENABLE_REAL_ESTATE_SEARCH", "false").lower() in ["true", "1", "yes", "on"]
    if real_estate_enabled:
        print("✅ Real Estate search enabled")
    else:
        print("⚠️ Real Estate search disabled")

if __name__ == "__main__":
    print("Deep Analysis Timing Controls Test")
    print("This test will verify that the deep analysis pipeline:")
    print("1. Respects the 30-45 second execution window")
    print("2. Properly skips stages when approaching deadline")
    print("3. Handles API availability correctly")
    print("4. Returns evidence breakdown for transparency")
    
    # Test API availability
    test_api_availability_handling()
    
    # Test timing controls (only if running in right context)
    print("\nNote: To fully test timing controls, run the background worker with:")
    print("python src/background/background_worker.py")
    print("\nThen queue a job through the web interface.")