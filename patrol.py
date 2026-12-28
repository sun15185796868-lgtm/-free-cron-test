import json, re, time, datetime, html, urllib.request, urllib.error
from html.parser import HTMLParser
from urllib.parse import urljoin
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

def clean(s):
    return re.sub(r"\s+"," ",html.unescape(s or "")).strip()

class Extractor(HTMLParser):
    """Stdlib-only HTML entry extractor.
    Skips script/style/noscript/svg/head (kills CSS + JSON-LD noise),
    collects article/li blocks as entries, h1-h3 headings, and a[href] links."""
    SKIP={"script","style","noscript","svg","template","iframe"}
    BLOCK={"article","li"}
    def __init__(self,base):
        super().__init__(convert_charrefs=True)
        self.base=base; self.skip=0
        self.title=""; self._in_title=False
        self.headings=[]; self._head=None
        self.anchors=[]; self._a=None
        self.blocks=[]; self._stack=[]  # [tag, [text parts], [hrefs]]
        self.text=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag in self.SKIP: self.skip+=1; return
        if self.skip: return
        if tag=="title": self._in_title=True
        elif tag in ("h1","h2","h3"): self._head=[]
        elif tag=="a" and attrs.get("href"):
            self._a=[attrs["href"],[]]
            if self._stack: self._stack[-1][2].append(attrs["href"])
        elif tag in self.BLOCK:
            self._stack.append([tag,[],[]])
        elif tag in ("p","div","span","br","tr","td","th","small","b","strong"):
            if self._stack: self._stack[-1][1].append(" | ")
    def handle_endtag(self,tag):
        if tag in self.SKIP:
            if self.skip: self.skip-=1
            return
        if self.skip: return
        if tag=="title": self._in_title=False
        elif tag in ("h1","h2","h3") and self._head is not None:
            t=clean(" ".join(self._head))
            if t: self.headings.append(t)
            self._head=None
        elif tag=="a" and self._a is not None:
            href,tparts=self._a; self._a=None
            t=clean(" ".join(tparts))
            if t and not href.startswith(("#","javascript:","mailto:")):
                self.anchors.append((t,urljoin(self.base,href)))
        elif tag in self.BLOCK and self._stack:
            # pop matching block (tolerate imperfect nesting)
            for i in range(len(self._stack)-1,-1,-1):
                if self._stack[i][0]==tag:
                    _,parts,hrefs=self._stack.pop(i)
                    t=clean(" ".join(parts))
                    t=re.sub(r"(\|\s*)+","| ",t).strip(" |")
                    if len(t)>=8:
                        ext=[urljoin(self.base,h) for h in hrefs
                             if not h.startswith(("#","javascript:"))]
                        self.blocks.append((t,ext[0] if ext else ""))
                    break
    def handle_data(self,data):
        if self.skip: return
        if self._in_title: self.title+=data; return
        if self._head is not None: self._head.append(data)
        if self._a is not None: self._a[1].append(data)
        if self._stack: self._stack[-1][1].append(data)
        self.text.append(data)

GENERIC_LINK={"查看官方价格","查看","详情","更多","点击查看","官网","链接","EN","首页"}
WAF_MARKERS=("访问确认","Access gate","正在确认浏览器环境","检测到当前访问频率异常")

def extract_html(text,base,max_entries=12,max_chars=1800):
    p=Extractor(base)
    try: p.feed(text)
    except Exception: pass
    visible=clean(" ".join(p.text))
    # WAF / access-gate page: report honestly, never bypass
    if any(m in visible or m in p.title for m in WAF_MARKERS) and len(p.blocks)<=3:
        return "被站点 WAF「访问确认」拦截，未获取到条目（如实标注，未绕过验证）"
    entries=[]; seen=set()
    # 1) article/li blocks first (richest: title+price+activity+link)
    for t,href in p.blocks:
        key=t[:60]
        if key in seen: continue
        seen.add(key)
        line="- "+t[:220]+(f" <{href}>" if href else "")
        entries.append(line)
        if len(entries)>=max_entries: break
    # 2) fall back to meaningful anchors (title+link), skip nav/generic
    if len(entries)<3:
        for t,href in p.anchors:
            if t in GENERIC_LINK or len(t)<6 or t[:60] in seen: continue
            seen.add(t[:60])
            entries.append(f"- {t[:160]} <{href}>")
            if len(entries)>=max_entries: break
    head=" / ".join(dict.fromkeys(p.headings))[:200]
    out=[]
    if clean(p.title): out.append("标题: "+clean(p.title)[:120])
    if head: out.append("栏目: "+head)
    out += entries if entries else ["（未提取到条目）"+visible[:400]]
    return "\n".join(out)[:max_chars]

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
        elif "<html" in text[:2000].lower() or "<!doctype" in text[:2000].lower():
            item["detail"]=extract_html(text,url)
        else:
            clean_text=re.sub(r"<[^>]+>"," ",text)
            clean_text=re.sub(r"\s+"," ",clean_text).strip()
            item["detail"]=clean_text[:500]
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
