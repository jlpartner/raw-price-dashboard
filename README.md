# 원료 시세 대시보드

한우 경락가 · WTI 유가 · 유기농쌀 · 일반쌀을 표준단가(원/kg, WTI는 원/L)로 환산해 보여주는 정적 대시보드입니다.

- `index.html` : 대시보드 (주간/월간/기간선택, 일·주·월 집계)
- `data/prices.csv` : 시세 DB (최근 1년 시드 + 매일 누적)
- `scripts/update.py` : 4개 출처 수집기 (표준 라이브러리만 사용)
- `.github/workflows/daily.yml` : 매일 10:00 KST(01:00 UTC) 실행, 변경 시 자동 커밋

## 배포 (GitHub Pages)
1. 이 폴더를 새 저장소에 푸시
2. Settings → Pages → Branch: main / root 선택
3. Actions 탭 → daily-update → Run workflow 로 첫 수집 테스트
