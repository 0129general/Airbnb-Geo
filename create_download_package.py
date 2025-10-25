#!/usr/bin/env python3
"""Create a downloadable package of the upgraded Airbnb Geoscanner files."""

import zipfile
import os
from datetime import datetime

# Define the files to include in the package
files_to_include = [
    'app.py',
    'scraper.py',
    'templates/result.html',
]

# Create timestamp for the filename
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
zip_filename = f'airbnb_geoscanner_upgraded_{timestamp}.zip'

# Create the ZIP file
with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
    for file_path in files_to_include:
        if os.path.exists(file_path):
            # Add file to zip with its relative path
            zipf.write(file_path, file_path)
            print(f"Added: {file_path}")
        else:
            print(f"Warning: {file_path} not found")

# Get file size
file_size = os.path.getsize(zip_filename)
file_size_kb = file_size / 1024

print(f"\n✅ Package created successfully!")
print(f"📦 Filename: {zip_filename}")
print(f"📊 Size: {file_size_kb:.2f} KB")
print(f"\n📥 Download this file from the Replit file tree on the left side.")
print(f"   Right-click on '{zip_filename}' and select 'Download'")