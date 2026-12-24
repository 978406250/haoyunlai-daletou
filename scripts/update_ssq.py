import json
import re
import time
import urllib.request
from pathlib import Path

OFFICIAL_BASE = "https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice"
BACKUP_URL = "https://www.17500.cn/getData/ssq.TXT"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Referer": "https://www.cwl.gov.cn/",
    "Accept": "application/json,text/plain,*/*",
}

def valid_draw(issue, date, red, blue):
    issue = str(issue).strip()
    date = str(date).strip()
    red = [str(x).strip().zfill(2) for x in red]
    blue = str(blue).strip().zfill(2)
    if not re.fullmatch(r"\\d{4,10}", issue):
        return None
    if not re.fullmatch(r"\\d{4}-\\d{2}-\\d{2}", date):
        return None
    try:
        time.strptime(date, "%Y-%m-%d")
    except ValueError:
        return None
    if len(red) != 6 or len(set(red)) != 6:
        return None
    if not all(x.isdigit() and 1 <= int(x) <= 33 for x in red):
        return None
    if not blue.isdigit() or not 1 <= int(blue) <= 16:
        return None
    return {"issue": issue, "date": date, "red": sorted(red, key=int), "blue": blue}

def fetch_official():
    records = []
    for page in range(1, 80):
        url = f"{OFFICIAL_BASE}?name=ssq&pageNo={page}&pageSize=100&systemType=PC"
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=25) as response:
            payload = json.loads(response.read().decode("utf-8"))
        batch = payload.get("result") or []
        if not batch:
            break
        records.extend(batch)
        if len(records) >= int(payload.get("total") or 0):
            break
        time.sleep(0.3)
    draws = []
    seen = set()
    for item in records:
        draw = valid_draw(item.get("code"), item.get("date"),
                          str(item.get("red", "")).replace("，", ",").split(","),
                          item.get("blue", ""))
        if draw and draw["issue"] not in seen:
            seen.add(draw["issue"])
            draws.append(draw)
    if len(draws) < 1000:
        raise RuntimeError(f"Official source returned too few valid draws: {len(draws)}")
    return draws, "中国福利彩票官网接口"

def fetch_backup():
    req = urllib.request.Request(BACKUP_URL, headers={
        "User-Agent": "Mozilla/5.0 (compatible; SSQDataUpdater/1.0)",
        "Accept": "text/plain,*/*",
    })
    with urllib.request.urlopen(req, timeout=40) as response:
        text = response.read().decode("utf-8-sig", errors="replace")
    draws = []
    seen = set()
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) < 9:
            continue
        draw = valid_draw(parts[0], parts[1], parts[2:8], parts[8])
        if draw and draw["issue"] not in seen:
            seen.add(draw["issue"])
            draws.append(draw)
    if len(draws) < 2000:
        raise RuntimeError(f"Backup source returned too few valid draws: {len(draws)}")
    return draws, "17500.cn 双色球历史数据（备用来源，非官方接口）"

try:
    draws, source = fetch_official()
    print(f"Official source succeeded: {len(draws)} draws")
except Exception as official_error:
    print(f"Official source unavailable: {official_error}; trying backup")
    draws, source = fetch_backup()
    print(f"Backup source succeeded: {len(draws)} draws")

draws.sort(key=lambda x: x["issue"], reverse=True)
# Do not publish an older or obviously incomplete feed.
if not draws or draws[0]["date"] < "2026-01-01":
    raise RuntimeError("Latest draw date is unexpectedly old; refusing to overwrite data")

red_count = [0] * 33
blue_count = [0] * 16
red_miss = [0] * 33
blue_miss = [0] * 16
for draw in draws:
    for n in draw["red"]:
        red_count[int(n) - 1] += 1
    blue_count[int(draw["blue"]) - 1] += 1

for i in range(33):
    for draw in draws:
        if f"{i+1:02d}" in draw["red"]:
            break
        red_miss[i] += 1
for i in range(16):
    for draw in draws:
        if draw["blue"] == f"{i+1:02d}":
            break
        blue_miss[i] += 1

out = {
    "source": source,
    "updated_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
    "total": len(draws),
    "first_date": draws[-1]["date"],
    "latest": draws[0],
    "red_count": red_count,
    "red_miss": red_miss,
    "blue_count": blue_count,
    "blue_miss": blue_miss,
    "draws": draws,
}
Path("ssq-data.json").write_text(
    json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\\n",
    encoding="utf-8",
)
print(f"Saved {len(draws)} draws; latest {draws[0]['issue']} {draws[0]['date']}; source={source}")
