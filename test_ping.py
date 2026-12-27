import json, urllib.request, datetime
url="https://example.com"
req=urllib.request.Request(url, headers={"User-Agent":"free-cron-test"})
with urllib.request.urlopen(req, timeout=15) as r:
    body=r.read().decode()[:200]
result={"time_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"status":"ok","sample":body}
open("result.json","w").write(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False))
