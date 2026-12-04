"""시세 DB(시트) 추출본(/tmp/rows.json) + 환율 목록 -> data/prices.csv 시드 생성 (1회용)"""
import json, csv
ITEMS = {
 '한우 경락가': ('hanwoo','원/kg',1,'KRW','ekape 경락가격 한우 거세 1++ 전체평균'),
 '일반쌀':     ('rice','원/kg',20,'KRW','KAMIS 소매 쌀 전체 20kg'),
 '유기농쌀':   ('organic','원/kg',4,'KRW','KAMIS 친환경 소매 4kg(주간)'),
 'WTI 유가':   ('wti','원/L',158.987,'USD','EIA 일별 현물가 + ECB 환율'),
}
rows = json.load(open('/tmp/rows.json'))
fx = iter(float(x) for x in open('/tmp/fx.txt').read().split())
out = []
for _, d, name, raw in rows:
    iid, unit, f, cur, src = ITEMS[name]
    rate = next(fx) if cur == 'USD' else ''
    std = raw / f * (rate if cur == 'USD' else 1)
    out.append([d, iid, name, raw, rate, round(std, 2), unit, src])
out.sort(key=lambda r: (r[0], r[1]))
with open('data/prices.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh)
    w.writerow(['date','item_id','item','raw_price','fx','std_price','std_unit','source'])
    w.writerows(out)
print(len(out))
