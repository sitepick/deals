#!/usr/bin/env python3
"""sitepick Deals — 상품별 개별 SEO 페이지 빌더.

`data/products.json` 하나만 고치고 이 스크립트를 다시 돌리면 아래 세 가지가 함께 갱신된다.

  1) `p/{id}/index.html`   상품 1개당 정적 HTML 1장 (45개 상품 → 45장)
  2) `sitemap.xml`         홈 + 개인정보 + 전체 상품 페이지 URL
  3) `index.html` 안의 전체 상품 색인 블록 (`<!-- PRODUCT-INDEX:START -->` ~ `END`)

products.json 의 가격·수익 링크·상품 구성은 절대 건드리지 않는다(읽기 전용).

사용법:
    python3 scripts/build_pages.py            # 생성 (페이지 + sitemap + 색인)
    python3 scripts/build_pages.py --verify   # 아무것도 쓰지 않고 현재 파일 검사만
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

SITE_DIR = Path(__file__).resolve().parents[1]
DATA_FILE = SITE_DIR / 'data' / 'products.json'

ORIGIN = 'https://sitepick.github.io'
BASE = ORIGIN + '/deals/'
PAGE_PREFIX = 'p'

DISCLOSURE = '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'
CTA_TEXT = '쿠팡에서 최저가 확인하기'

INDEX_START = '<!-- PRODUCT-INDEX:START -->'
INDEX_END = '<!-- PRODUCT-INDEX:END -->'

RELATED_COUNT = 6

# AdSense 심사 분리를 위해 개별 페이지에는 절대 넣지 않는다.
ADSENSE_MARKERS = ('adsbygoogle', 'googlesyndication', 'pagead2')

BRAND_SVG = (
    '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20.6 13.4 13.4 20.6a2 2 0 0 1'
    '-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8Z"/><circle cx="7.5" cy="7.5" r="1.3" fill="currentColor" '
    'stroke="none"/></svg>'
)
INFO_SVG = (
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/>'
    '<path d="M12 16v-4"/><path d="M12 8h.01"/></svg>'
)
ARROW_SVG = (
    '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M8 7h9v9"/></svg>'
)


def esc(value) -> str:
    return html.escape(str(value if value is not None else ''), quote=True)


def won(value) -> str:
    return f'{int(value):,}원'


def load_data() -> dict:
    with DATA_FILE.open(encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get('products'), list):
        raise SystemExit('data/products.json 형식이 예상과 다릅니다.')
    return data


def page_url(pid: str) -> str:
    return f'{BASE}{PAGE_PREFIX}/{pid}/'


def normalize(data: dict) -> dict:
    """products.json → 페이지 생성에 필요한 값. 값은 그대로 옮기고 새로 만들지 않는다."""
    meta = data.get('meta') or {}
    cats = data.get('categories') or []
    cat_label = {c['key']: c['label'] for c in cats if isinstance(c, dict) and 'key' in c}
    cat_desc = {c['key']: c.get('description', '') for c in cats if isinstance(c, dict) and 'key' in c}

    products = []
    for raw in data['products']:
        pid = str(raw.get('id', '')).strip()
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', pid):
            raise SystemExit(f'URL 로 쓸 수 없는 상품 id: {pid!r}')
        price = int(raw['price'])
        list_price = int(raw.get('list_price') or price)
        if list_price < price:
            list_price = price
        discount = int(raw.get('discount') or 0)
        products.append({
            'id': pid,
            'category': raw.get('category', ''),
            'categoryLabel': cat_label.get(raw.get('category', ''), raw.get('category', '')),
            'categoryDesc': cat_desc.get(raw.get('category', ''), ''),
            'brand': str(raw.get('brand', '')).strip(),
            'name': str(raw.get('name', '')).strip(),
            'spec': str(raw.get('spec', '')).strip(),
            'unit': str(raw.get('unit', '')).strip(),
            'price': price,
            'listPrice': list_price,
            'discount': discount,
            'save': max(0, list_price - price),
            'delivery': str(raw.get('delivery', '')).strip(),
            'popularity': int(raw.get('popularity') or 0),
            'checkedAt': str(raw.get('checked_at', '')).strip(),
            'keywords': str(raw.get('keywords', '')).strip(),
            'affiliateUrl': str(raw.get('affiliate_url') or raw.get('url') or '').strip(),
            'image': str(raw.get('image') or '').strip(),
            'raw': raw,
        })

    ids = [p['id'] for p in products]
    if len(set(ids)) != len(ids):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        raise SystemExit(f'상품 id 가 중복입니다: {dupes}')

    return {
        'meta': meta,
        'categories': cats,
        'catLabel': cat_label,
        'products': products,
        'byId': {p['id']: p for p in products},
    }


def keyword_meta(p: dict) -> str:
    tokens = []
    for chunk in (p['keywords'], p['brand'], p['name'], p['categoryLabel'], '쿠팡 최저가', '가격 추이'):
        for token in re.split(r'[\s,·]+', chunk):
            token = token.strip()
            if token and token not in tokens:
                tokens.append(token)
    return ', '.join(tokens[:18])


def meta_description(p: dict) -> str:
    head = f"{p['name']} 쿠팡 최저가 {won(p['price'])}"
    if p['discount'] > 0:
        body = (f"{p['checkedAt']} 기준 정가 {won(p['listPrice'])}에서 "
                f"{p['discount']}% 할인된 가격입니다.")
    else:
        body = f"{p['checkedAt']} 기준 정가와 같은 가격으로 판매 중인 상품입니다."
    tail = f"{p['keywords']} 가격·할인율·배송 조건을 정리했습니다. 구매 전 쿠팡에서 최종 가격을 확인하세요."
    desc = f'{head} · {body} {tail}'
    return desc if len(desc) <= 165 else desc[:162].rstrip() + '…'


def image_path(p: dict) -> str:
    """사이트 루트 기준 이미지 경로. 없으면 카테고리 플레이스홀더."""
    if p.get('image'):
        return p['image']
    return f'assets/products/placeholder-{p["category"]}.svg'


def related_products(product: dict, products: list[dict]) -> list[dict]:
    pool = [p for p in products if p['category'] == product['category'] and p['id'] != product['id']]
    pool.sort(key=lambda p: (-p['popularity'], -p['discount']))
    return pool[:RELATED_COUNT]


def product_jsonld(p: dict, desc: str) -> str:
    offers = {
        '@type': 'Offer',
        'price': str(p['price']),
        'priceCurrency': 'KRW',
        'availability': 'https://schema.org/InStock',
        'itemCondition': 'https://schema.org/NewCondition',
        'url': p['affiliateUrl'],
        'seller': {'@type': 'Organization', 'name': '쿠팡'},
    }

    graph = [
        {
            '@type': 'Product',
            'name': p['name'],
            'sku': p['id'],
            'mpn': p['id'],
            'description': desc,
            'category': p['categoryLabel'],
            'brand': {'@type': 'Brand', 'name': p['brand'] or p['name']},
            'url': page_url(p['id']),
            'image': [BASE + image_path(p)],
            'offers': offers,
            'additionalProperty': [
                {'@type': 'PropertyValue', 'name': '가격 확인일', 'value': p['checkedAt']},
                {'@type': 'PropertyValue', 'name': '배송', 'value': p['delivery']},
            ] + ([{'@type': 'PropertyValue', 'name': '규격', 'value': p['spec']}] if p['spec'] else []),
        },
        {
            '@type': 'BreadcrumbList',
            'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': '홈', 'item': BASE},
                {'@type': 'ListItem', 'position': 2, 'name': p['categoryLabel'],
                 'item': f'{BASE}?cat={p["category"]}'},
                {'@type': 'ListItem', 'position': 3, 'name': p['name'], 'item': page_url(p['id'])},
            ],
        },
    ]
    payload = {'@context': 'https://schema.org', '@graph': graph}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    # </script> 조기 종료 방지
    return text.replace('</', '<\\/')


def price_bars(p: dict) -> str:
    if p['listPrice'] <= p['price'] or p['discount'] <= 0:
        return ''
    now_pct = max(1, round(p['price'] / p['listPrice'] * 100))
    return f'''
      <div class="pd-bars" role="img" aria-label="정가 {won(p['listPrice'])}, 현재가 {won(p['price'])} 비율">
        <div class="pd-bar-row"><span>정가</span><span class="pd-bar-track"><span class="pd-bar-fill" style="width:100%"></span></span><b>{won(p['listPrice'])}</b></div>
        <div class="pd-bar-row"><span>현재가</span><span class="pd-bar-track"><span class="pd-bar-fill now" style="width:{now_pct}%"></span></span><b>{won(p['price'])}</b></div>
      </div>'''


def render_product(p: dict, ctx: dict) -> str:
    up = '../../'
    cat = p['category']
    cat_link = f'{up}?cat={esc(cat)}'
    desc = meta_description(p)
    title = f"{p['name']} 최저가 가격 변동 · 쿠팡 최저가 추적 | sitepick Deals"
    keywords = keyword_meta(p)
    price_page = page_url(p['id'])

    discount_badge = f'<span class="discount">{p["discount"]}%</span>' if p['discount'] > 0 else ''
    list_html = (f'<s class="pd-list">{won(p["listPrice"])}</s>' if p['discount'] > 0 and p['listPrice'] > p['price'] else '')
    save_html = f'<span class="pd-save">{won(p["save"])} 할인</span>' if p['save'] > 0 else '<span class="pd-save same">할인 없음</span>'
    unit_html = f'<span class="unit">{esc(p["unit"])}</span>' if p['unit'] else ''
    spec_html = f'<p class="card-spec">{esc(p["spec"])}</p>' if p['spec'] else ''

    if p['discount'] > 0 and p['listPrice'] > p['price']:
        price_note = (f'{esc(p["checkedAt"])} 기준 쿠팡 판매가입니다. 정가 {won(p["listPrice"])} 대비 '
                      f'{p["discount"]}% 낮은 가격이며, 쿠폰·와우회원가·배송비에 따라 실제 결제 금액은 달라질 수 있습니다.')
    else:
        price_note = (f'{esc(p["checkedAt"])} 기준 쿠팡 판매가입니다. 정가와 같은 가격으로 확인되어 '
                      f'할인 표시가 없으며, 쿠폰·와우회원가·배송비에 따라 실제 결제 금액은 달라질 수 있습니다.')

    rows = [
        ('정가(할인 전)', won(p['listPrice'])),
        ('현재 판매가', f'<strong>{won(p["price"])}</strong>'),
        ('할인율', f'{p["discount"]}%' if p['discount'] > 0 else '할인 없음'),
        ('할인액', won(p['save']) if p['save'] > 0 else '0원'),
    ]
    if p['unit']:
        rows.append(('단위 가격', esc(p['unit'])))
    rows.append(('배송', esc(p['delivery'] or '쿠팡배송')))
    rows.append(('판매처', '쿠팡'))
    rows.append(('가격 확인일', esc(p['checkedAt'])))
    table_rows = '\n'.join(
        f'          <tr><th scope="row">{esc(k)}</th><td>{v}</td></tr>' for k, v in rows
    )

    rel = related_products(p, ctx['products'])
    rel_html = '\n'.join(
        f'''          <li><a href="../{esc(o["id"])}/"><span class="pd-rel-name">{esc(o["name"])}</span>'''
        f'''<span class="pd-rel-price">{won(o["price"])}</span></a></li>'''
        for o in rel
    ) if rel else ''

    other_cats = '\n'.join(
        f'          <li><a href="{up}?cat={esc(c["key"])}">{esc(c["label"])} 상품 전체 보기</a></li>'
        for c in ctx['categories'] if c.get('key') != cat
    )

    jsonld = product_jsonld(p, desc)
    tracking_started = esc(ctx['meta'].get('tracking_started', p['checkedAt']))

    img_path = image_path(p)
    img_abs = BASE + img_path
    img_rel = up + img_path
    img_alt = f"{p['name']} 상품 사진"

    return f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="keywords" content="{esc(keywords)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{esc(price_page)}">
<meta property="og:type" content="product">
<meta property="og:site_name" content="sitepick Deals">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(p['name'])} 최저가 {won(p['price'])} · 쿠팡 최저가 추적">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(price_page)}">
<meta property="og:image" content="{esc(img_abs)}">
<meta property="og:image:alt" content="{esc(img_alt)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="product:price:amount" content="{p['price']}">
<meta property="product:price:currency" content="KRW">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(p['name'])} 최저가 · sitepick Deals">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(img_abs)}">
<meta name="theme-color" content="#143a6b">
<link rel="icon" href="{up}assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}assets/favicon.svg">
<link rel="stylesheet" href="{up}assets/style.css">
<script type="application/ld+json">
{jsonld}
</script>
</head>
<body>
<a class="skip-link" href="#main">본문으로 건너뛰기</a>

<header class="site-header">
  <div class="wrap">
    <a class="brand" href="{up}" aria-label="sitepick Deals 홈">
      <span class="brand-mark" aria-hidden="true">
        {BRAND_SVG}
      </span>
      <span>sitepick Deals<small>쿠팡 최저가 추적</small></span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">
      <a href="{up}">상품 목록</a>
      <a href="{up}#about" class="hide-sm">가격 기록 안내</a>
      <a href="{up}privacy.html">개인정보</a>
    </nav>
  </div>
</header>

<aside class="disclosure" role="note" aria-label="쿠팡 파트너스 고지">
  <div class="wrap">
    {INFO_SVG}
    <span><strong>쿠팡 파트너스 고지</strong> · {DISCLOSURE}</span>
  </div>
</aside>

<main id="main">
  <div class="wrap">
    <nav class="breadcrumb" aria-label="현재 위치">
      <ol>
        <li><a href="{up}">홈</a></li>
        <li><a href="{cat_link}">{esc(p['categoryLabel'])}</a></li>
        <li aria-current="page">{esc(p['name'])}</li>
      </ol>
    </nav>

    <article class="pd-head">
      <figure class="pd-figure">
        <img src="{esc(img_rel)}" alt="{esc(img_alt)}" width="400" height="400" loading="eager" decoding="async">
      </figure>
      <div class="pd-body">
      <p class="pd-eyebrow">{esc(p['categoryLabel'])} · {esc(p['brand'] or '브랜드 정보 없음')}</p>
      <h1>{esc(p['name'])}</h1>
      <div class="pd-meta">
        <span class="delivery">{esc(p['delivery'] or '쿠팡배송')}</span>
        <span class="checked">{esc(p['checkedAt'])} 가격 확인</span>
      </div>
      {spec_html}
      <div class="pd-price-box">
        {discount_badge}
        <span class="pd-price">{won(p['price']).replace('원', '')}<span class="won">원</span></span>
        {list_html}
        {save_html}
      </div>
      {unit_html}
      <p class="pd-price-note">{price_note}</p>
      <a class="cta pd-cta" href="{esc(p['affiliateUrl'])}" target="_blank" rel="sponsored noopener noreferrer" aria-label="{esc(p['name'])} 쿠팡 최저가 확인 (새 창)">
        {CTA_TEXT}
        {ARROW_SVG}
      </a>
      <p class="pd-cta-note">쿠팡 파트너스 링크입니다. 이 링크로 구매하시면 이 사이트가 일정액의 수수료를 받을 수 있고, 구매 가격은 달라지지 않습니다.</p>
      </div>
    </article>

    <section class="pd-block" aria-labelledby="pd-price-heading">
      <h2 id="pd-price-heading">가격 정보</h2>
      <div class="pd-card">
        <table class="pd-table">
          <caption class="visually-hidden" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);">{esc(p['name'])} 가격 정보</caption>
          <tbody>
{table_rows}
          </tbody>
        </table>
      </div>
    </section>

    <section class="pd-block" aria-labelledby="pd-trend-heading">
      <h2 id="pd-trend-heading">가격 추이</h2>
      <div class="pd-card">
        <table class="pd-table pd-history">
          <thead>
            <tr><th scope="col">확인일</th><th scope="col">판매가</th><th scope="col">할인율</th><th scope="col">기록</th></tr>
          </thead>
          <tbody>
            <tr><td>{esc(p['checkedAt'])}</td><td><strong>{won(p['price'])}</strong></td><td>{p['discount']}%</td><td>최초 기록</td></tr>
          </tbody>
        </table>
        {price_bars(p)}
        <p class="pd-note">가격 기록은 {tracking_started}에 시작했습니다. 현재는 하루치 기록뿐이라 시간에 따른 추이 그래프 대신 정가와 현재가를 비교해 보여 드립니다. 기록이 쌓이는 대로 이 페이지에 함께 반영할 예정이며, 없는 과거 가격을 만들어 넣지는 않습니다.</p>
      </div>
    </section>

    <section class="pd-block" aria-labelledby="pd-info-heading">
      <h2 id="pd-info-heading">상품 정보</h2>
      <div class="pd-card">
        <dl class="pd-info">
          <div><dt>상품명</dt><dd>{esc(p['name'])}</dd></div>
          <div><dt>브랜드</dt><dd>{esc(p['brand'] or '-')}</dd></div>
          <div><dt>카테고리</dt><dd><a href="{cat_link}">{esc(p['categoryLabel'])}</a></dd></div>
          <div><dt>규격</dt><dd>{esc(p['spec'] or '-')}</dd></div>
          <div><dt>단위 가격</dt><dd>{esc(p['unit'] or '-')}</dd></div>
          <div><dt>배송</dt><dd>{esc(p['delivery'] or '쿠팡배송')}</dd></div>
          <div><dt>검색 키워드</dt><dd>{esc(p['keywords'] or '-')}</dd></div>
        </dl>
      </div>
    </section>

    <section class="pd-block" aria-labelledby="pd-related-heading">
      <h2 id="pd-related-heading">같은 카테고리 상품</h2>
      <div class="pd-card">
        <p class="pd-note">{esc(p['categoryLabel'])}에서 함께 비교해 볼 만한 상품입니다. 같은 방식으로 {esc(p['checkedAt'])} 가격을 확인했습니다.</p>
        <ul class="pd-related">
{rel_html}
        </ul>
      </div>
    </section>

    <section class="pd-block" aria-labelledby="pd-more-heading">
      <h2 id="pd-more-heading">더 둘러보기</h2>
      <div class="pd-card">
        <ul class="pd-more-links">
          <li><a href="{up}">전체 상품 {len(ctx['products'])}개 가격 비교</a></li>
          <li><a href="{up}#all-products">전체 상품 색인</a></li>
{other_cats}
          <li><a href="{up}#about">가격 기록에 대해</a></li>
        </ul>
      </div>
    </section>
  </div>
</main>

<footer class="site-footer">
  <div class="wrap">
    <div class="footer-top">
      <a class="brand" href="{up}" aria-label="sitepick Deals 홈">
        <span class="brand-mark" aria-hidden="true">
          {BRAND_SVG}
        </span>
        <span>sitepick Deals<small>쿠팡 최저가 추적</small></span>
      </a>
      <nav class="footer-links" aria-label="하단 링크">
        <a href="{up}">상품 목록</a>
        <a href="{up}#about">가격 기록 안내</a>
        <a href="{up}privacy.html">개인정보처리방침</a>
        <a href="https://github.com/sitepick/deals/issues" target="_blank" rel="noopener">문의하기</a>
      </nav>
    </div>
    <p class="footer-disclosure">{DISCLOSURE} 표시 가격은 {esc(p['checkedAt'])} 기준 참고가이며 실제 판매 가격은 쿠팡에서 확인하세요. 쿠팡 및 쿠팡 로켓배송은 쿠팡(주)의 상표입니다.</p>
    <p class="footer-copy">© 2026 sitepick Deals · 개인이 운영하는 가격 비교 정보 사이트이며 쿠팡의 공식 사이트가 아닙니다.</p>
  </div>
</footer>
</body>
</html>
'''


def render_index_block(ctx: dict) -> str:
    cols = []
    for cat in ctx['categories']:
        items = [p for p in ctx['products'] if p['category'] == cat['key']]
        items.sort(key=lambda p: (-p['popularity'], -p['discount']))
        links = '\n'.join(
            f'            <li><a href="{PAGE_PREFIX}/{esc(p["id"])}/">{esc(p["name"])}</a>'
            f'<span>{won(p["price"])}</span></li>'
            for p in items
        )
        cols.append(
            f'''        <div class="idx-col">
          <h3>{esc(cat['label'])} <span class="idx-count">{len(items)}</span></h3>
          <ul>
{links}
          </ul>
        </div>'''
        )
    return (f'{INDEX_START}\n'
            f'      <p class="idx-note">상품명을 누르면 그 상품의 현재가·할인율·가격 기준일과 쿠팡 최저가 링크를 볼 수 있습니다. '
            f'가격은 {esc(ctx["meta"].get("updated_at", ""))} 기준 참고가입니다.</p>\n'
            f'      <div class="idx-grid">\n' + '\n'.join(cols) + '\n      </div>\n'
            f'      {INDEX_END}')


def render_sitemap(ctx: dict) -> str:
    updated = ctx['meta'].get('updated_at', '')
    entries = [
        (BASE, updated, 'daily', '1.0'),
        (BASE + 'privacy.html', updated, 'yearly', '0.2'),
    ]
    for p in ctx['products']:
        entries.append((page_url(p['id']), p['checkedAt'] or updated, 'daily', '0.7'))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lastmod, changefreq, priority in entries:
        lines.append('  <url>')
        lines.append(f'    <loc>{esc(loc)}</loc>')
        if lastmod:
            lines.append(f'    <lastmod>{esc(lastmod)}</lastmod>')
        lines.append(f'    <changefreq>{changefreq}</changefreq>')
        lines.append(f'    <priority>{priority}</priority>')
        lines.append('  </url>')
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n'


def write_pages(ctx: dict) -> list[Path]:
    out_root = SITE_DIR / PAGE_PREFIX
    out_root.mkdir(exist_ok=True)
    written = []
    keep = {p['id'] for p in ctx['products']}
    for stale in out_root.iterdir():
        if stale.is_dir() and stale.name not in keep:
            for f in sorted(stale.rglob('*'), reverse=True):
                f.unlink() if f.is_file() else f.rmdir()
            stale.rmdir()
    for p in ctx['products']:
        target = out_root / p['id']
        target.mkdir(exist_ok=True)
        path = target / 'index.html'
        path.write_text(render_product(p, ctx), encoding='utf-8')
        written.append(path)
    return written


def write_sitemap(ctx: dict) -> Path:
    path = SITE_DIR / 'sitemap.xml'
    path.write_text(render_sitemap(ctx), encoding='utf-8')
    return path


def write_index(ctx: dict) -> Path:
    path = SITE_DIR / 'index.html'
    text = path.read_text(encoding='utf-8')
    if INDEX_START not in text or INDEX_END not in text:
        raise SystemExit('index.html 에 PRODUCT-INDEX 주석 마커가 없습니다.')
    head, rest = text.split(INDEX_START, 1)
    _, tail = rest.split(INDEX_END, 1)
    path.write_text(head + render_index_block(ctx) + tail, encoding='utf-8')
    return path


def verify(ctx: dict, written: list[Path] | None = None) -> list[str]:
    """깨진 링크·누락 상품·고지 문구 누락·수량 불일치를 0건으로 만든다."""
    problems: list[str] = []
    products = ctx['products']
    out_root = SITE_DIR / PAGE_PREFIX

    pages = sorted(out_root.glob('*/index.html')) if out_root.is_dir() else []
    if len(pages) != len(products):
        problems.append(f'상품 페이지 수 불일치: {len(pages)}장 / 상품 {len(products)}개')

    ids = {p['id'] for p in products}
    extra = [p.parent.name for p in pages if p.parent.name not in ids]
    if extra:
        problems.append(f'products.json 에 없는 페이지: {extra}')

    for p in products:
        path = out_root / p['id'] / 'index.html'
        if not path.exists():
            problems.append(f'페이지 없음: {p["id"]}')
            continue
        text = path.read_text(encoding='utf-8')
        checks = [
            (DISCLOSURE in text, '쿠팡 파트너스 고지 문구 누락'),
            (CTA_TEXT in text, 'CTA 문구 누락'),
            (p['affiliateUrl'] in text, '수익 링크 누락'),
            (f'rel="sponsored noopener noreferrer"' in text, 'CTA rel 속성 누락'),
            (f'<link rel="canonical" href="{page_url(p["id"])}">' in text, 'canonical 불일치'),
            (f'<title>{esc(p["name"])} 최저가 가격 변동' in text, 'title 불일치'),
            (won(p['price']) in text, '가격 누락'),
            (p['checkedAt'] in text, '기준일 누락'),
            (f'"@type": "Product"' in text, 'Product 구조화 데이터 누락'),
            (f'"@type": "Offer"' in text, 'Offer 구조화 데이터 누락'),
            ('"priceCurrency": "KRW"' in text, '통화 누락'),
            ('"name": "쿠팡"' in text, '판매처 누락'),
            ('href="../../"' in text, '홈 복귀 링크 누락'),
            ((SITE_DIR / image_path(p)).is_file(), '이미지 파일 없음'),
            (f'src="../../{image_path(p)}"' in text, '상품 이미지 미반영'),
            (not any(m in text for m in ADSENSE_MARKERS), 'AdSense 스크립트 포함'),
        ]
        for ok, msg in checks:
            if not ok:
                problems.append(f'{p["id"]}: {msg}')

        # 구조화 데이터가 실제로 파싱되는지
        m = re.search(r'<script type="application/ld\+json">\n(.*?)\n</script>', text, re.S)
        if not m:
            problems.append(f'{p["id"]}: JSON-LD 블록 없음')
        else:
            try:
                json.loads(m.group(1).replace('<\\/', '</'))
            except json.JSONDecodeError as exc:
                problems.append(f'{p["id"]}: JSON-LD 파싱 실패 {exc}')

        # 내부 링크가 실제 존재하는 페이지를 가리키는지
        for href in re.findall(r'href="\.\./([a-z0-9][a-z0-9-]*)/"', text):
            if not (out_root / href / 'index.html').exists():
                problems.append(f'{p["id"]}: 깨진 내부 링크 ../{href}/')

    # sitemap
    sm = (SITE_DIR / 'sitemap.xml').read_text(encoding='utf-8')
    locs = re.findall(r'<loc>(.*?)</loc>', sm)
    expect = {BASE, BASE + 'privacy.html'} | {page_url(p['id']) for p in products}
    missing = sorted(expect - set(locs))
    if missing:
        problems.append(f'sitemap 누락: {missing}')
    if len(locs) != len(expect):
        problems.append(f'sitemap URL 수 불일치: {len(locs)} / 기대 {len(expect)}')
    if len(locs) != len(set(locs)):
        problems.append('sitemap 중복 URL 있음')

    # robots.txt
    robots = (SITE_DIR / 'robots.txt').read_text(encoding='utf-8')
    if f'Sitemap: {BASE}sitemap.xml' not in robots:
        problems.append('robots.txt 에 Sitemap 줄 없음')

    # index.html 색인 + AdSense
    idx = (SITE_DIR / 'index.html').read_text(encoding='utf-8')
    if INDEX_START not in idx or INDEX_END not in idx:
        problems.append('index.html 색인 마커 없음')
    block = idx.split(INDEX_START, 1)[-1].split(INDEX_END, 1)[0] if INDEX_START in idx else ''
    block_links = re.findall(r'href="(p/[a-z0-9][a-z0-9-]*/)"', block)
    if set(block_links) != {f'{PAGE_PREFIX}/{i}/' for i in ids}:
        problems.append(f'index.html 색인 링크 불일치: {len(set(block_links))}개')
    for m in ADSENSE_MARKERS:
        if m in idx:
            problems.append(f'index.html 에 AdSense 스크립트 포함({m})')
            break

    # products.json 은 손대지 않았는지 (수익 링크·가격 그대로)
    raw = load_data()
    if len(raw['products']) != len(products):
        problems.append('products.json 상품 수가 바뀌었습니다')
    for before, after in zip(raw['products'], products):
        if before['affiliate_url'] != after['affiliateUrl'] or int(before['price']) != after['price']:
            problems.append(f'{after["id"]}: 가격·수익 링크가 변경되었습니다')

    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description='sitepick Deals 상품별 개별 페이지 빌더')
    ap.add_argument('--verify', action='store_true', help='파일을 쓰지 않고 현재 상태만 검사')
    args = ap.parse_args()

    ctx = normalize(load_data())
    total = len(ctx['products'])

    if args.verify:
        problems = verify(ctx)
        if problems:
            print(f'검사 실패 {len(problems)}건')
            for p in problems:
                print(' -', p)
            return 1
        print(f'검사 통과: 상품 페이지 {total}장, sitemap {total + 2}개 URL, robots.txt·색인 링크 정상')
        return 0

    pages = write_pages(ctx)
    sm = write_sitemap(ctx)
    idx = write_index(ctx)
    print(f'상품 페이지 {len(pages)}장 생성 → {SITE_DIR / PAGE_PREFIX}/<id>/index.html')
    print(f'sitemap.xml 갱신 → {len(ctx["products"]) + 2}개 URL ({sm})')
    print(f'index.html 전체 상품 색인 갱신 ({idx})')

    problems = verify(ctx, pages)
    if problems:
        print(f'\n검증 실패 {len(problems)}건')
        for p in problems:
            print(' -', p)
        return 1
    print('검증 통과: 누락·깨진 링크·고지 문구 누락·수량 불일치 0건')
    return 0


if __name__ == '__main__':
    sys.exit(main())
