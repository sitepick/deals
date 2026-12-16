# sitepick Deals — 쿠팡 최저가 추적

`https://sitepick.github.io/deals/` 에 게시되는 정적 가격 비교 사이트입니다.

## 폴더 구조

- `index.html` — 메인 페이지 (카테고리 필터·검색·정렬)
- `p/{상품 id}/index.html` — 상품별 개별 페이지 45장 (**손으로 고치지 말고 스크립트로 생성**)
- `scripts/build_pages.py` — 상품 페이지·sitemap·색인 생성기
- `privacy.html` — 개인정보처리방침
- `404.html` — GitHub Pages 404 페이지
- `assets/style.css`, `assets/app.js`, `assets/favicon.svg`, `assets/og.png`
- `assets/products/` — 상품 사진 400×400 JPEG + 카테고리 플레이스홀더 SVG
- `data/products.json` — 상품 데이터 (가격·링크 수정은 이 파일만 고치면 됩니다)
- `robots.txt`, `sitemap.xml` — sitemap 은 스크립트가 생성합니다

## 상품 데이터 수정 방법

`data/products.json`의 `products` 배열에서 상품별로 아래 값을 바꿉니다.

| 필드 | 설명 |
| --- | --- |
| `name`, `spec`, `unit` | 상품명, 규격, 단위 가격 문구 (예: `100ml당 54원`) |
| `price`, `list_price`, `discount` | 현재가, 정가, 할인율(%) |
| `delivery` | 배송 태그 (예: `로켓배송`, `무료배송`) |
| `popularity` | 인기순 정렬 기준 숫자 (높을수록 앞에) |
| `checked_at` | 가격 확인일 (`YYYY-MM-DD`) |
| `affiliate_url` | 쿠팡 파트너스 링크(`https://link.coupang.com/...`) 또는 쿠팡 검색 URL |
| `image` | 상품 사진 경로 (`assets/products/{id}.jpg`). 없으면 카테고리 플레이스홀더가 나옵니다 |

- `meta.updated_at` 을 바꾸면 메인 상단의 ‘가격 확인일’도 함께 바뀝니다.
- 쿠팡 파트너스에서 상품 링크를 발급받으면 각 상품의 `affiliate_url`만 교체하면 됩니다.
- 사이트 상단·하단의 쿠팡 파트너스 고지 문구는 삭제하지 마세요(파트너스 활동 필수 표기).

## 가격을 갱신할 때 (매일)

```bash
python3 scripts/build_pages.py          # 상품 페이지 45장 + sitemap.xml + index.html 색인 재생성
python3 scripts/build_pages.py --verify # 쓰지 않고 검사만 (누락·깨진 링크·고지 문구·수량)
```

`data/products.json` 을 고친 뒤에는 반드시 위 스크립트를 다시 돌려야 개별 페이지와 sitemap 의 가격·기준일이 맞춰집니다.

## 배포

저장소 루트(`main` 브랜치)가 그대로 GitHub Pages 루트로 게시됩니다.
