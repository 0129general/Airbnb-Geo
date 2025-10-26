#!/usr/bin/env python3
"""Test Google Vision OCR with new credentials"""

import os
import sys
import json
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def test_google_vision():
    """Test Google Vision API with new credentials"""
    
    # Check if credentials are available
    creds_json = os.environ.get('GOOGLE_APPLICATION_CREDENTIALS_JSON')
    if not creds_json:
        logger.error("GOOGLE_APPLICATION_CREDENTIALS_JSON not found in environment")
        return False
    
    try:
        # Parse credentials
        creds = json.loads(creds_json)
        logger.info(f"✅ Credentials loaded successfully")
        logger.info(f"   Project ID: {creds.get('project_id', 'Not found')}")
        logger.info(f"   Service Account: {creds.get('client_email', 'Not found')}")
        
        # Import and test Google Vision
        from src.ocr.google_vision_ocr import GoogleVisionOCR
        
        ocr = GoogleVisionOCR()
        if ocr.is_available():
            logger.info("✅ Google Vision client initialized successfully")
            
            # Test with a sample image URL
            test_url = "https://via.placeholder.com/300x200/000000/FFFFFF?text=TEST+123"
            logger.info(f"Testing with sample image: {test_url}")
            
            image_bytes = ocr.download_image_bytes(test_url)
            if image_bytes:
                logger.info("✅ Image downloaded successfully")
                
                # Try to detect text
                try:
                    result = ocr.detect_text(image_bytes)
                    logger.info(f"✅ OCR completed successfully")
                    logger.info(f"   Detected text: {result.get('full_text', 'No text detected')}")
                    logger.info(f"   House numbers found: {result.get('house_numbers', [])}")
                    return True
                except Exception as e:
                    logger.error(f"❌ OCR failed: {str(e)}")
                    return False
            else:
                logger.error("❌ Failed to download test image")
                return False
        else:
            logger.error("❌ Google Vision client not available")
            return False
            
    except json.JSONDecodeError as e:
        logger.error(f"❌ Invalid JSON credentials: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"❌ Unexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_google_vision()
    sys.exit(0 if success else 1)