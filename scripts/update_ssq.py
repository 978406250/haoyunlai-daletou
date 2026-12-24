import json, time, urllib.request
from pathlib import Path

BASE = "https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice"
headers = {"User-Agent":"Mozilla/5.0","Referer":"https://www.cwl.gov.cn/","Accept":"application/json"}
records=[]
for page in range(1, 80):
    url=f"{BASE}?name=ssq&pageNo={page}&pageSize=100&systemType=PC"
    req=urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        payload=json.loads(response.read().decode("utf-8"))
    batch=payload.get("result") or []
    if not batch: break
    records.extend(batch)
    if len(records) >= int(payload.get("total") or 0): break
    time.sleep(0.25)

draws=[]
seen=set()
for item in records:
    issue=str(item.get("code","")).strip()
    red=str(item.get("red","")).replace("，",",").split(",")
    blue=str(item.get("blue","")).strip()
    red=[x.strip().zfill(2) for x in red if x.strip()]
    if not issue or issue in seen or len(red)!=6 or len(set(red))!=6: continue
    if not all(x.isdigit() and 1<=int(x)<=33 for x in red): continue
    if not blue.isdigit() or not 1<=int(blue)<=16: continue
    seen.add(issue)
    draws.append({"issue":issue,"date":str(item.get("date","")),"red":sorted(red,key=int),"blue":blue.zfill(2)})
draws.sort(key=lambda x:x["issue"],reverse=True)
if not draws: raise RuntimeError("Official API returned no valid draws")

red_count=[0]*33; blue_count=[0]*16
red_miss=[0]*33; blue_miss=[0]*16
red_found=[False]*33; blue_found=[False]*16
for draw in draws:
    for n in draw["red"]:
        i=int(n)-1; red_count[i]+=1
        if not red_found[i]: red_found[i]=True
        # omissions calculated separately below
    i=int(draw["blue"])-1; blue_count[i]+=1; blue_found[i]=True

for i in range(33):
    for draw in draws:
        if f"{i+1:02d}" in draw["red"]: break
        red_miss[i]+=1
for i in range(16):
    for draw in draws:
        if draw["blue"]==f"{i+1:02d}": break
        blue_miss[i]+=1

out={
 "source":"中国福利彩票官网开奖接口",
 "updated_at":time.strftime("%Y-%m-%d %H:%M:%S UTC",time.gmtime()),
 "total":len(draws),
 "first_date":draws[-1]["date"],
 "latest":draws[0],
 "red_count":red_count,"red_miss":red_miss,
 "blue_count":blue_count,"blue_miss":blue_miss,
 "draws":draws
}
Path("ssq-data.json").write_text(json.dumps(out,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
print(f"Saved {len(draws)} draws; latest {draws[0]['issue']} {draws[0]['date']}")
