/* sitepick Deals — 상품 로드, 필터, 검색, 정렬 */
(function () {
  'use strict';

  var CATEGORY_LABELS = {
    essentials: '생필품',
    appliances: '소형·계절가전',
    pets: '반려동물'
  };

  var SORTS = {
    discount: function (a, b) { return b.discount - a.discount || b.popularity - a.popularity || a.price - b.price; },
    price_asc: function (a, b) { return a.price - b.price || b.discount - a.discount; },
    price_desc: function (a, b) { return b.price - a.price || b.discount - a.discount; },
    popular: function (a, b) { return b.popularity - a.popularity || b.discount - a.discount; }
  };

  var state = { category: 'all', query: '', sort: 'discount' };
  var products = [];
  var meta = {};

  var grid = document.getElementById('product-grid');
  var resultCount = document.getElementById('result-count');
  var resultLabel = document.getElementById('result-label');
  var searchInput = document.getElementById('search-input');
  var searchClear = document.getElementById('search-clear');
  var sortSelect = document.getElementById('sort-select');
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.tab[data-category]'));
  var statCount = document.getElementById('stat-count');
  var statAvg = document.getElementById('stat-avg');
  var statMax = document.getElementById('stat-max');
  var updatedDate = document.getElementById('updated-date');

  var nf = new Intl.NumberFormat('ko-KR');

  if (!grid) return;

  function escapeHtml(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function safeUrl(url) {
    var s = String(url || '').trim();
    if (/^https:\/\/[^\s"'<>]+$/i.test(s)) return s;
    return 'https://www.coupang.com/';
  }

  function normalizeProduct(raw, index) {
    if (!raw || typeof raw !== 'object') return null;
    var price = Number(raw.price);
    var listPrice = Number(raw.list_price);
    var name = String(raw.name || '').trim();
    if (!name || !isFinite(price) || price <= 0) return null;
    if (!isFinite(listPrice) || listPrice < price) listPrice = price;
    var discount = Number.isFinite(Number(raw.discount))
      ? Math.round(Number(raw.discount))
      : (listPrice > 0 ? Math.max(0, Math.round((1 - price / listPrice) * 100)) : 0);
    var category = CATEGORY_LABELS[raw.category] ? raw.category : 'essentials';
    var delivery = String(raw.delivery || '쿠팡배송').trim();
    var p = {
      id: String(raw.id || ('p-' + index)),
      category: category,
      categoryLabel: CATEGORY_LABELS[category],
      brand: String(raw.brand || '').trim(),
      name: name,
      spec: String(raw.spec || '').trim(),
      unit: String(raw.unit || '').trim(),
      price: price,
      listPrice: listPrice,
      discount: discount,
      delivery: delivery,
      popularity: Number.isFinite(Number(raw.popularity)) ? Number(raw.popularity) : 0,
      checkedAt: String(raw.checked_at || raw.checkedAt || '').trim(),
      affiliateUrl: safeUrl(raw.affiliate_url || raw.url),
      image: String(raw.image || '').trim(),
      haystack: ''
    };
    p.imageSrc = /^[a-z0-9/_.-]+\.(jpg|jpeg|png|webp|svg)$/i.test(p.image)
      ? p.image
      : 'assets/products/placeholder-' + p.category + '.svg';
    p.keywords = String(raw.keywords || '');
    p.haystack = [p.name, p.brand, p.spec, p.keywords, p.categoryLabel, p.delivery]
      .join(' ').toLowerCase();
    return p;
  }

  function renderSkeletons() {
    var html = '';
    for (var i = 0; i < 6; i++) html += '<div class="skeleton-card" aria-hidden="true"></div>';
    grid.innerHTML = html;
  }

  function cardHtml(p) {
    var discountHtml = p.discount > 0
      ? '<span class="discount">' + p.discount + '%</span>'
      : '';
    var listHtml = p.discount > 0 && p.listPrice > p.price
      ? '<p class="list-price"><s>' + nf.format(p.listPrice) + '원</s></p>'
      : '';
    var specHtml = p.spec ? '<p class="card-spec">' + escapeHtml(p.spec) + '</p>' : '';
    // spec already contains category info for some; keep brand in name when missing
    var unitHtml = p.unit
      ? '<p class="unit">' + escapeHtml(p.unit) + '</p>'
      : '';
    var deliveryPlain = p.delivery.indexOf('로켓') === -1 ? ' plain' : '';
    var checkedHtml = p.checkedAt
      ? '<span class="checked">' + escapeHtml(p.checkedAt) + ' 확인</span>'
      : '';

    return (
      '<article class="card" data-id="' + escapeHtml(p.id) + '" data-category="' + escapeHtml(p.category) + '">' +
        '<a class="card-media" href="p/' + escapeHtml(p.id) + '/" tabindex="-1" aria-hidden="true">' +
          '<img src="' + escapeHtml(p.imageSrc) + '" alt="' + escapeHtml(p.name) + '" width="400" height="400" loading="lazy" decoding="async">' +
        '</a>' +
        '<div class="card-top">' +
          '<span class="badge badge-' + escapeHtml(p.category) + '">' + escapeHtml(p.categoryLabel) + '</span>' +
          '<span class="delivery' + deliveryPlain + '">' + escapeHtml(p.delivery) + '</span>' +
        '</div>' +
        '<h3 class="card-name"><a class="card-title" href="p/' + escapeHtml(p.id) + '/">' + escapeHtml(p.name) + '</a></h3>' +
        specHtml +
        '<div class="price-row">' + discountHtml +
          '<span class="price">' + nf.format(p.price) + '<span class="won">원</span></span>' +
        '</div>' +
        listHtml +
        unitHtml +
        '<div class="card-foot">' +
          checkedHtml +
          '<a class="cta" href="' + escapeHtml(p.affiliateUrl) + '" target="_blank" rel="noopener sponsored nofollow" ' +
            'aria-label="' + escapeHtml(p.name) + ' 쿠팡에서 가격 확인 (새 창)">' +
            '쿠팡에서 가격 확인' +
            '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M8 7h9v9"/></svg>' +
          '</a>' +
          '<a class="card-detail" href="p/' + escapeHtml(p.id) + '/" aria-label="' + escapeHtml(p.name) + ' 상세 가격 정보와 추이 보기">' +
            '상세·가격추이' +
          '</a>' +
        '</div>' +
      '</article>'
    );
  }

  function getFiltered() {
    var q = state.query.trim().toLowerCase();
    var tokens = q ? q.split(/\s+/) : [];
    var list = products.filter(function (p) {
      if (state.category !== 'all' && p.category !== state.category) return false;
      if (!tokens.length) return true;
      return tokens.every(function (t) { return p.haystack.indexOf(t) !== -1; });
    });
    var sortFn = SORTS[state.sort] || SORTS.discount;
    return list.slice().sort(sortFn);
  }

  function render() {
    var list = getFiltered();

    if (resultCount) resultCount.textContent = String(list.length);
    if (resultLabel) {
      var bits = [];
      if (state.category !== 'all') bits.push(CATEGORY_LABELS[state.category]);
      if (state.query.trim()) bits.push('검색어: ' + state.query.trim());
      resultLabel.textContent = bits.length ? bits.join(' · ') : '전체 상품';
    }

    if (!list.length) {
      grid.innerHTML =
        '<div class="state" role="status">' +
          '<strong>조건에 맞는 상품이 없어요</strong>' +
          '검색어를 바꾸거나 다른 카테고리를 선택해 보세요.' +
          '<br><button type="button" id="reset-filters">필터 초기화</button>' +
        '</div>';
      var resetBtn = document.getElementById('reset-filters');
      if (resetBtn) resetBtn.addEventListener('click', resetFilters);
      return;
    }

    grid.innerHTML = list.map(cardHtml).join('');
  }

  function resetFilters() {
    state.category = 'all';
    state.query = '';
    if (searchInput) searchInput.value = '';
    if (searchClear) searchClear.classList.remove('show');
    syncTabs();
    render();
    if (searchInput) searchInput.focus();
  }

  function syncTabs() {
    tabs.forEach(function (tab) {
      var active = tab.getAttribute('data-category') === state.category;
      tab.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }

  function updateCounts() {
    var counts = { all: products.length };
    products.forEach(function (p) {
      counts[p.category] = (counts[p.category] || 0) + 1;
    });
    document.querySelectorAll('[data-count]').forEach(function (el) {
      var key = el.getAttribute('data-count');
      el.textContent = String(counts[key] || 0);
    });
    if (statCount) statCount.textContent = String(products.length);
    if (products.length) {
      var avg = Math.round(products.reduce(function (s, p) { return s + p.discount; }, 0) / products.length);
      var max = products.reduce(function (m, p) { return Math.max(m, p.discount); }, 0);
      if (statAvg) statAvg.textContent = String(avg);
      if (statMax) statMax.textContent = String(max);
    }
  }

  function showError(message) {
    grid.innerHTML =
      '<div class="state" role="alert">' +
        '<strong>상품 정보를 불러오지 못했어요</strong>' +
        escapeHtml(message || '잠시 후 다시 시도해 주세요.') +
        '<br><button type="button" id="retry-load">다시 불러오기</button>' +
      '</div>';
    var retry = document.getElementById('retry-load');
    if (retry) retry.addEventListener('click', load);
  }

  function load() {
    renderSkeletons();
    fetch('data/products.json', { cache: 'no-cache' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        var rawList = Array.isArray(data) ? data : (data && Array.isArray(data.products) ? data.products : []);
        meta = (!Array.isArray(data) && data && data.meta) ? data.meta : {};
        if (updatedDate && meta.updated_at) updatedDate.textContent = meta.updated_at;
        products = rawList.map(normalizeProduct).filter(Boolean);
        if (!products.length) throw new Error('등록된 상품 데이터가 비어 있습니다.');
        updateCounts();
        render();
      })
      .catch(function (err) {
        showError(err && err.message ? err.message : '');
      });
  }

  tabs.forEach(function (tab) {
    tab.addEventListener('click', function () {
      state.category = tab.getAttribute('data-category') || 'all';
      syncTabs();
      render();
    });
  });

  if (searchInput) {
    searchInput.addEventListener('input', function () {
      state.query = searchInput.value;
      if (searchClear) searchClear.classList.toggle('show', searchInput.value.length > 0);
      render();
    });
  }

  if (searchClear) {
    searchClear.addEventListener('click', function () {
      state.query = '';
      if (searchInput) {
        searchInput.value = '';
        searchInput.focus();
      }
      searchClear.classList.remove('show');
      render();
    });
  }

  if (sortSelect) {
    sortSelect.addEventListener('change', function () {
      state.sort = SORTS[sortSelect.value] ? sortSelect.value : 'discount';
      render();
    });
  }

  // Support ?cat=essentials deep links from category cards
  try {
    var params = new URLSearchParams(window.location.search);
    var initialCat = params.get('cat');
    if (initialCat && CATEGORY_LABELS[initialCat]) state.category = initialCat;
    syncTabs();
  } catch (e) { /* noop */ }

  load();
})();
