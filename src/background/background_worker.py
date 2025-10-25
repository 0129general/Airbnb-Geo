#!/usr/bin/env python3
"""
Background Worker for Processing Airbnb Verification Jobs

This worker continuously processes queued verification jobs with proper
rate limiting, error handling, and anti-detection mechanisms.
"""

import os
import sys
import logging
import signal
import time
import random
import json
import uuid
import psutil
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

# Add parent directory to path for imports (src directory)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import Flask app and models
from core.app import app, db, vision_analyzer
from core.models import JobQueue, VerificationResult
from extraction.scraper import get_airbnb_location_data
from scoring.multi_signal_scorer import select_best_address

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('worker.log')
    ]
)
logger = logging.getLogger(__name__)

# Worker configuration
WORKER_ID = f"worker_{uuid.uuid4().hex[:8]}"
MIN_DELAY = 30  # Minimum seconds between jobs
MAX_DELAY = 120  # Maximum seconds between jobs
STALE_JOB_TIMEOUT = 30  # Minutes before a job is considered stale
ERROR_BACKOFF_BASE = 60  # Base seconds for exponential backoff
MAX_ERROR_BACKOFF = 600  # Maximum backoff time (10 minutes)
HEARTBEAT_INTERVAL = 60  # Seconds between heartbeat updates

# Global shutdown flag
shutdown_requested = False

def signal_handler(signum, frame):
    """Handle SIGTERM and SIGINT for graceful shutdown."""
    global shutdown_requested
    logger.info(f"Received signal {signum}. Initiating graceful shutdown...")
    shutdown_requested = True

def get_random_delay(min_seconds: int = MIN_DELAY, max_seconds: int = MAX_DELAY) -> float:
    """
    Get a random delay with jitter to avoid patterns.
    
    Args:
        min_seconds: Minimum delay in seconds
        max_seconds: Maximum delay in seconds
        
    Returns:
        Random delay time in seconds with additional jitter
    """
    base_delay = random.uniform(min_seconds, max_seconds)
    jitter = random.uniform(-5, 5)  # Add/subtract up to 5 seconds
    return max(min_seconds, base_delay + jitter)

def is_worker_healthy() -> bool:
    """Check if worker is healthy and can continue processing."""
    try:
        # Check memory usage
        process = psutil.Process()
        memory_percent = process.memory_percent()
        if memory_percent > 80:
            logger.warning(f"High memory usage: {memory_percent:.1f}%")
            return False
        
        # Check if database is accessible
        with app.app_context():
            db.session.execute(db.text("SELECT 1"))
            db.session.commit()
        
        return True
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return False

def process_job_thorough(job: JobQueue) -> Dict[str, Any]:
    """
    Process a job in thorough/deep analysis mode.
    
    Args:
        job: The JobQueue object to process
        
    Returns:
        Dictionary with analysis results
    """
    logger.info(f"[{WORKER_ID}] Processing job {job.job_id} in DEEP mode")
    
    # Get full location data with all extraction methods
    location_data = get_airbnb_location_data(job.airbnb_url)
    
    # Perform visual analysis if photos are available
    visual_analysis_results = None
    if vision_analyzer and location_data.get('photos'):
        try:
            photos_to_analyze = location_data['photos'][:15]  # Analyze up to 15 photos
            logger.info(f"[{WORKER_ID}] Performing visual analysis on {len(photos_to_analyze)} photos")
            
            coords = None
            if location_data.get('latitude') and location_data.get('longitude'):
                coords = (location_data['latitude'], location_data['longitude'])
            
            visual_analysis_results = vision_analyzer(photos_to_analyze, coords)
            
            # Update address if visual analysis found a better one
            if visual_analysis_results and visual_analysis_results.get('suggested_address'):
                confidence = visual_analysis_results.get('final_address_confidence', 0)
                if confidence > 70:
                    location_data['original_address'] = location_data.get('address', 'Unknown')
                    location_data['address'] = visual_analysis_results['suggested_address']
                    location_data['address_source'] = 'visual_analysis'
                    logger.info(f"Updated address from visual analysis: {visual_analysis_results['suggested_address']}")
            
            # Add visual clues to location data
            if visual_analysis_results:
                location_data['visual_clues'] = visual_analysis_results.get('visual_analysis', {})
                location_data['ocr_results'] = visual_analysis_results.get('ocr_summary', {})
                
        except Exception as e:
            logger.error(f"Error in visual analysis: {str(e)}")
    
    # Perform multi-signal scoring if we have multiple address candidates
    if location_data.get('address_candidates'):
        best_address = select_best_address(
            location_data.get('address_candidates', []),
            location_data.get('latitude'),
            location_data.get('longitude')
        )
        if best_address:
            location_data['best_address'] = best_address
            location_data['address'] = best_address['address']
            location_data['address_confidence'] = best_address.get('final_score', 0)
    
    # Add processing metadata
    location_data['processing_mode'] = 'deep'
    location_data['worker_id'] = WORKER_ID
    location_data['processed_at'] = datetime.utcnow().isoformat()
    
    return location_data

def process_job_quick(job: JobQueue) -> Dict[str, Any]:
    """
    Process a job in quick analysis mode (faster, less thorough).
    
    Args:
        job: The JobQueue object to process
        
    Returns:
        Dictionary with analysis results
    """
    logger.info(f"[{WORKER_ID}] Processing job {job.job_id} in QUICK mode")
    
    # Get basic location data without expensive operations
    location_data = get_airbnb_location_data(job.airbnb_url)
    
    # Perform limited visual analysis if photos are available
    if vision_analyzer and location_data.get('photos'):
        try:
            photos_to_analyze = location_data['photos'][:5]  # Only analyze first 5 photos
            logger.info(f"[{WORKER_ID}] Quick visual analysis on {len(photos_to_analyze)} photos")
            
            coords = None
            if location_data.get('latitude') and location_data.get('longitude'):
                coords = (location_data['latitude'], location_data['longitude'])
            
            visual_analysis_results = vision_analyzer(photos_to_analyze, coords)
            
            # Update address only if we have high confidence
            if visual_analysis_results and visual_analysis_results.get('suggested_address'):
                confidence = visual_analysis_results.get('final_address_confidence', 0)
                if confidence > 85:  # Higher threshold for quick mode
                    location_data['address'] = visual_analysis_results['suggested_address']
                    location_data['address_source'] = 'visual_analysis_quick'
                
        except Exception as e:
            logger.warning(f"Skipping visual analysis in quick mode due to error: {e}")
    
    # Add processing metadata
    location_data['processing_mode'] = 'quick'
    location_data['worker_id'] = WORKER_ID
    location_data['processed_at'] = datetime.utcnow().isoformat()
    
    return location_data

def process_single_job(job: JobQueue) -> bool:
    """
    Process a single job from the queue.
    
    Args:
        job: The JobQueue object to process
        
    Returns:
        True if successful, False if failed
    """
    try:
        logger.info(f"[{WORKER_ID}] Starting processing of job {job.job_id} - {job.airbnb_url}")
        start_time = time.time()
        
        # Update job status to processing
        job.last_activity = datetime.utcnow()
        db.session.commit()
        
        # Check if we have a recent cached result
        cached_result = VerificationResult.get_cached(job.airbnb_url, cache_hours=24)
        if cached_result and job.analysis_mode != 'deep':  # Use cache for quick mode only
            logger.info(f"[{WORKER_ID}] Using cached result for {job.airbnb_url}")
            job.mark_completed(cached_result.id)
            return True
        
        # Process based on analysis mode
        if job.analysis_mode == 'deep':
            location_data = process_job_thorough(job)
        else:
            location_data = process_job_quick(job)
        
        # Create verification result
        result = VerificationResult.create_session(
            airbnb_url=job.airbnb_url,
            location_data=location_data
        )
        result.processing_status = 'completed'
        result.processing_completed_at = datetime.utcnow()
        
        db.session.add(result)
        db.session.commit()
        
        # Mark job as completed
        job.mark_completed(result.id)
        
        elapsed_time = time.time() - start_time
        logger.info(f"[{WORKER_ID}] Successfully completed job {job.job_id} in {elapsed_time:.2f} seconds")
        
        # Log some statistics
        address = location_data.get('address', 'Unknown')
        confidence = location_data.get('address_confidence', location_data.get('verification_status', 'Unknown'))
        logger.info(f"[{WORKER_ID}] Result: Address={address}, Confidence={confidence}")
        
        return True
        
    except Exception as e:
        logger.error(f"[{WORKER_ID}] Error processing job {job.job_id}: {str(e)}", exc_info=True)
        job.mark_failed(str(e))
        return False

def cleanup_stale_jobs():
    """Mark stale jobs as failed and allow retries."""
    try:
        with app.app_context():
            count = JobQueue.cleanup_stale_jobs(timeout_minutes=STALE_JOB_TIMEOUT)
            if count > 0:
                logger.info(f"[{WORKER_ID}] Cleaned up {count} stale jobs")
    except Exception as e:
        logger.error(f"[{WORKER_ID}] Error cleaning up stale jobs: {e}")

def worker_heartbeat():
    """Update worker status file for monitoring."""
    try:
        status = {
            'worker_id': WORKER_ID,
            'status': 'running',
            'last_heartbeat': datetime.utcnow().isoformat(),
            'pid': os.getpid(),
            'memory_usage': psutil.Process().memory_percent()
        }
        
        # Write status to file
        status_file = f"/tmp/worker_{WORKER_ID}.status"
        with open(status_file, 'w') as f:
            json.dump(status, f)
            
        logger.debug(f"[{WORKER_ID}] Heartbeat updated")
    except Exception as e:
        logger.warning(f"[{WORKER_ID}] Failed to update heartbeat: {e}")

def main():
    """Main worker loop."""
    logger.info(f"[{WORKER_ID}] Background worker starting...")
    logger.info(f"[{WORKER_ID}] PID: {os.getpid()}")
    logger.info(f"[{WORKER_ID}] Rate limiting: {MIN_DELAY}-{MAX_DELAY} seconds between jobs")
    
    # Set up signal handlers for graceful shutdown
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    consecutive_errors = 0
    last_heartbeat = time.time()
    last_cleanup = time.time()
    
    try:
        while not shutdown_requested:
            try:
                # Update heartbeat periodically
                if time.time() - last_heartbeat > HEARTBEAT_INTERVAL:
                    worker_heartbeat()
                    last_heartbeat = time.time()
                
                # Clean up stale jobs periodically (every 5 minutes)
                if time.time() - last_cleanup > 300:
                    cleanup_stale_jobs()
                    last_cleanup = time.time()
                
                # Check worker health
                if not is_worker_healthy():
                    logger.warning(f"[{WORKER_ID}] Worker health check failed, pausing...")
                    time.sleep(60)
                    continue
                
                # Get next job from queue
                with app.app_context():
                    job = JobQueue.get_next_job(worker_id=WORKER_ID)
                    
                    if not job:
                        logger.debug(f"[{WORKER_ID}] No pending jobs, waiting...")
                        time.sleep(10)  # Wait before checking again
                        continue
                    
                    # Process the job
                    success = process_single_job(job)
                    
                    if success:
                        consecutive_errors = 0
                        # Apply rate limiting
                        delay = get_random_delay()
                        logger.info(f"[{WORKER_ID}] Waiting {delay:.1f} seconds before next job (rate limiting)")
                        time.sleep(delay)
                    else:
                        consecutive_errors += 1
                        # Exponential backoff on errors
                        backoff = min(ERROR_BACKOFF_BASE * (2 ** consecutive_errors), MAX_ERROR_BACKOFF)
                        logger.warning(f"[{WORKER_ID}] Error #{consecutive_errors}, backing off {backoff} seconds")
                        time.sleep(backoff)
                        
                        # If too many consecutive errors, pause longer
                        if consecutive_errors >= 5:
                            logger.error(f"[{WORKER_ID}] Too many consecutive errors, pausing for 5 minutes")
                            time.sleep(300)
                            consecutive_errors = 0
                            
            except KeyboardInterrupt:
                logger.info(f"[{WORKER_ID}] Keyboard interrupt received")
                break
            except Exception as e:
                logger.error(f"[{WORKER_ID}] Unexpected error in worker loop: {e}", exc_info=True)
                time.sleep(30)
                
    finally:
        # Cleanup on shutdown
        logger.info(f"[{WORKER_ID}] Worker shutting down...")
        try:
            # Remove status file
            status_file = f"/tmp/worker_{WORKER_ID}.status"
            if os.path.exists(status_file):
                os.remove(status_file)
        except:
            pass
        logger.info(f"[{WORKER_ID}] Worker stopped")

if __name__ == "__main__":
    main()