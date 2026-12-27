import json, re, time, datetime, urllib.request, urllib.error
SOURCES=[
 ("Exskill","https://wool.exskill.com/zh"),
 ("LINUX DO 福利","https://linux.do/c/welfare/36.json"),
 ("线报酷","https://new.xianbao.fun"),
 ("OpenRouter 免费模型","https://openrouter.ai/api/v1/models"),
 ("Free for Dev","https://raw.githubusercontent.com/ripienaar/free-for-dev/master/README.md"),
 ("Epic 免费游戏","https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=zh-CN&country=CN&allowCountries=CN"),
]
def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"freebie-radar-patrol/1.0 (read-only; contact via repo)"})
    with urllib.request.urlopen(req,timeout=20) as r:
        return r.status, r.read(3000000).decode("utf-8","ignore")
results=[]
for name,url in SOURCES:
    item={"source":name,"url":url,"status":"unknown","detail":""}
    try:
        code,text=fetch(url)
        item["status"]=f"ok {code}"
        if "OpenRouter" in name:
            data=json.loads(text).get("data",[])
            free=[m["id"] for m in data if m["id"].endswith(":free")]
            item["detail"]=f"免费模型 {len(free)} 个: "+ ", ".join(free[:15])
        elif "LINUX" in name:
            topics=json.loads(text).get("topic_list",{}).get("topics",[])
            item["detail"]="; ".join(t.get("title","") for t in topics[:10])
        elif "Epic" in name:
            data=json.loads(text)
            els=data.get("data",{}).get("Catalog",{}).get("searchStore",{}).get("elements",[])
            names=[]
            for e in els:
                promos=(e.get("promotions") or {}).get("promotionalOffers") or []
                if promos: names.append(e.get("title",""))
            item["detail"]="当前免费: "+(", ".join(names) if names else "未解析到（以官网为准）")
        else:
            clean=re.sub(r"<[^>]+>"," ",text)
            clean=re.sub(r"\s+"," ",clean).strip()
            item["detail"]=clean[:500]
    except Exception as e:
        item["status"]="failed"
        item["detail"]=f"{type(e).__name__}: {e}（如实标注，未核实）"
    results.append(item)
    time.sleep(2)
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
report={"time_utc":now,"note":"只读巡检原始报告，未筛选推荐；福利真伪/价格/截止需人工核实","results":results}
open("patrol-report.json","w").write(json.dumps(report,ensure_ascii=False,indent=2))
md=[f"# 羊毛雷达巡检报告 {now}","","只读抓取，未登录/未提交/未支付。以下为原始摘要，未核实内容不得当作推荐。",""]
for r in results:
    md += [f"## {r['source']} — {r['status']}",r["url"],"",r["detail"],""]
open("patrol-report.md","w").write("\n".join(md))
print("\n".join(md))
