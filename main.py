"""
Main entry point for Airbnb Location Verifier
"""
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from src.core.app import app
from src.config import config

if __name__ == "__main__":
    print(f"""
    ╔══════════════════════════════════════════════╗
    ║     Airbnb Location Verifier v1.0.0         ║
    ║     Starting Flask application...            ║
    ╚══════════════════════════════════════════════════╝
    
    Configuration:
    - Debug Mode: {config.DEBUG}
    - AI Features: {config.ENABLE_AI_FEATURES}
    - Google Vision: {config.ENABLE_GOOGLE_VISION}
    - Real Estate Search: {config.ENABLE_REAL_ESTATE_SEARCH}
    """)
    
    app.run(host="0.0.0.0", port=5000, debug=config.DEBUG)