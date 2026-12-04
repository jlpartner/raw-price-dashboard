#!/usr/bin/env python3
"""매일 실행: 최근 N일 데이터를 4개 출처에서 수집해 data/prices.csv 에 병합(중복은 최신값으로 덮어씀).
표준 라이브러리만 사용. GitHub Actions(매일 10:00 KST)에서 실행."""
import csv, json, re, sys, urllib.request
from datetime import date, timedelta
from pathlib import Path

CSV = Path(__file__).resolve().parent.parent / "data" / "prices.csv"
LOOKBACK = 21  # 최근 며칠을 다시 가져올지(지연 공시·정정 대응)
UA = {"User-Agent": "Mozilla/5.0 (raw-price-dashboard)"}
HEAD = ["date", "item_id", "item", "raw_price", "fx", "std_price", "std_unit", "source"]
ITEMS = {
    "hanwoo": ("한우 경락가", "원/kg", 1, "KRW", "ekape 경락가격 한우 거세 1++ 전체평균"),
    "rice": ("일반쌀", "원/kg", 20, "KRW", "KAMIS 소매 쌀 전체 20kg"),
    "organic": ("유기농쌀", "원/kg", 4, "KRW", "KAMIS 친환경 소매 4kg(주간)"),
    "wti": ("WTI 유가", "원/L", 158.987, "USD", "EIA 일별 현물가 + ECB 환율"),
}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")


def num(s):
    s = re.sub(r"[^\d.]", "", s)
    return float(s) if s else None


def fx_series(start, end):
    j = json.loads(get(f"https://api.frankfurter.dev/v1/{start}..{end}?base=USD&symbols=KRW"))
    return {d: v["KRW"] for d, v in j["rates"].items()}


def kamis(kind, start, end):
    """KAMIS 기간별 일자-가격. 일반쌀=retail, 유기농=nature. 표의 'yy.mm.dd' 행과 첫 가격을 읽는다."""
    s, e = start.strftime("%Y.%m.%d"), end.strftime("%Y.%m.%d")
    if kind == "rice":
        url = ("https://www.kamis.or.kr/customer/info/retail/period.do?action=daily"
               f"&startday={s}&endday={e}&itemcategorycode=100&itemcode=111&kindcode=EE"
               "&productrankcode=0&countycode=&marketclscode=01")
    else:
        url = ("https://www.kamis.or.kr/customer/info/nature/period.do?action=daily"
               f"&startday={s}&endday={e}&itemcategorycode=100&itemcode=111&kindcode=02"
               "&productrankcode=1&search_itemname=&search_temp_itemname=&countycode=")
    html = get(url)
    out = {}
    for m in re.finditer(r"(\d{2})\.(\d{2})\.(\d{2})\D{0,80}?>\s*([\d,]{4,})\s*<", html):
        d = f"20{m.group(1)}-{m.group(2)}-{m.group(3)}"
        out[d] = num(m.group(4))
    return out


def ekape(start, end):
    s, e = start.isoformat(), end.isoformat()
    url = ("https://www.ekapepia.com/v3/price/auction/period/auctionPrice/period.do"
           f"?searchStartDate={s}&searchEndDate={e}&searchYn=Y&searchType=day"
           f"&startYYMMDD={s[2:].replace('-','')}&endYYMMDD={e[2:].replace('-','')}"
           "&searchCondition=0000&searchCondition1=1&searchCondition2=3")
    html = get(url)
    html = html.split("</table>")[0]  # 첫 번째 표(도매시장별 경락가격): 첫 td = 1++ 전체평균
    out = {}
    for m in re.finditer(r"(\d{2})월\s*(\d{2})일\s*</th>\s*<td[^>]*>\s*([^<]*?)\s*</td>", html):
        mo, dd = int(m.group(1)), int(m.group(2))
        v = num(m.group(3))
        if not v:  # '-' (경매 없음)
            continue
        y = end.year if date(end.year, mo, dd) <= end else end.year - 1
        out[f"{y}-{mo:02d}-{dd:02d}"] = v
    return out


def eia(start):
    html = get("https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RWTC&f=D")
    out = {}
    for m in re.finditer(r"<td class='B6'>(.*?)</td>(.*?)(?=<td class='B6'>|</table>)", html, re.S):
        label = re.sub(r"&nbsp;|\s+", " ", m.group(1)).strip()
        mm = re.match(r"(\d{4}) (\w{3})-\s*(\d+) to (\w{3})-\s*(\d+)", label)
        if not mm:
            continue
        y, mon, day = int(mm.group(1)), mm.group(2), int(mm.group(3))
        monthnum = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"].index(mon) + 1
        monday = date(y, monthnum, day)
        vals = re.findall(r"<td class='B3'>\s*([\d.]*)\s*</td>", m.group(2))[:5]
        for i, v in enumerate(vals):
            d = monday + timedelta(days=i)
            if v and d >= start:
                out[d.isoformat()] = float(v)
    return out


def main():
    today = date.today()
    start = today - timedelta(days=LOOKBACK)
    rows = {}
    if CSV.exists():
        for r in csv.DictReader(CSV.open(encoding="utf-8")):
            rows[(r["date"], r["item_id"])] = r

    fetched = {}
    for key, fn in (("hanwoo", lambda: ekape(start, today)),
                    ("rice", lambda: kamis("rice", start, today)),
                    ("organic", lambda: kamis("organic", start, today)),
                    ("wti", lambda: eia(start))):
        try:
            fetched[key] = {d: v for d, v in fn().items() if v and d >= start.isoformat()}
            print(key, "ok", len(fetched[key]))
        except Exception as ex:  # 한 출처가 실패해도 나머지는 계속
            print(key, "FAILED:", ex, file=sys.stderr)
            fetched[key] = {}

    try:
        fx = fx_series((start - timedelta(days=7)).isoformat(), today.isoformat())
    except Exception as ex:
        print("fx FAILED:", ex, file=sys.stderr)
        fx = {}
    fx_days = sorted(fx)

    def fx_on(d):
        prev = [x for x in fx_days if x <= d]
        return fx[prev[-1]] if prev else None

    new = 0
    for key, series in fetched.items():
        name, unit, factor, cur, src = ITEMS[key]
        for d, raw in series.items():
            rate = fx_on(d) if cur == "USD" else None
            if cur == "USD" and not rate:
                continue
            std = raw / factor * (rate if cur == "USD" else 1)
            row = {"date": d, "item_id": key, "item": name, "raw_price": raw,
                   "fx": rate if rate else "", "std_price": round(std, 2),
                   "std_unit": unit, "source": src}
            if (d, key) not in rows:
                new += 1
            rows[(d, key)] = row

    CSV.parent.mkdir(parents=True, exist_ok=True)
    with CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HEAD)
        w.writeheader()
        for k in sorted(rows):
            w.writerow(rows[k])
    print(f"신규 {new}건, 총 {len(rows)}건")


if __name__ == "__main__":
    main()
