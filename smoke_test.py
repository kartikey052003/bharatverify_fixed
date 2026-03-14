import requests
from PIL import Image, ImageDraw, ImageFont
import io
import os

# Create a test Aadhaar-like image
img = Image.new('RGB', (600, 400), color='white')
draw = ImageDraw.Draw(img)
draw.text((50, 50),  'Government of India', fill='black')
draw.text((50, 100), 'Unique Identification Authority of India', fill='black')
draw.text((50, 150), 'Name: Ramesh Kumar', fill='black')
draw.text((50, 200), 'DOB: 15/08/1990', fill='black')
draw.text((50, 250), 'Gender: MALE', fill='black')
draw.text((50, 300), 'Aadhaar: 2345 6789 0123', fill='black')

buf = io.BytesIO()
img.save(buf, format='JPEG')
buf.seek(0)

resp = requests.post(
  'http://localhost:8000/api/upload/document',
  data={'application_id': 'TEST-HACKATHON-001', 'document_type_hint': 'aadhaar'},
  files={'file': ('test_aadhaar.jpg', buf, 'image/jpeg')},
  timeout=120
)

print('Status code:', resp.status_code)
data = resp.json()
if 'document_id' in data:
    print('Pipeline SUCCESS')
    print('Document ID:', data['document_id'])
    print('Status:', data['status'])
    if 'report' in data and 'extraction' in data['report']:
        print('Fields extracted:', list(data['report']['extraction']['fields'].keys()))
    if 'report' in data and 'compression' in data['report']:
        print('Compression ratio:', data['report']['compression']['compression_ratio'], 'x')
else:
    print('Pipeline FAILED:', data)
