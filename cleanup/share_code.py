#!/usr/bin/env python3
"""
Create a shareable HTML file with all project code
"""
import os
import html
from datetime import datetime

def create_shareable_html():
    """Create an HTML file with all project code"""
    
    # Files to include
    python_files = [
        'app.py', 'main.py', 'models.py', 'scraper.py',
        'vision_analyzer.py', 'google_vision_ocr.py', 'tesseract_ocr.py',
        'nlp_extractor.py', 'multi_signal_scorer.py', 'address_normalizer.py',
        'real_estate_searcher.py', 'ai_helpers.py', 'streetview_matcher.py',
        'background_worker.py', 'apify_scraper.py'
    ]
    
    # Start HTML
    html_content = """<!DOCTYPE html>
<html>
<head>
    <title>Airbnb Location Verifier - Complete Code</title>
    <style>
        body { font-family: monospace; margin: 20px; background: #f5f5f5; }
        .file { margin: 20px 0; background: white; padding: 15px; border-radius: 5px; }
        .filename { background: #333; color: white; padding: 10px; margin: -15px -15px 15px -15px; }
        pre { background: #f8f8f8; padding: 15px; overflow-x: auto; border: 1px solid #ddd; }
        .copy-btn { background: #4CAF50; color: white; padding: 8px 15px; border: none; cursor: pointer; float: right; }
        .copy-btn:hover { background: #45a049; }
    </style>
</head>
<body>
    <h1>Airbnb Location Verifier - Complete Project Code</h1>
    <p>Generated: """ + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + """</p>
    <hr>
"""
    
    # Add each file
    for filename in python_files:
        if os.path.exists(filename):
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                html_content += f"""
    <div class="file">
        <div class="filename">
            {filename}
            <button class="copy-btn" onclick="copyCode('{filename.replace('.', '_')}')">Copy</button>
        </div>
        <pre id="{filename.replace('.', '_')}">{html.escape(content)}</pre>
    </div>
"""
            except Exception as e:
                print(f"Error reading {filename}: {e}")
    
    # Add requirements.txt
    if os.path.exists('requirements.txt'):
        with open('requirements.txt', 'r') as f:
            content = f.read()
        html_content += f"""
    <div class="file">
        <div class="filename">
            requirements.txt
            <button class="copy-btn" onclick="copyCode('requirements_txt')">Copy</button>
        </div>
        <pre id="requirements_txt">{html.escape(content)}</pre>
    </div>
"""
    
    # Add JavaScript for copy functionality
    html_content += """
    <script>
    function copyCode(elementId) {
        var text = document.getElementById(elementId).innerText;
        navigator.clipboard.writeText(text).then(function() {
            alert('Code copied to clipboard!');
        }, function(err) {
            // Fallback for older browsers
            var textArea = document.createElement("textarea");
            textArea.value = text;
            document.body.appendChild(textArea);
            textArea.select();
            document.execCommand('copy');
            document.body.removeChild(textArea);
            alert('Code copied to clipboard!');
        });
    }
    </script>
</body>
</html>
"""
    
    # Save HTML file
    output_file = 'project_code.html'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"✅ Shareable HTML created: {output_file}")
    print(f"📋 This file contains all your project code with copy buttons")
    print(f"🌐 You can open this in any browser to copy the code")
    
    # Also create a simple text version
    text_content = "AIRBNB LOCATION VERIFIER - COMPLETE CODE\n" + "="*50 + "\n\n"
    
    for filename in python_files:
        if os.path.exists(filename):
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    content = f.read()
                text_content += f"\n{'='*50}\nFILE: {filename}\n{'='*50}\n{content}\n"
            except Exception as e:
                print(f"Error reading {filename}: {e}")
    
    # Save text file
    text_file = 'project_code.txt'
    with open(text_file, 'w', encoding='utf-8') as f:
        f.write(text_content)
    
    print(f"📄 Plain text version created: {text_file}")
    
    return output_file, text_file

if __name__ == "__main__":
    create_shareable_html()