import json
import urllib.error
import urllib.request

URL = "http://127.0.0.1:8000/public/parse-allergy-note"
codes = []
for _ in range(65):
    req = urllib.request.Request(
        URL,
        data=json.dumps({"text": "no onion"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as r:
            codes.append(r.status)
    except urllib.error.HTTPError as e:
        codes.append(e.code)
print(codes.count(200), "ok,", codes.count(429), "blocked")