"""
Simple Flask route to download the project zip file
Add this to your app.py or run separately
"""
from flask import Flask, send_file
import zipfile
import os
import io

app = Flask(__name__)

@app.route('/download-project')
def download_project():
    """Create and serve the project zip file for download"""
    
    # Create zip in memory
    zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
        # Add Python files
        for file in os.listdir('.'):
            if file.endswith('.py') and file != 'download_code.py':
                zipf.write(file)
        
        # Add templates
        if os.path.exists('templates'):
            for root, dirs, files in os.walk('templates'):
                for file in files:
                    filepath = os.path.join(root, file)
                    zipf.write(filepath)
        
        # Add static files
        if os.path.exists('static'):
            for root, dirs, files in os.walk('static'):
                for file in files:
                    filepath = os.path.join(root, file)
                    zipf.write(filepath)
        
        # Add other important files
        for file in ['requirements.txt', 'replit.md']:
            if os.path.exists(file):
                zipf.write(file)
    
    # Seek to beginning of buffer
    zip_buffer.seek(0)
    
    return send_file(
        zip_buffer,
        mimetype='application/zip',
        as_attachment=True,
        download_name='airbnb_location_verifier.zip'
    )

@app.route('/')
def index():
    return '''
    <html>
        <body style="font-family: Arial; padding: 40px; text-align: center;">
            <h1>Download Project Code</h1>
            <p>Click the button below to download your Airbnb Location Verifier project as a zip file.</p>
            <br>
            <a href="/download-project" style="
                background-color: #4CAF50;
                color: white;
                padding: 15px 32px;
                text-align: center;
                text-decoration: none;
                display: inline-block;
                font-size: 16px;
                border-radius: 4px;
                cursor: pointer;
            ">Download Project ZIP</a>
        </body>
    </html>
    '''

if __name__ == '__main__':
    print("Starting download server...")
    print("Visit http://0.0.0.0:5001/")
    print("Then click the download button to get your project zip file")
    app.run(host='0.0.0.0', port=5001, debug=False)