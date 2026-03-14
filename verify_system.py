import requests
import json

print("\n=== BHARATVERIFY SYSTEM CHECK ===\n")

# Verify Backend
try:
    r = requests.get('http://localhost:8000/api/health', timeout=5)
    print("✓ Backend health:", r.status_code)
    data = r.json()
    print("  Status:", data.get('status'))
    print("  Version:", data.get('version'))
    print("  Service:", data.get('service'))
except Exception as e:
    print("✗ Backend error:", e)

print()

# Verify Frontend
try:
    r = requests.get('http://localhost:5173', timeout=5)
    print("✓ Frontend accessible:", r.status_code)
    if '<title>' in r.text:
        title = r.text.split('<title>')[1].split('</title>')[0]
        print("  Title:", title)
    if 'root' in r.text:
        print("  React root found: ✓")
except Exception as e:
    print("✗ Frontend error:", e)

print("\n=== OPEN BROWSER ===")
print("Frontend: http://localhost:5173")
print("API Docs: http://localhost:8000/api/docs")
print("Backend: http://localhost:8000/api/health")
