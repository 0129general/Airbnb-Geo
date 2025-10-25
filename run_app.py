#!/usr/bin/env python
"""
Run the application with proper gunicorn configuration for longer timeouts.
This wrapper ensures proper handling of long-running Apify and OpenAI API calls.
"""
import os
import sys
import subprocess

# Ensure the timeout is sufficient for Apify + Vision analysis
if __name__ == "__main__":
    # Run gunicorn with the configuration file
    cmd = [
        "gunicorn",
        "-c", "gunicorn_config.py",
        "main:app"
    ]
    
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        sys.exit(0)
    except Exception as e:
        print(f"Error running gunicorn: {e}", file=sys.stderr)
        sys.exit(1)