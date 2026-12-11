// View & Modal Renderers for Arizona Market
import {
  SERVERS,
  CATEGORIES,
  DEAL_TYPES,
  ANALYTICS_ITEMS,
  VIP_PLANS,
  ONE_TIME_BOOSTS,
  AUTO_SEND_CHANNELS,
  SMART_CATEGORY_CHIPS,
  SET90_SLOTS,
  SET90_UPGRADES,
  SET90_PATCHES,
} from './data.js';
import {
  state,
  getServerById,
  getCategoryById,
  getDealTypeLabel,
  getSeller,
  formatPrice,
  formatExactNumber,
  formatCompactNumber,
  getMarketDelta,
  formatTimeAgo,
  getFilteredListings,
  getUnreadCount,
  saToVc,
  getTierBadgeLabel,
  buildVrAdText,
} from './store.js';
import { renderListingMedia } from './artwork.js';
import { icon } from './icons.js';

export function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// ==================== TOPBAR ====================
export function renderTopbar() {
  const unread = getUnreadCount();
  const favCount = state.favorites.length;
  const searchCount = state.savedSearches.length;

  const pcServers = SERVERS.filter((s) => s.group === 'pc');
  const currentServer = getServerById(state.filters.serverId);
  const serverLabel =
    state.filters.serverId === 'all'
      ? 'Все серверы (33 + VC)'
      : currentServer.name;

  const serverMenuHtml = state.serverMenuOpen
    ? `
      <div class="server-menu" role="listbox" aria-label="Список серверов">
        <button type="button" class="server-option ${state.filters.serverId === 'all' ? 'active' : ''}" data-action="pick-server" data-server="all">
          <span>Все серверы (33 + VC)</span>
        </button>
        <button type="button" class="server-option vc-opt ${state.filters.serverId === 'vc' ? 'active' : ''}" data-action="pick-server" data-server="vc">
          <span>Vice City [Межсервер]</span>
        </button>
        <div class="server-menu-group">Серверы Arizona RP (01–33)</div>
        ${pcServers
          .map(
            (s) => `
            <button type="button" class="server-option ${state.filters.serverId === s.id ? 'active' : ''}" data-action="pick-server" data-server="${s.id}">
              <span>${escapeHtml(s.name)}</span>
            </button>`
          )
          .join('')}
      </div>
    `
    : '';

  return `
    <div class="topbar-inner">
      <div class="brand" data-action="nav" data-view="catalog">
        <div class="brand-mark">
          <img src="/assets/logo.jpg" alt="A" class="brand-avatar" onerror="this.style.display='none';this.parentElement.textContent='A';" />
        </div>
        <div class="brand-text">
          <span class="brand-name">ARIZONA <span class="brand-rp-tag">RP</span></span>
          <span class="brand-sub">Market · ЦР / АБ / VC</span>
        </div>
      </div>

      <div class="server-select-wrap" id="server-dropdown">
        <button
          type="button"
          class="server-trigger ${state.serverMenuOpen ? 'open' : ''}"
          data-action="toggle-server-menu"
          aria-expanded="${state.serverMenuOpen}"
          aria-haspopup="listbox"
        >
          <span class="server-trigger-label">${escapeHtml(serverLabel)}</span>
          <span class="server-trigger-chevron">${icon('chevronDown', 14)}</span>
        </button>
        ${serverMenuHtml}
      </div>

      <div class="search-box">
        ${icon('search', 16)}
        <input
          type="text"
          id="global-search-input"
          class="search-input"
          placeholder="Поиск по названию..."
          value="${escapeHtml(state.filters.query)}"
          autocomplete="off"
        />
        ${
          state.filters.query
            ? `<button type="button" data-action="clear-search" style="position:absolute;right:8px;color:var(--text-secondary);font-size:16px;padding:2px 6px" title="Очистить">×</button>`
            : '<span class="search-kbd">/</span>'
        }
      </div>

      <div class="currency-switch" role="group" aria-label="Валюта отображения">
        <button class="currency-btn ${state.currency === 'SA$' ? 'active' : ''}" data-action="set-currency" data-currency="SA$">SA$</button>
        <button class="currency-btn ${state.currency === 'VC$' ? 'active' : ''}" data-action="set-currency" data-currency="VC$">VC$</button>
      </div>

      <nav class="topbar-nav" aria-label="Разделы">
        <button class="nav-vip-pill ${state.view === 'vip' ? 'active' : ''}" data-action="nav" data-view="vip" title="Тарифы VIP, VIP Pro, VIP Plus и Автоотправка">
          ${icon('crown', 15)}
          <span>${state.subscription ? getTierBadgeLabel(state.subscription.tier) : 'VIP'}</span>
        </button>
        <button class="nav-icon-btn ${state.view === 'auctions' ? 'active' : ''}" data-action="nav" data-view="auctions" title="Аукционы на редкие лоты">
          ${icon('bolt', 16)}
          <span class="nav-label">Аукцион</span>
          ${state.auctions.filter((a) => a.status === 'active').length > 0 ? `<span class="nav-badge">${state.auctions.filter((a) => a.status === 'active').length}</span>` : ''}
        </button>
        <button class="nav-icon-btn ${state.view === 'analytics' ? 'active' : ''}" data-action="nav" data-view="analytics" title="Аналитика цен, Сет -90, Майнинг и Депозит">
          ${icon('chart', 16)}
          <span class="nav-label">Цены</span>
        </button>
        <button class="nav-icon-btn ${state.view === 'antiscam' ? 'active' : ''}" data-action="nav" data-view="antiscam" title="Анти-Скам база и проверка продавца">
          ${icon('shield', 16)}
          <span class="nav-label">Анти-Скам</span>
        </button>
        <button class="nav-icon-btn ${state.view === 'monitoring' ? 'active' : ''}" data-action="nav" data-view="monitoring" title="Мониторинг онлайна 33 серверов Arizona RP + Vice City и акции X4">
          ${icon('server', 16)}
          <span class="nav-label">Серверы</span>
          ${state.serversMonitor.x4Payday ? '<span class="nav-badge" style="background:var(--accent-gold);color:#000">X4</span>' : ''}
        </button>
        <button class="nav-icon-btn ${state.view === 'leaders' ? 'active' : ''}" data-action="nav" data-view="leaders" title="Таблица лидеров и топ-продавцы Arizona RP Market">
          ${icon('star', 16)}
          <span class="nav-label">Топ</span>
        </button>
        <button class="nav-icon-btn ${state.view === 'searches' ? 'active' : ''}" data-action="nav" data-view="searches" title="Снайпер ЦР/АБ и сохранённые поиски">
          ${icon('bell', 16)}
          ${searchCount + state.sniperAlerts.length > 0 ? `<span class="nav-badge">${searchCount + state.sniperAlerts.length}</span>` : ''}
        </button>
        <button class="nav-icon-btn ${state.view === 'favorites' ? 'active' : ''}" data-action="nav" data-view="favorites" title="Избранное">
          ${icon('heart', 16)}
          ${favCount > 0 ? `<span class="nav-badge">${favCount}</span>` : ''}
        </button>
        <button class="nav-icon-btn ${state.view === 'chats' ? 'active' : ''}" data-action="nav" data-view="chats" title="Чаты со сделками">
          ${icon('chat', 16)}
          ${unread > 0 ? `<span class="nav-badge">${unread}</span>` : ''}
        </button>
      </nav>

      <button class="btn btn-primary" data-action="open-post-modal">
        ${icon('plus', 16)}
        <span>Подать</span>
      </button>

      ${
        state.user
          ? `<button class="user-pill" data-action="nav" data-view="my-listings" title="Личный кабинет">
               ${
                 state.user.avatar
                   ? `<img src="${escapeHtml(state.user.avatar)}" alt="" class="user-avatar" style="object-fit:cover" />`
                   : `<span class="user-avatar">${escapeHtml(state.user.nick[0].toUpperCase())}</span>`
               }
               <span>${escapeHtml(state.user.nick)}</span>
               ${state.subscription ? `<span class="badge ${state.subscription.tier === 'vip_plus' ? 'badge-vip-plus' : state.subscription.tier === 'vip_pro' ? 'badge-vip-pro' : 'badge-vip'}">${getTierBadgeLabel(state.subscription.tier)}</span>` : ''}
             </button>`
          : `<button class="btn btn-secondary" data-action="open-auth-modal">
               ${icon('telegram', 15)}
               <span>Войти</span>
             </button>`
      }
    </div>
  `;
}

export function renderMobileNav() {
  const unread = getUnreadCount();
  return `
    <button class="mobile-nav-btn ${state.view === 'catalog' ? 'active' : ''}" data-action="nav" data-view="catalog">
      ${icon('grid', 18)}
      <span>Рынок</span>
    </button>
    <button class="mobile-nav-btn ${state.view === 'auctions' ? 'active' : ''}" data-action="nav" data-view="auctions">
      ${icon('bolt', 18)}
      <span>Аукцион</span>
    </button>
    <button class="mobile-nav-btn" data-action="open-post-modal">
      ${icon('plus', 18)}
      <span>Подать</span>
    </button>
    <button class="mobile-nav-btn ${state.view === 'antiscam' ? 'active' : ''}" data-action="nav" data-view="antiscam">
      ${icon('shield', 18)}
      <span>Анти-Скам</span>
    </button>
    <button class="mobile-nav-btn ${state.view === 'my-listings' ? 'active' : ''}" data-action="nav" data-view="my-listings">
      ${icon('user', 18)}
      <span>Профиль</span>
    </button>
  `;
}

// ==================== LISTING CARD ====================
export function renderListingCard(item) {
  const server = getServerById(item.serverId);
  const seller = getSeller(item.sellerId);
  const isFav = state.favorites.includes(item.id);
  const isCompared = state.compareIds.includes(item.id);
  const altCurrency = state.currency === 'SA$' ? 'VC$' : 'SA$';
  const paybackDays =
    item.category === 'businesses' && item.dailyIncomeSA > 0
      ? Math.round(item.priceSA / item.dailyIncomeSA)
      : 0;

  const tierClass =
    item.vipTier === 'vip_plus'
      ? 'vip-plus-card'
      : item.vipTier === 'vip_pro'
        ? 'vip-pro-card'
        : item.vip
          ? 'vip-card'
          : '';

  const tierBadge =
    item.vipTier === 'vip_plus'
      ? '<span class="badge badge-vip-plus">VIP PLUS</span>'
      : item.vipTier === 'vip_pro'
        ? '<span class="badge badge-vip-pro">VIP PRO</span>'
        : item.vip
          ? '<span class="badge badge-vip">VIP</span>'
          : '';

  return `
    <article class="listing-card ${tierClass}" data-action="open-listing" data-id="${item.id}">
      <div class="card-media">
        ${renderListingMedia(item)}
        <div class="card-badges-top">
          ${tierBadge}
          ${item.urgent ? '<span class="badge badge-urgent">Срочно</span>' : ''}
          <span class="badge badge-deal-${item.dealType}">${getDealTypeLabel(item.dealType)}</span>
          <span class="badge badge-server">${escapeHtml(server.short)}</span>
          ${item.vcAvailable && item.serverId !== 'vc' ? '<span class="badge badge-vc">VC</span>' : ''}
          ${item.autoSendEnabled ? '<span class="badge badge-autosend">Авто</span>' : ''}
        </div>
        <button
          class="fav-btn ${isFav ? 'active' : ''}"
          data-action="toggle-fav"
          data-id="${item.id}"
          aria-label="${isFav ? 'Убрать из избранного' : 'Добавить в избранное'}"
        >
          ${icon(isFav ? 'heartFilled' : 'heart', 15)}
        </button>
      </div>

      <div class="card-body">
        <div>
          <div class="card-price-row">
            <div class="card-price tabular">
              ${formatPrice(item.priceSA)}${item.priceUnit ? `<span class="unit"> ${escapeHtml(item.priceUnit)}</span>` : ''}
            </div>
          </div>
          <div class="card-alt-price tabular">≈ ${formatPrice(item.priceSA, altCurrency)}</div>
        </div>

        <h3 class="card-title">${escapeHtml(item.title)}</h3>

        <div class="card-tags">
          ${paybackDays > 0 ? `<span class="delta-pill delta-good">Окупаемость ~${paybackDays} дн.</span>` : ''}
          ${(item.tags || []).slice(0, 4).map((t) => `<span class="tag-chip">${escapeHtml(t)}</span>`).join('')}
        </div>

        <div class="card-footer">
          <div class="seller-mini">
            <span class="${seller.online ? 'online-dot' : 'offline-dot'}" title="${seller.online ? 'В сети' : 'Не в сети'}"></span>
            <span class="seller-nick">${escapeHtml(seller.nick)}</span>
            ${seller.verified ? `<span style="color:#38BDF8;display:inline-flex" title="Проверенный продавец">${icon('verified', 13)}</span>` : ''}
          </div>
          <div style="display:flex;align-items:center;gap:8px">
            <button
              type="button"
              class="tag-chip"
              style="cursor:pointer;${isCompared ? 'border-color:var(--accent-primary);color:#fff;background:var(--accent-primary-soft)' : ''}"
              data-action="toggle-compare"
              data-id="${item.id}"
              title="Добавить в сравнение (до 3 лотов)"
            >${isCompared ? 'В сравнении' : 'Сравнить'}</button>
            <div class="rating-chip tabular" title="Рейтинг и выполненные сделки">
              ${icon('star', 12)} ${seller.deals > 0 ? `${seller.rating} (${seller.deals})` : '0'}
            </div>
          </div>
        </div>
      </div>
    </article>
  `;
}

// ==================== CATALOG VIEW ====================
export function renderCatalogView() {
  const listings = getFilteredListings();
  const activeCat = getCategoryById(state.filters.category);
  const activeServer = getServerById(state.filters.serverId);

  const countByCat = {};
  state.listings.forEach((l) => {
    countByCat[l.category] = (countByCat[l.category] || 0) + 1;
  });

  const headingTitle =
    state.filters.category === 'all'
      ? state.filters.serverId === 'all'
        ? 'Актуальные лоты Arizona RP'
        : `Лоты сервера ${activeServer.name}`
      : `${activeCat.name}${state.filters.serverId !== 'all' ? ` — ${activeServer.short}` : ''}`;

  return `
    <section class="market-strip" aria-label="Сводка Arizona Role Play">
      <div class="market-strip-left">
        <div class="market-stat">
          <strong style="color:var(--accent-primary)">Arizona Role Play</strong>
          <span style="color:var(--text-muted)">·</span>
          <span>Курс VC$:</span>
          <strong class="gold tabular">1 VC$ =</strong>
          <input
            type="number"
            id="vc-rate-input"
            class="vc-rate-input tabular"
            value="${state.vcRate}"
            min="50"
            max="300"
            title="Изменить курс VC$ к SA$"
          />
          <strong class="gold">SA$</strong>
        </div>
      </div>

      <div class="deal-tabs" role="tablist" aria-label="Тип сделки">
        ${DEAL_TYPES.map(
          (d) => `
          <button
            class="deal-tab ${state.filters.dealType === d.id ? 'active' : ''}"
            data-action="set-deal-type"
            data-deal="${d.id}"
          >${d.name}</button>`
        ).join('')}
      </div>
    </section>

    <div class="category-rail" aria-label="Категории товаров">
      ${CATEGORIES.map((cat) => {
        const count = cat.id === 'all' ? state.listings.length : countByCat[cat.id] || 0;
        return `
          <button class="cat-pill ${state.filters.category === cat.id ? 'active' : ''}" data-action="set-category" data-category="${cat.id}">
            ${icon(cat.icon, 15)}
            <span>${cat.name}</span>
            <span class="cat-count tabular">${count}</span>
          </button>`;
      }).join('')}
    </div>

    <div class="catalog-layout">
      <aside class="filter-sidebar" aria-label="Фильтры">
        <div class="sidebar-header">
          <span class="sidebar-title">Фильтры</span>
          <button class="filter-reset-btn" data-action="reset-filters">Сбросить</button>
        </div>

        <div class="filter-group">
          <label class="filter-label">Цена в млн (${state.currency})</label>
          <div class="price-range-row">
            <input type="number" id="filter-min-price" class="field-input tabular" placeholder="От" value="${escapeHtml(state.filters.minPrice)}" />
            <input type="number" id="filter-max-price" class="field-input tabular" placeholder="До" value="${escapeHtml(state.filters.maxPrice)}" />
          </div>
        </div>

        <label class="toggle-row">
          <span>Доступно на Vice City</span>
          <input type="checkbox" id="filter-vc-only" ${state.filters.vcOnly ? 'checked' : ''} />
        </label>

        <label class="toggle-row">
          <span>Только проверенные</span>
          <input type="checkbox" id="filter-verified-only" ${state.filters.verifiedOnly ? 'checked' : ''} />
        </label>

        ${
          SMART_CATEGORY_CHIPS[state.filters.category]
            ? `
            <div class="filter-group">
              <label class="filter-label">Умные фильтры (${escapeHtml(activeCat.name)})</label>
              <div class="smart-chips-wrap">
                ${SMART_CATEGORY_CHIPS[state.filters.category]
                  .map(
                    (chip) => `
                    <button type="button" class="smart-chip ${state.filters.smartTags.includes(chip) ? 'active' : ''}" data-action="toggle-smart-tag" data-tag="${escapeHtml(chip)}">
                      ${escapeHtml(chip)}
                    </button>`
                  )
                  .join('')}
              </div>
            </div>`
            : ''
        }

        <div class="sidebar-divider"></div>

        <button class="btn btn-gold" data-action="save-search">
          ${icon('bell', 15)}
          <span>Сохранить поиск</span>
        </button>
      </aside>

      <section>
        <div class="catalog-toolbar">
          <div class="catalog-heading">
            <h1>${escapeHtml(headingTitle)}</h1>
            <span class="catalog-count tabular">Найдено: ${listings.length}</span>
          </div>

          <div class="toolbar-controls">
            <button type="button" class="btn btn-secondary btn-sm" data-action="open-buy-request">
              Заявка на скупку
            </button>
            <select id="catalog-sort-select" class="sort-select" aria-label="Сортировка">
              <option value="newest" ${state.filters.sort === 'newest' ? 'selected' : ''}>Сначала свежие</option>
              <option value="cheapest" ${state.filters.sort === 'cheapest' ? 'selected' : ''}>Сначала дешевле</option>
              <option value="expensive" ${state.filters.sort === 'expensive' ? 'selected' : ''}>Сначала дороже</option>
              <option value="popular" ${state.filters.sort === 'popular' ? 'selected' : ''}>Популярные</option>
            </select>
          </div>
        </div>

        ${
          listings.length
            ? `<div class="listings-grid">${listings.map(renderListingCard).join('')}</div>`
            : `<div class="empty-state">
                 <h3>${state.listings.length ? 'По этим фильтрам лотов нет' : 'Объявлений пока нет'}</h3>
                 <p>${state.listings.length ? 'Попробуйте сбросить фильтры или выбрать «Все серверы».' : 'Разместите первое объявление — оно сразу появится в каталоге.'}</p>
                 <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:center">
                   <button class="btn btn-primary" data-action="open-post-modal">${icon('plus', 15)}<span>Подать объявление</span></button>
                   ${state.listings.length ? '<button class="btn btn-secondary" data-action="reset-filters">Сбросить фильтры</button>' : ''}
                 </div>
               </div>`
        }
        ${
          state.compareIds.length
            ? `
            <div class="compare-bar">
              <span style="font-size:13px;font-weight:600">К сравнению: ${state.compareIds.length} / 3</span>
              <div style="display:flex;gap:8px">
                <button type="button" class="btn btn-primary btn-sm" data-action="open-compare-modal">Сравнить</button>
                <button type="button" class="btn btn-ghost btn-sm" data-action="clear-compare">Очистить</button>
              </div>
            </div>`
            : ''
        }
      </section>
    </div>
  `;
}

// ==================== ANALYTICS VIEW ====================
function buildSvgPriceChart(history) {
  const w = 640;
  const h = 200;
  const padL = 56;
  const padR = 18;
  const padT = 18;
  const padB = 28;
  const minVal = Math.min(...history);
  const maxVal = Math.max(...history);
  const min = minVal * 0.97;
  const max = maxVal * 1.03;
  const mid = (min + max) / 2;
  const range = max - min || 1;

  const pts = history.map((val, idx) => {
    const x = padL + (idx / (history.length - 1)) * (w - padL - padR);
    const y = h - padB - ((val - min) / range) * (h - padT - padB);
    return { x, y, val };
  });

  const fmtAxis = (v) => (v >= 1 ? `${v.toFixed(1)}кк` : `${Math.round(v * 1000)}к`);
  const linePath = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
  const areaPath = `${linePath} L${pts[pts.length - 1].x.toFixed(1)},${h - padB} L${pts[0].x.toFixed(1)},${h - padB} Z`;

  return `
    <svg viewBox="0 0 ${w} ${h}" width="100%" height="100%">
      <defs>
        <linearGradient id="chartAreaGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#E62E4D" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="#E62E4D" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <g stroke="rgba(255,255,255,0.06)" stroke-width="1">
        <line x1="${padL}" y1="${padT}" x2="${w - padR}" y2="${padT}"/>
        <line x1="${padL}" y1="${(padT + h - padB) / 2}" x2="${w - padR}" y2="${(padT + h - padB) / 2}"/>
        <line x1="${padL}" y1="${h - padB}" x2="${w - padR}" y2="${h - padB}"/>
      </g>
      <g fill="#7A8499" font-size="11" font-family="Onest, sans-serif">
        <text x="${padL - 8}" y="${padT + 4}" text-anchor="end">${fmtAxis(max)}</text>
        <text x="${padL - 8}" y="${(padT + h - padB) / 2 + 4}" text-anchor="end">${fmtAxis(mid)}</text>
        <text x="${padL - 8}" y="${h - padB + 4}" text-anchor="end">${fmtAxis(min)}</text>
        <text x="${padL}" y="${h - 8}" text-anchor="start">30 дн назад</text>
        <text x="${(padL + w - padR) / 2}" y="${h - 8}" text-anchor="middle">15 дн назад</text>
        <text x="${w - padR}" y="${h - 8}" text-anchor="end">Сегодня</text>
      </g>
      <path d="${areaPath}" fill="url(#chartAreaGrad)"/>
      <path d="${linePath}" fill="none" stroke="#E62E4D" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>
      ${pts
        .map(
          (p, i) => `
          <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${i === pts.length - 1 ? 4.5 : 2.8}" fill="${i === pts.length - 1 ? '#F2A93B' : '#E62E4D'}">
            <title>${p.val} млн VC$</title>
          </circle>`
        )
        .join('')}
    </svg>
  `;
}

export function renderAnalyticsView() {
  const aq = (state.analyticsQuery || '').trim().toLowerCase();
  const filteredRows = ANALYTICS_ITEMS.filter((item) => {
    if (state.analyticsCategory !== 'all' && item.category !== state.analyticsCategory) return false;
    if (aq && !item.name.toLowerCase().includes(aq)) return false;
    return true;
  });

  const selected =
    filteredRows.find((i) => i.id === state.selectedAnalyticsId) ||
    filteredRows[0] ||
    ANALYTICS_ITEMS[0];

  const selectedAvgSA = selected.avgVC * state.vcRate;
  const { buyPriceVC, sellPriceVC, commissionPct, rate } = state.calc;
  const commissionVC = Math.round((sellPriceVC * commissionPct) / 100);
  const netProfitVC = sellPriceVC - buyPriceVC - commissionVC;
  const netProfitSA = netProfitVC * rate;
  const roiPct = buyPriceVC > 0 ? ((netProfitVC / buyPriceVC) * 100).toFixed(1) : '0.0';

  return `
    <div class="page-head">
      <div>
        <h1>Цены и инструменты Arizona RP</h1>
      </div>
      <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
    </div>

    <div class="profile-tabs" role="tablist">
      <button class="profile-tab ${state.analyticsTab === 'prices' ? 'active' : ''}" data-action="set-analytics-tab" data-tab="prices">Цены Vice City</button>
      <button class="profile-tab ${state.analyticsTab === 'set90' ? 'active' : ''}" data-action="set-analytics-tab" data-tab="set90">Конструктор сета -90</button>
      <button class="profile-tab ${state.analyticsTab === 'vc_arb' ? 'active' : ''}" data-action="set-analytics-tab" data-tab="vc_arb">Перенос через VC</button>
      <button class="profile-tab ${state.analyticsTab === 'economy' ? 'active' : ''}" data-action="set-analytics-tab" data-tab="economy">Майнинг / Депозит / AZ</button>
      <button class="profile-tab ${state.analyticsTab === 'trade' ? 'active' : ''}" data-action="set-analytics-tab" data-tab="trade">⚖️ Обмен (Трейд)</button>
      <button class="profile-tab ${state.analyticsTab === 'enchant' ? 'active' : ''}" data-action="set-analytics-tab" data-tab="enchant">⚒️ Заточка</button>
      <button class="profile-tab ${state.analyticsTab === 'pricemap' ? 'active' : ''}" data-action="set-analytics-tab" data-tab="pricemap">🗺️ Карта 33+VC</button>
      <button class="profile-tab ${state.analyticsTab === 'radar' ? 'active' : ''}" data-action="set-analytics-tab" data-tab="radar">🔥 VIP-Радар сливов</button>
    </div>

    ${
      state.analyticsTab === 'set90'
        ? renderSet90Builder()
        : state.analyticsTab === 'vc_arb'
          ? renderVcArbitrageCalc()
          : state.analyticsTab === 'economy'
            ? renderEconomyCalc()
            : state.analyticsTab === 'trade'
              ? renderTradeCalc()
              : state.analyticsTab === 'enchant'
                ? renderEnchantCalc()
                : state.analyticsTab === 'pricemap'
                  ? renderPriceMapView()
                  : state.analyticsTab === 'radar'
                    ? renderVipDealRadar()
                    : `
    <div class="analytics-grid">
      <div class="panel">
        <div class="panel-header">
          <div>
            <div class="panel-title">${escapeHtml(selected.name)}</div>
            <div style="font-size:12.5px;color:var(--text-secondary)">Средняя цена Vice City за 30 дней (курс 1 VC$ = ${state.vcRate} SA$)</div>
          </div>
          <span class="delta-pill ${selected.change7d >= 0 ? 'delta-good' : 'delta-high'}">
            ${selected.change7d >= 0 ? '+' : ''}${selected.change7d}% за 7д
          </span>
        </div>

        <div class="chart-stats-row">
          <div class="mini-stat">
            <div class="mini-stat-label">Средняя VC$</div>
            <div class="mini-stat-value tabular" style="color:var(--accent-gold)">${formatCompactNumber(selected.avgVC)} VC$</div>
          </div>
          <div class="mini-stat">
            <div class="mini-stat-label">Средняя SA$</div>
            <div class="mini-stat-value tabular">${formatCompactNumber(selectedAvgSA)} SA$</div>
          </div>
          <div class="mini-stat">
            <div class="mini-stat-label">Сделок / 24ч</div>
            <div class="mini-stat-value tabular">${selected.volume24h}</div>
          </div>
          <div class="mini-stat">
            <div class="mini-stat-label">Ликвидность</div>
            <div class="mini-stat-value" style="color:var(--accent-emerald)">${selected.liquidity}</div>
          </div>
        </div>

        <div class="chart-wrap">
          ${buildSvgPriceChart(selected.history)}
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">Калькулятор перекупа</div>
        </div>

        <div class="calc-form">
          <div class="filter-group">
            <label class="filter-label">Цена скупки (VC$)</label>
            <input type="number" id="calc-buy" class="field-input tabular" value="${buyPriceVC}" step="100000" />
          </div>
          <div class="filter-group">
            <label class="filter-label">Цена продажи (VC$)</label>
            <input type="number" id="calc-sell" class="field-input tabular" value="${sellPriceVC}" step="100000" />
          </div>
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Комиссия ЦР (%)</label>
              <select id="calc-comm" class="field-select">
                <option value="1" ${commissionPct === 1 ? 'selected' : ''}>1% (ADD VIP + Улучш.)</option>
                <option value="2" ${commissionPct === 2 ? 'selected' : ''}>2% (ADD VIP)</option>
                <option value="4" ${commissionPct === 4 ? 'selected' : ''}>4% (Обычная лавка)</option>
                <option value="9" ${commissionPct === 9 ? 'selected' : ''}>9% (Без VIP)</option>
              </select>
            </div>
            <div class="filter-group">
              <label class="filter-label">Курс (1 VC$ = SA$)</label>
              <input type="number" id="calc-rate" class="field-input tabular" value="${rate}" />
            </div>
          </div>

          <div class="calc-result tabular">
            <div class="calc-row">
              <span>Комиссия системы:</span>
              <span>-${formatExactNumber(commissionVC)} VC$</span>
            </div>
            <div class="calc-row">
              <span>Окупаемость (ROI):</span>
              <span>${roiPct}%</span>
            </div>
            <div class="calc-row ${netProfitVC >= 0 ? 'profit' : 'loss'}">
              <span>Чистая прибыль:</span>
              <span>${netProfitVC >= 0 ? '+' : ''}${formatCompactNumber(netProfitVC)} VC$</span>
            </div>
            <div class="calc-row">
              <span>В виртах SA$:</span>
              <strong style="color:var(--text-primary)">${netProfitSA >= 0 ? '+' : ''}${formatCompactNumber(netProfitSA)} SA$</strong>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="panel-title">Справочник цен Arizona RP (${filteredRows.length})</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <input
            type="text"
            id="analytics-search-input"
            class="field-input"
            style="width:240px"
            placeholder="Поиск по названию (кирка, ADD, шар)..."
            value="${escapeHtml(state.analyticsQuery)}"
            autocomplete="off"
          />
          <select id="analytics-cat-select" class="sort-select">
            <option value="all" ${state.analyticsCategory === 'all' ? 'selected' : ''}>Все категории</option>
            <option value="accessories" ${state.analyticsCategory === 'accessories' ? 'selected' : ''}>Аксессуары ЦР</option>
            <option value="vehicles" ${state.analyticsCategory === 'vehicles' ? 'selected' : ''}>Автобазар</option>
            <option value="skins" ${state.analyticsCategory === 'skins' ? 'selected' : ''}>Скины</option>
            <option value="resources" ${state.analyticsCategory === 'resources' ? 'selected' : ''}>Ресурсы и VIP</option>
            <option value="guards" ${state.analyticsCategory === 'guards' ? 'selected' : ''}>Охранники</option>
          </select>
        </div>
      </div>
      <div class="data-table-wrap">
        <table class="data-table tabular">
          <thead>
            <tr>
              <th>Предмет</th>
              <th>Средняя VC$</th>
              <th>Средняя SA$</th>
              <th>Коридор цен (VC$)</th>
              <th>7 дней</th>
              <th>Сделок / 24ч</th>
              <th>Ликвидность</th>
            </tr>
          </thead>
          <tbody>
            ${
              filteredRows.length
                ? filteredRows
                    .map(
                      (row) => `
                      <tr class="${row.id === selected.id ? 'active-row' : ''}" data-action="select-analytics" data-id="${row.id}">
                        <td><strong>${escapeHtml(row.name)}</strong></td>
                        <td style="color:var(--accent-gold);font-weight:700">${formatCompactNumber(row.avgVC)} VC$</td>
                        <td>${formatCompactNumber(row.avgVC * state.vcRate)} SA$</td>
                        <td style="color:var(--text-secondary)">${formatCompactNumber(row.minVC)} — ${formatCompactNumber(row.maxVC)}</td>
                        <td class="${row.change7d >= 0 ? 'trend-up' : 'trend-down'}">${row.change7d >= 0 ? '+' : ''}${row.change7d}%</td>
                        <td>${row.volume24h}</td>
                        <td>${row.liquidity}</td>
                      </tr>`
                    )
                    .join('')
                : '<tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:24px">Ничего не найдено по этому названию</td></tr>'
            }
          </tbody>
        </table>
      </div>
    </div>
    `
    }
  `;
}

function renderSet90Builder() {
  let totalVC = 0;
  let totalDef = 0;
  let totalDmg = 0;
  let totalCrit = 0;
  let totalStun = 0;

  const slotCards = SET90_SLOTS.map((slotDef) => {
    const sel = state.set90[slotDef.slot] || { itemId: 'none', upgrade: 0, patch: 'none' };
    const item = slotDef.items.find((i) => i.id === sel.itemId) || slotDef.items[0];
    const upg = SET90_UPGRADES.find((u) => u.id === Number(sel.upgrade)) || SET90_UPGRADES[0];
    const patch = SET90_PATCHES.find((p) => p.id === sel.patch) || SET90_PATCHES[0];

    if (item.id !== 'none') {
      const slotVC = Math.round(item.priceVC * upg.mult) + patch.priceVC;
      totalVC += slotVC;
      totalDef += item.def + upg.defBonus + patch.def;
      totalDmg += item.dmg + upg.dmgBonus + patch.dmg;
      totalCrit += item.crit + patch.crit;
      totalStun += item.stun + patch.stun;
    }

    return `
      <div class="set90-slot-card">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <strong style="font-size:13.5px">${escapeHtml(slotDef.label)}</strong>
          <span class="tabular" style="font-size:12px;color:var(--accent-gold)">
            ${item.id !== 'none' ? formatCompactNumber(Math.round(item.priceVC * upg.mult) + patch.priceVC) + ' VC$' : '—'}
          </span>
        </div>
        <select class="field-select set90-item-select" data-slot="${slotDef.slot}">
          ${slotDef.items.map((it) => `<option value="${it.id}" ${it.id === item.id ? 'selected' : ''}>${escapeHtml(it.name)}</option>`).join('')}
        </select>
        <div class="form-grid-2">
          <select class="field-select set90-upg-select" data-slot="${slotDef.slot}">
            ${SET90_UPGRADES.map((u) => `<option value="${u.id}" ${u.id === upg.id ? 'selected' : ''}>Заточка ${u.label}</option>`).join('')}
          </select>
          <select class="field-select set90-patch-select" data-slot="${slotDef.slot}">
            ${SET90_PATCHES.map((p) => `<option value="${p.id}" ${p.id === patch.id ? 'selected' : ''}>${escapeHtml(p.label)}</option>`).join('')}
          </select>
        </div>
      </div>
    `;
  }).join('');

  const cappedDef = Math.min(90, totalDef);
  const totalSA = totalVC * state.vcRate;

  return `
    <div class="chart-stats-row" style="margin-bottom:16px">
      <div class="mini-stat">
        <div class="mini-stat-label">Защита (кап -90%)</div>
        <div class="mini-stat-value tabular" style="color:${cappedDef >= 90 ? 'var(--accent-emerald)' : 'var(--text-primary)'}">-${cappedDef}% ${totalDef > 90 ? `(${totalDef}%)` : ''}</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Урон / Крит / Оглуш.</div>
        <div class="mini-stat-value tabular">+${totalDmg} / +${totalCrit}% / +${totalStun}%</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Итого в VC$</div>
        <div class="mini-stat-value tabular" style="color:var(--accent-gold)">${formatCompactNumber(totalVC)} VC$</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Итого в SA$ (1:${state.vcRate})</div>
        <div class="mini-stat-value tabular">${formatCompactNumber(totalSA)} SA$</div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="panel-title">Сборка 8 слотов Arizona RP</div>
        <button type="button" class="btn btn-primary btn-sm" data-action="search-set-parts">Найти детали в каталоге</button>
      </div>
      <div class="set90-grid">${slotCards}</div>
    </div>
  `;
}

function renderVcArbitrageCalc() {
  const a = state.vcArb;
  const buySrv = getServerById(a.buyServerId);
  const sellSrv = getServerById(a.sellServerId);
  const buyRate = Number(a.customBuyRate) > 0 ? Number(a.customBuyRate) : (buySrv.vcRate || 105);
  const sellRate = Number(a.customSellRate) > 0 ? Number(a.customSellRate) : (sellSrv.vcRate || 105);
  const flightCostSA = Math.max(0, Number(a.flightCostSA ?? 300000));
  const flightVC = buyRate > 0 ? Math.round(flightCostSA / buyRate) : 0;

  const costInVC = buyRate > 0 ? Math.round(a.buyPriceSA / buyRate) : 0;
  const grossSellVC = sellRate > 0 ? Math.round(a.sellPriceSA / sellRate) : 0;
  const feeVC = Math.round((grossSellVC * a.commPct) / 100);
  const netProfitVC = grossSellVC - costInVC - feeVC - flightVC;
  const netProfitSA = netProfitVC * sellRate;
  const totalCostVC = costInVC + flightVC;
  const roi = totalCostVC > 0 ? ((netProfitVC / totalCostVC) * 100).toFixed(1) : '0.0';

  const srvOpts = (selId) =>
    SERVERS.filter((s) => s.id !== 'all')
      .map((s) => `<option value="${s.id}" ${s.id === selId ? 'selected' : ''}>${escapeHtml(s.name)} (курс ${s.vcRate})</option>`)
      .join('');

  return `
    <div class="analytics-grid">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">Калькулятор перелёта и арбитража Vice City</div>
        </div>
        <div class="calc-form">
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Сервер покупки</label>
              <select id="arb-buy-srv" class="field-select">${srvOpts(a.buyServerId)}</select>
            </div>
            <div class="filter-group">
              <label class="filter-label">Сервер продажи</label>
              <select id="arb-sell-srv" class="field-select">${srvOpts(a.sellServerId)}</select>
            </div>
          </div>
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Курс покупки VC$ (SA$)</label>
              <input type="number" id="arb-buy-rate" class="field-input tabular" value="${buyRate}" min="50" max="500" />
            </div>
            <div class="filter-group">
              <label class="filter-label">Курс продажи VC$ (SA$)</label>
              <input type="number" id="arb-sell-rate" class="field-input tabular" value="${sellRate}" min="50" max="500" />
            </div>
          </div>
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Цена покупки (SA$)</label>
              <input type="number" id="arb-buy-sa" class="field-input tabular" value="${a.buyPriceSA}" step="10000000" />
            </div>
            <div class="filter-group">
              <label class="filter-label">Ожидаемая продажа (SA$)</label>
              <input type="number" id="arb-sell-sa" class="field-input tabular" value="${a.sellPriceSA}" step="10000000" />
            </div>
          </div>
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Комиссия ЦР / лавки (%)</label>
              <select id="arb-comm" class="field-select">
                <option value="1" ${a.commPct === 1 ? 'selected' : ''}>1% (ADD VIP + улучшение)</option>
                <option value="2" ${a.commPct === 2 ? 'selected' : ''}>2% (ADD VIP)</option>
                <option value="3" ${a.commPct === 3 ? 'selected' : ''}>3% (Premium / Titan VIP)</option>
                <option value="4" ${a.commPct === 4 ? 'selected' : ''}>4% (Обычная лавка)</option>
                <option value="5" ${a.commPct === 5 ? 'selected' : ''}>5% (Центральный рынок)</option>
              </select>
            </div>
            <div class="filter-group">
              <label class="filter-label">Перелёт / билеты (SA$)</label>
              <input type="number" id="arb-flight-sa" class="field-input tabular" value="${flightCostSA}" step="100000" />
            </div>
          </div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">Итог VC-арбитража</div>
          <span class="delta-pill ${netProfitVC > 0 ? 'delta-good' : 'delta-high'}">${netProfitVC > 0 ? 'Выгодно' : 'В минус'}</span>
        </div>
        <div class="calc-result tabular">
          <div class="calc-row">
            <span>Курс покупки (${escapeHtml(buySrv.short)}):</span>
            <strong>1 VC$ = ${buyRate} SA$</strong>
          </div>
          <div class="calc-row">
            <span>Курс продажи (${escapeHtml(sellSrv.short)}):</span>
            <strong>1 VC$ = ${sellRate} SA$</strong>
          </div>
          <div class="calc-row">
            <span>Себестоимость в VC$:</span>
            <span>${formatCompactNumber(costInVC)} VC$</span>
          </div>
          <div class="calc-row">
            <span>Комиссия сделки (${a.commPct}%):</span>
            <span>-${formatCompactNumber(feeVC)} VC$</span>
          </div>
          <div class="calc-row">
            <span>Перелёт (аэропорт):</span>
            <span>-${formatCompactNumber(flightVC)} VC$ (${formatCompactNumber(flightCostSA)} SA$)</span>
          </div>
          <div class="calc-row">
            <span>ROI переноса:</span>
            <strong>${roi}%</strong>
          </div>
          <div class="calc-row ${netProfitVC >= 0 ? 'profit' : 'loss'}">
            <span>Чистая прибыль (VC$):</span>
            <span>${netProfitVC >= 0 ? '+' : ''}${formatCompactNumber(netProfitVC)} VC$</span>
          </div>
          <div class="calc-row">
            <span>Чистая прибыль (${escapeHtml(sellSrv.short)} SA$):</span>
            <strong style="color:var(--text-primary)">${netProfitSA >= 0 ? '+' : ''}${formatCompactNumber(netProfitSA)} SA$</strong>
          </div>
        </div>
      </div>
    </div>
  `;
}

// ==================== CHATS VIEW ====================
export function renderChatsView() {
  const activeChat = state.chats.find((c) => c.id === state.activeChatId) || state.chats[0];

  if (!state.chats.length) {
    return `
      <div class="empty-state">
        <h3>У вас пока нет активных диалогов</h3>
        <p>Откройте любое объявление в каталоге и нажмите «Написать продавцу», чтобы обсудить сделку или предложить торг.</p>
        <button class="btn btn-primary" data-action="nav" data-view="catalog">Перейти в каталог</button>
      </div>
    `;
  }

  const activeSeller = activeChat ? getSeller(activeChat.sellerId) : null;
  const activeListing = activeChat ? state.listings.find((l) => l.id === activeChat.listingId) : null;

  return `
    <div class="page-head">
      <div>
        <h1>Чаты</h1>
      </div>
    </div>

    <div class="chats-shell">
      <div class="chat-list">
        <div class="chat-list-header">Диалоги (${state.chats.length})</div>
        ${state.chats
          .map((chat) => {
            const seller = getSeller(chat.sellerId);
            const lot = state.listings.find((l) => l.id === chat.listingId);
            const lastMsg = chat.messages[chat.messages.length - 1];
            return `
              <div class="chat-item ${chat.id === activeChat?.id ? 'active' : ''}" data-action="select-chat" data-id="${chat.id}">
                <div class="chat-item-top">
                  <span class="chat-item-nick">${escapeHtml(seller.nick)}</span>
                  ${chat.unread ? `<span class="badge badge-deal-sell">${chat.unread}</span>` : `<span style="font-size:11px;color:var(--text-muted)">${lastMsg?.time || ''}</span>`}
                </div>
                <div class="chat-item-lot">${escapeHtml(lot?.title || 'Объявление удалено')}</div>
                <div class="chat-item-preview">${escapeHtml(lastMsg?.text || '')}</div>
              </div>`;
          })
          .join('')}
      </div>

      <div class="chat-thread">
        ${
          activeChat && activeSeller
            ? `
            <div class="chat-thread-head">
              <div>
                <div style="display:flex;align-items:center;gap:8px">
                  <strong>${escapeHtml(activeSeller.nick)}</strong>
                  <span style="font-size:12px;color:var(--text-secondary)">${escapeHtml(activeSeller.tg)}</span>
                </div>
                ${
                  activeListing
                    ? `<div style="font-size:12.5px;color:var(--accent-gold);margin-top:2px">
                         ${escapeHtml(activeListing.title)} — ${formatPrice(activeListing.priceSA)}
                       </div>`
                    : ''
                }
              </div>
              <div style="display:flex;gap:8px">
                ${activeListing ? `<button class="btn btn-ghost btn-sm" data-action="open-listing" data-id="${activeListing.id}">Открыть лот</button>` : ''}
                <button class="btn btn-secondary btn-sm" data-action="open-seller" data-id="${activeSeller.id}">Профиль</button>
              </div>
            </div>

            <div class="chat-messages" id="chat-messages-box">
              ${activeChat.messages
                .map(
                  (m) => `
                  <div class="msg-bubble msg-${m.sender}">
                    <div>${escapeHtml(m.text)}</div>
                    ${m.sender !== 'system' ? `<span class="msg-time">${m.time}</span>` : ''}
                  </div>`
                )
                .join('')}
            </div>

            <div class="quick-replies">
              <button class="quick-chip" data-action="quick-msg" data-text="Привет! Лот еще актуален?">Актуально?</button>
              <button class="quick-chip" data-action="quick-msg" data-text="Готов забрать на Vice City через 10 минут!">Заберу на VC</button>
              <button class="quick-chip" data-action="quick-msg" data-text="Торг уместен при быстрой сделке?">Торг уместен?</button>
              <button class="quick-chip" data-action="quick-msg" data-text="Скинь пожалуйста скрин финки / характеристик.">Скрин финки</button>
            </div>

            <form class="chat-composer" id="chat-send-form" data-chat-id="${activeChat.id}">
              <input type="text" id="chat-input" class="field-input" placeholder="Напишите сообщение продавцу..." autocomplete="off" />
              <button type="submit" class="btn btn-primary">${icon('send', 15)}<span>Отправить</span></button>
            </form>
          `
            : ''
        }
      </div>
    </div>
  `;
}

// ==================== FAVORITES VIEW ====================
export function renderFavoritesView() {
  const favListings = state.listings.filter((l) => state.favorites.includes(l.id));
  return `
    <div class="page-head">
      <div>
        <h1>Избранное</h1>
      </div>
      <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
    </div>
    ${
      favListings.length
        ? `<div class="listings-grid">${favListings.map(renderListingCard).join('')}</div>`
        : `<div class="empty-state">
             <h3>В избранном пока пусто</h3>
             <p>Нажимайте на сердечко на карточках, чтобы быстро возвращаться к выгодным предложениям.</p>
             <button class="btn btn-primary" data-action="nav" data-view="catalog">Найти лоты</button>
           </div>`
    }
  `;
}

// ==================== SAVED SEARCHES VIEW ====================
export function renderSavedSearchesView() {
  const srvOpts = SERVERS.map((s) => `<option value="${s.id}">${escapeHtml(s.name)}</option>`).join('');
  return `
    <div class="page-head">
      <div>
        <h1>Снайпер ЦР / АБ и сохранённые поиски</h1>
      </div>
      <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
    </div>

    <section class="panel" style="margin-bottom:20px">
      <div class="panel-header">
        <div>
          <div class="panel-title">🎯 Снайпер лотов в Telegram</div>
          <div style="font-size:12.5px;color:var(--text-secondary)">Как только на площадке появится подходящий лот, @arizona_market_auth_bot мгновенно напишет вам в личку.</div>
        </div>
        <span class="delta-pill delta-good">Активных: ${state.sniperAlerts.length}</span>
      </div>

      ${
        state.user
          ? `<form id="sniper-alert-form" class="sniper-form-grid">
               <input type="text" class="input" name="query" placeholder="Например: Магический шар, Brabus 850, НФТ" required />
               <select class="select" name="serverId">${srvOpts}</select>
               <input type="number" class="input" name="maxPrice" placeholder="Макс. цена (0 = любая)" min="0" />
               <select class="select" name="currency">
                 <option value="SA$">SA$</option>
                 <option value="VC$">VC$</option>
               </select>
               <button type="submit" class="btn btn-primary">${icon('bell', 15)}<span>Следить</span></button>
             </form>`
          : `<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:12px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid var(--border)">
               <span style="font-size:13px;color:var(--text-secondary)">Войдите через Telegram, чтобы получать мгновенные алерты Снайпера в личку.</span>
               <button class="btn btn-primary btn-sm" data-action="open-auth-modal">${icon('telegram', 14)}<span>Войти через Telegram</span></button>
             </div>`
      }

      ${
        state.sniperAlerts.length
          ? `<div class="cards-stack" style="margin-top:14px">
               ${state.sniperAlerts
                 .map((al) => {
                   const srv = getServerById(al.server_id || 'all');
                   const cap = al.max_price > 0 ? `до ${formatExactNumber(al.max_price)} ${escapeHtml(al.currency)}` : 'Любая цена';
                   return `
                     <div class="sniper-item">
                       <div>
                         <strong>${escapeHtml(al.query)}</strong>
                         <div style="font-size:12px;color:var(--text-secondary);margin-top:2px">
                           ${escapeHtml(srv.short)} · ${cap} · <span style="color:#4ADE80">Алерт в ТГ активен</span>
                         </div>
                       </div>
                       <button class="btn btn-danger btn-sm" data-action="delete-sniper-alert" data-id="${escapeHtml(al.id)}">${icon('trash', 14)}</button>
                     </div>`;
                 })
                 .join('')}
             </div>`
          : ''
      }
    </section>

    <h2 style="font-size:16px;margin-bottom:12px">Локальные фильтры каталога</h2>
    ${
      state.savedSearches.length
        ? `<div class="cards-stack">
            ${state.savedSearches
              .map((s) => {
                const matches = getFilteredListings(s.filters).length;
                const srv = getServerById(s.filters.serverId || 'all');
                const cat = getCategoryById(s.filters.category || 'all');
                return `
                  <div class="search-card">
                    <div class="search-card-head">
                      <div>
                        <strong style="font-size:15px">${escapeHtml(s.name)}</strong>
                        <div style="font-size:12px;color:var(--text-muted);margin-top:2px">Создан: ${s.createdAt}</div>
                      </div>
                      <span class="delta-pill delta-good">Совпадений: ${matches}</span>
                    </div>
                    <div class="card-tags">
                      <span class="tag-chip">${escapeHtml(srv.short)}</span>
                      <span class="tag-chip">${escapeHtml(cat.name)}</span>
                      ${s.filters.query ? `<span class="tag-chip">Запрос: ${escapeHtml(s.filters.query)}</span>` : ''}
                      <span class="tag-chip" style="color:#38BDF8">Telegram-уведомления вкл</span>
                    </div>
                    <div style="display:flex;gap:8px;margin-top:4px">
                      <button class="btn btn-primary btn-sm" data-action="apply-saved-search" data-id="${s.id}">Показать лоты</button>
                      <button class="btn btn-danger btn-sm" data-action="delete-saved-search" data-id="${s.id}">${icon('trash', 14)}<span>Удалить</span></button>
                    </div>
                  </div>`;
              })
              .join('')}
          </div>`
        : `<div class="empty-state">
             <h3>Нет сохранённых поисков</h3>
             <p>Выберите нужный сервер и категорию в каталоге, затем нажмите «Сохранить поиск».</p>
             <button class="btn btn-primary" data-action="nav" data-view="catalog">Перейти в каталог</button>
           </div>`
    }
  `;
}

// ==================== MY LISTINGS & PERSONAL ACCOUNT VIEW ====================
export function renderMyListingsView() {
  if (!state.user) {
    return `
      <div class="empty-state">
        <h3>Личный кабинет</h3>
        <p>Войдите через Telegram-бота @arizona_market_auth_bot, чтобы публиковать лоты, покупать VIP и управлять профилем.</p>
        <button class="btn btn-primary" data-action="open-auth-modal">${icon('telegram', 16)}<span>Войти через Telegram</span></button>
      </div>
    `;
  }

  const myLots = state.listings.filter((l) => l.sellerId === state.user.id);
  const srv = getServerById(state.user.serverId);
  const tab = state.profileTab || 'listings';
  const totalViews = myLots.reduce((acc, l) => acc + (l.views || 0), 0);
  const serverOpts = SERVERS.filter((s) => s.id !== 'all' && s.id !== 'vc')
    .map((s) => `<option value="${s.id}" ${s.id === state.user.serverId ? 'selected' : ''}>${escapeHtml(s.name)}</option>`)
    .join('');

  return `
    <section class="profile-header-card">
      <div class="profile-identity">
        ${
          state.user.avatar
            ? `<img src="${escapeHtml(state.user.avatar)}" alt="" class="profile-avatar-lg" style="object-fit:cover" />`
            : `<div class="profile-avatar-lg">${escapeHtml(state.user.nick[0].toUpperCase())}</div>`
        }
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <h1 style="font-family:var(--font-display);font-size:20px">${escapeHtml(state.user.nick)}</h1>
            ${state.sellerProfile.verified ? '<span class="delta-pill delta-good">✅ Проверенный</span>' : ''}
            ${state.sellerProfile.elite ? '<span class="badge badge-vip-plus">🏆 100+ сделок</span>' : ''}
            ${state.subscription ? `<span class="badge ${state.subscription.tier === 'vip_plus' ? 'badge-vip-plus' : state.subscription.tier === 'vip_pro' ? 'badge-vip-pro' : 'badge-vip'}">${getTierBadgeLabel(state.subscription.tier)}</span>` : '<span class="tag-chip">Базовый</span>'}
          </div>
          <div style="font-size:13px;color:var(--text-secondary);margin-top:4px">
            ${escapeHtml(srv.name)} · ${escapeHtml(state.user.tg)} · ${state.user.deals > 0 ? `★ ${state.user.rating} (${state.user.deals} сделок)` : '★ 0 (0 сделок)'}
          </div>
        </div>
      </div>

      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="btn btn-primary" data-action="open-post-modal">${icon('plus', 15)}<span>Подать объявление</span></button>
        <button class="btn btn-secondary" data-action="open-my-shop" title="Публичная страница со всеми вашими лотами">🏪 Моя лавка</button>
        <button class="btn btn-secondary" data-action="install-pwa" title="Установить Arizona Market как приложение на телефон">📲 Приложение</button>
        <button class="btn btn-ghost" data-action="logout">Выйти</button>
      </div>
    </section>

    <section class="profile-stats-bar">
      <div class="mini-stat">
        <div class="mini-stat-label">AM-Баланс</div>
        <div class="mini-stat-value tabular" style="color:var(--accent-gold)">${formatExactNumber(state.walletBalance)} ₽</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Статус VIP</div>
        <div class="mini-stat-value">${state.subscription ? escapeHtml(state.subscription.name) : 'Нет'}</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Активных лотов</div>
        <div class="mini-stat-value tabular">${myLots.length}</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Просмотров</div>
        <div class="mini-stat-value tabular">${totalViews}</div>
      </div>
    </section>

    <div class="profile-tabs" role="tablist">
      <button class="profile-tab ${tab === 'listings' ? 'active' : ''}" data-action="set-profile-tab" data-tab="listings">Мои объявления (${myLots.length})</button>
      <button class="profile-tab ${tab === 'offers' ? 'active' : ''}" data-action="set-profile-tab" data-tab="offers">Торг (${state.offers.incoming.filter((o) => o.status === 'pending').length})</button>
      <button class="profile-tab ${tab === 'portfolio' ? 'active' : ''}" data-action="set-profile-tab" data-tab="portfolio">💼 Портфель</button>
      <button class="profile-tab ${tab === 'vip' ? 'active' : ''}" data-action="set-profile-tab" data-tab="vip">Баланс и VIP</button>
      <button class="profile-tab ${tab === 'growth' ? 'active' : ''}" data-action="set-profile-tab" data-tab="growth">Рефералы и ✅ Статус</button>
      <button class="profile-tab ${tab === 'settings' ? 'active' : ''}" data-action="set-profile-tab" data-tab="settings">Настройки</button>
    </div>

    ${
      tab === 'listings'
        ? myLots.length
          ? `<div class="cards-stack">
              ${myLots
                .map(
                  (lot) => `
                  <div class="search-card">
                    <div class="search-card-head">
                      <div style="display:flex;gap:12px;align-items:center;min-width:0">
                        ${lot.image ? `<img src="${escapeHtml(lot.image)}" alt="" style="width:64px;height:48px;object-fit:cover;border-radius:7px;flex-shrink:0" />` : ''}
                        <div style="min-width:0">
                          <strong style="display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(lot.title)}</strong>
                          <div style="font-size:13px;color:var(--accent-gold);font-weight:700;margin-top:2px">${formatPrice(lot.priceSA)}</div>
                        </div>
                      </div>
                      ${lot.vipTier ? `<span class="badge ${lot.vipTier === 'vip_plus' ? 'badge-vip-plus' : lot.vipTier === 'vip_pro' ? 'badge-vip-pro' : 'badge-vip'}">${getTierBadgeLabel(lot.vipTier)}</span>` : ''}
                    </div>
                    <div style="font-size:12.5px;color:var(--text-secondary);display:flex;gap:14px">
                      <span>${icon('eye', 13)} ${lot.views} просмотров</span>
                      <span>${formatTimeAgo(lot.createdAt)}</span>
                      ${lot.autoSendEnabled ? '<span style="color:var(--accent-cyan)">Автоотправка вкл</span>' : ''}
                    </div>
                    <div style="display:flex;gap:8px;margin-top:4px;flex-wrap:wrap">
                      <button class="btn btn-gold btn-sm" data-action="bump-listing" data-id="${lot.id}">${icon('rocket', 14)}<span>Поднять</span></button>
                      <button class="btn btn-secondary btn-sm" data-action="drop-lot-price" data-id="${lot.id}" data-price="${lot.priceSA}">📉 Снизить цену</button>
                      <button class="btn btn-secondary btn-sm" data-action="publish-lot-channel" data-id="${lot.id}">${icon('telegram', 14)}<span>В канал ТГ</span></button>
                      <button class="btn btn-secondary btn-sm" data-action="open-listing" data-id="${lot.id}">Открыть</button>
                      <button class="btn btn-danger btn-sm" data-action="delete-listing" data-id="${lot.id}">${icon('trash', 14)}<span>Снять</span></button>
                    </div>
                  </div>`
                )
                .join('')}
            </div>`
          : `<div class="empty-state">
               <h3>У вас нет активных объявлений</h3>
               <p>Добавьте аксессуар, авто, дом или бизнес с фотографиями.</p>
               <button class="btn btn-primary" data-action="open-post-modal">${icon('plus', 15)}<span>Подать объявление</span></button>
             </div>`
          : tab === 'offers'
            ? renderProfileOffersTab()
            : tab === 'portfolio'
              ? renderProfilePortfolioTab()
              : tab === 'growth'
              ? renderProfileGrowthTab()
              : tab === 'vip'
          ? `
            <div class="wallet-banner">
              <div>
                <div style="font-size:12px;color:var(--text-secondary)">Доступный баланс аккаунта</div>
                <div class="wallet-amount tabular">${formatExactNumber(state.walletBalance)} ₽</div>
                <div style="font-size:12.5px;color:var(--text-secondary);margin-top:2px">
                  ${state.subscription ? `Активна подписка ${escapeHtml(state.subscription.name)} до ${state.subscription.activeUntil}` : 'Подписка не активна'}
                </div>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button class="btn btn-primary btn-sm" data-action="open-payment-modal" data-purpose="topup" data-amount="500">Пополнить баланс</button>
              </div>
            </div>

            <div class="vip-plans-grid">
              ${VIP_PLANS.map((plan) => {
                const isActive = state.subscription?.tier === plan.id;
                return `
                  <article class="plan-card plan-${plan.accent}">
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
                      <span class="badge ${plan.id === 'vip_plus' ? 'badge-vip-plus' : plan.id === 'vip_pro' ? 'badge-vip-pro' : 'badge-vip'}">${plan.badge}</span>
                      ${isActive ? '<span class="delta-pill delta-good">Активен</span>' : ''}
                    </div>
                    <div>
                      <h2 style="font-family:var(--font-display);font-size:19px">${escapeHtml(plan.name)}</h2>
                      <p style="font-size:13px;color:var(--text-secondary);margin-top:4px">${escapeHtml(plan.tagline)}</p>
                    </div>
                    <div class="plan-price-row tabular">
                      <span class="plan-price">${plan.priceRub} ₽</span>
                      <span style="font-size:13px;color:var(--text-secondary)">/ ${plan.periodLabel}</span>
                    </div>
                    <ul class="plan-features">
                      ${plan.features.map((f) => `<li>${icon('check', 15)}<span>${escapeHtml(f)}</span></li>`).join('')}
                    </ul>
                    <button
                      class="btn ${plan.id === 'vip_plus' ? 'btn-primary' : plan.id === 'vip_pro' ? 'btn-gold' : 'btn-secondary'}"
                      style="width:100%"
                      data-action="buy-vip"
                      data-tier="${plan.id}"
                      ${isActive ? 'disabled' : ''}
                    >
                      ${icon('crown', 15)}
                      <span>${isActive ? 'Уже подключён' : `Купить ${plan.name} — ${plan.priceRub} ₽`}</span>
                    </button>
                  </article>`;
              }).join('')}
            </div>

            <div class="panel">
              <div class="panel-header">
                <div class="panel-title">История операций</div>
              </div>
              ${
                state.walletHistory.length
                  ? `<div class="tx-list">
                      ${state.walletHistory
                        .map(
                          (tx) => `
                          <div class="tx-row">
                            <div>
                              <strong>${escapeHtml(tx.title)}</strong>
                              <span style="font-size:12px;color:var(--text-muted);margin-left:8px">${tx.time}</span>
                            </div>
                            <strong class="tabular" style="color:${tx.tone === 'plus' ? 'var(--accent-emerald)' : 'var(--text-primary)'}">${tx.amount}</strong>
                          </div>`
                        )
                        .join('')}
                    </div>`
                  : '<div style="font-size:13px;color:var(--text-muted)">Операций пока нет.</div>'
              }
            </div>
          `
          : `
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px">
              <div class="panel">
                <div class="panel-header">
                  <div class="panel-title">Основные данные и аватар</div>
                </div>
                <form id="profile-settings-form" style="display:flex;flex-direction:column;gap:12px">
                  <div style="display:flex;align-items:center;gap:14px">
                    ${
                      state.user.avatar
                        ? `<img src="${escapeHtml(state.user.avatar)}" alt="" class="profile-avatar-lg" style="object-fit:cover" />`
                        : `<div class="profile-avatar-lg">${escapeHtml(state.user.nick[0].toUpperCase())}</div>`
                    }
                    <div style="display:flex;gap:8px;flex-wrap:wrap">
                      <input type="file" id="prof-avatar-file" accept="image/*" class="hidden" />
                      <button type="button" class="btn btn-secondary btn-sm" data-action="pick-profile-avatar">Загрузить аватар</button>
                      ${state.user.avatar ? '<button type="button" class="btn btn-ghost btn-sm" data-action="remove-profile-avatar">Удалить</button>' : ''}
                    </div>
                  </div>

                  <div class="filter-group">
                    <label class="filter-label">Игровой RP-никнейм</label>
                    <input type="text" id="prof-nick" class="field-input" value="${escapeHtml(state.user.nick)}" required />
                  </div>

                  <div class="form-grid-2">
                    <div class="filter-group">
                      <label class="filter-label">Основной сервер (01–33)</label>
                      <select id="prof-server" class="field-select">${serverOpts}</select>
                    </div>
                    <div class="filter-group">
                      <label class="filter-label">Валюта по умолчанию</label>
                      <select id="prof-currency" class="field-select">
                        <option value="SA$" ${state.currency === 'SA$' ? 'selected' : ''}>SA$ (вирты сервера)</option>
                        <option value="VC$" ${state.currency === 'VC$' ? 'selected' : ''}>VC$ (Vice City)</option>
                      </select>
                    </div>
                  </div>

                  <div class="form-grid-2">
                    <div class="filter-group">
                      <label class="filter-label">Discord (необязательно)</label>
                      <input type="text" id="prof-discord" class="field-input" placeholder="username" value="${escapeHtml(state.user.discord || '')}" />
                    </div>
                    <div class="filter-group">
                      <label class="filter-label">VK (необязательно)</label>
                      <input type="text" id="prof-vk" class="field-input" placeholder="vk.com/id..." value="${escapeHtml(state.user.vk || '')}" />
                    </div>
                  </div>

                  <div class="filter-group">
                    <label class="filter-label">О себе (видно покупателям)</label>
                    <textarea id="prof-bio" class="field-textarea" placeholder="Например: Торгую на ЦР и Vice City, отвечаю быстро.">${escapeHtml(state.user.bio || '')}</textarea>
                  </div>

                  <label class="toggle-row">
                    <span>Показывать мой Telegram (${escapeHtml(state.user.tg)}) в лотах</span>
                    <input type="checkbox" id="prof-show-tg" ${state.user.showTg !== false ? 'checked' : ''} />
                  </label>

                  <label class="toggle-row">
                    <span>По умолчанию готов к передаче на Vice City</span>
                    <input type="checkbox" id="prof-default-vc" ${state.user.defaultVc !== false ? 'checked' : ''} />
                  </label>

                  <label class="toggle-row">
                    <span>Уведомления о чатах в @arizona_market_auth_bot</span>
                    <input type="checkbox" id="prof-notify-chats" ${state.user.notifyChats !== false ? 'checked' : ''} />
                  </label>

                  <label class="toggle-row">
                    <span>Уведомления о сохранённых поисках в Telegram</span>
                    <input type="checkbox" id="prof-notify-searches" ${state.user.notifySearches !== false ? 'checked' : ''} />
                  </label>

                  <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:4px">
                    <button type="submit" class="btn btn-primary">Сохранить настройки</button>
                  </div>
                </form>
              </div>

              <div class="panel" style="align-self:start;display:flex;flex-direction:column;gap:12px">
                <div class="panel-header" style="margin-bottom:0">
                  <div class="panel-title">Безопасность и аккаунт</div>
                </div>
                <div class="spec-box">
                  <div class="spec-key">Привязанный Telegram</div>
                  <div class="spec-val">${escapeHtml(state.user.tg)} (ID: ${escapeHtml(state.user.tgId || '—')})</div>
                </div>
                <div class="spec-box">
                  <div class="spec-key">Дата регистрации</div>
                  <div class="spec-val">${escapeHtml(state.user.joined)}</div>
                </div>
                <div style="display:flex;flex-direction:column;gap:8px;margin-top:4px">
                  <button type="button" class="btn btn-primary btn-sm" data-action="sync-discord-vip">🔄 Выдать VIP-роль в Discord</button>
                  <a href="https://discord.gg/H644ffP2Dt" target="_blank" rel="noopener" class="btn btn-secondary btn-sm">💬 Discord-сервер Arizona RP Market</a>
                  <a href="https://t.me/arizona_market_auth_bot" target="_blank" rel="noopener" class="btn btn-secondary btn-sm">Открыть бота @arizona_market_auth_bot</a>
                  <button type="button" class="btn btn-danger btn-sm" data-action="logout">Выйти из аккаунта</button>
                </div>
              </div>
            </div>
          `
    }
  `;
}

// ==================== VIP & MONETIZATION VIEW ====================
export function renderVipView() {
  const currentTier = state.subscription?.tier || null;
  const targetLot =
    state.listings.find((l) => l.id === state.autoSend.listingId) || state.listings[0];
  const vrPreview = targetLot ? buildVrAdText(targetLot) : '';

  return `
    <div class="page-head">
      <div>
        <h1>Тарифы и автоотправка</h1>
      </div>
      <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
    </div>

    <section class="wallet-banner" aria-label="Кошелёк и текущий статус">
      ${
        state.user
          ? `
          <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
            <div style="width:44px;height:44px;border-radius:12px;background:var(--accent-gold-soft);color:var(--accent-gold);display:grid;place-items:center">
              ${icon('wallet', 22)}
            </div>
            <div>
              <div style="font-size:12px;color:var(--text-secondary)">AM-Баланс (${escapeHtml(state.user.nick)})</div>
              <div class="wallet-amount tabular">${formatExactNumber(state.walletBalance)} ₽</div>
            </div>
            <div style="padding-left:14px;border-left:1px solid var(--border-subtle)">
              <div style="font-size:12px;color:var(--text-secondary)">Текущая подписка</div>
              <div style="font-size:14px;font-weight:700;margin-top:2px">
                ${
                  state.subscription
                    ? `<span style="color:var(--accent-gold)">${escapeHtml(state.subscription.name)}</span> · до ${state.subscription.activeUntil}`
                    : 'Базовый аккаунт'
                }
              </div>
            </div>
          </div>

          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <button class="btn btn-primary btn-sm" data-action="open-payment-modal" data-purpose="topup" data-amount="500">Пополнить баланс</button>
          </div>
          `
          : `
          <div>
            <div style="font-size:15px;font-weight:700">Войдите в аккаунт, чтобы купить VIP</div>
            <div style="font-size:13px;color:var(--text-secondary);margin-top:2px">Подписка привязывается к вашему Telegram-аккаунту и всем вашим объявлениям.</div>
          </div>
          <button class="btn btn-primary" data-action="open-auth-modal">${icon('telegram', 15)}<span>Войти через Telegram</span></button>
          `
      }
    </section>

    <section class="vip-plans-grid" aria-label="Тарифные планы VIP">
      ${VIP_PLANS.map((plan) => {
        const isActive = currentTier === plan.id;
        return `
          <article class="plan-card plan-${plan.accent}">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
              <span class="badge ${plan.id === 'vip_plus' ? 'badge-vip-plus' : plan.id === 'vip_pro' ? 'badge-vip-pro' : 'badge-vip'}">${plan.badge}</span>
              ${plan.popular ? '<span class="delta-pill delta-good">Популярный выбор</span>' : ''}
              ${isActive ? '<span class="delta-pill delta-good">Активен</span>' : ''}
            </div>

            <div>
              <h2 style="font-family:var(--font-display);font-size:20px">${escapeHtml(plan.name)}</h2>
              <p style="font-size:13px;color:var(--text-secondary);margin-top:4px">${escapeHtml(plan.tagline)}</p>
            </div>

            <div class="plan-price-row tabular">
              <span class="plan-price">${plan.priceRub} ₽</span>
              <span style="font-size:13px;color:var(--text-secondary)">/ ${plan.periodLabel}</span>
            </div>

            <ul class="plan-features">
              ${plan.features.map((f) => `<li>${icon('check', 15)}<span>${escapeHtml(f)}</span></li>`).join('')}
            </ul>

            <button
              class="btn ${plan.id === 'vip_plus' ? 'btn-primary' : plan.id === 'vip_pro' ? 'btn-gold' : 'btn-secondary'}"
              style="width:100%"
              data-action="buy-vip"
              data-tier="${plan.id}"
              ${isActive ? 'disabled' : ''}
            >
              ${icon('crown', 15)}
              <span>${isActive ? 'Тариф уже активен' : `Подключить ${plan.name} за ${plan.priceRub} ₽`}</span>
            </button>
          </article>`;
      }).join('')}
    </section>

    <section class="autosend-grid" aria-label="Консоль автоотправки лотов">
      <div class="panel">
        <div class="panel-header">
          <div>
            <div class="panel-title">Консоль автоотправки лотов (Auto-Sender)</div>
            <div style="font-size:12.5px;color:var(--text-secondary)">Настройте автоматическую публикацию ваших лотов в TG, Discord и шаблон для /vr</div>
          </div>
          <label class="toggle-row" style="padding:6px 10px">
            <span style="font-size:12.5px;font-weight:700">${state.autoSend.enabled ? 'Включено' : 'Пауза'}</span>
            <input type="checkbox" id="autosend-enabled-toggle" ${state.autoSend.enabled ? 'checked' : ''} />
          </label>
        </div>

        <div style="display:flex;flex-direction:column;gap:14px">
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Выберите лот для автоотправки</label>
              <select id="autosend-listing-select" class="field-select">
                ${
                  state.listings.length
                    ? state.listings
                        .map(
                          (l) => `<option value="${l.id}" ${l.id === targetLot?.id ? 'selected' : ''}>${escapeHtml(l.title)}</option>`
                        )
                        .join('')
                    : '<option value="">Сначала подайте объявление</option>'
                }
              </select>
            </div>
            <div class="filter-group">
              <label class="filter-label">Интервал автоотправки</label>
              <select id="autosend-interval-select" class="field-select">
                <option value="15" ${state.autoSend.intervalMin === 15 ? 'selected' : ''}>Каждые 15 мин (VIP Plus)</option>
                <option value="60" ${state.autoSend.intervalMin === 60 ? 'selected' : ''}>Каждый 1 час (VIP Pro)</option>
                <option value="180" ${state.autoSend.intervalMin === 180 ? 'selected' : ''}>Каждые 3 часа (VIP)</option>
              </select>
            </div>
          </div>

          <div class="filter-group">
            <label class="filter-label">Куда отправлять лот</label>
            <div class="channel-list">
              ${AUTO_SEND_CHANNELS.map((ch) => {
                const checked = state.autoSend.channels.includes(ch.id);
                return `
                  <label class="channel-toggle ${checked ? 'checked' : ''}">
                    <input type="checkbox" class="autosend-channel-cb" value="${ch.id}" ${checked ? 'checked' : ''} />
                    <div>
                      <div style="font-size:13px;font-weight:700">${escapeHtml(ch.name)}</div>
                      <div style="font-size:11.5px;color:var(--text-secondary)">${escapeHtml(ch.desc)}</div>
                    </div>
                  </label>`;
              }).join('')}
            </div>
          </div>

          <div class="filter-group">
            <label class="filter-label">Предпросмотр строки для игрового /vr чата</label>
            <div class="vr-preview-box">${escapeHtml(vrPreview)}</div>
          </div>

          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button class="btn btn-primary" data-action="trigger-autosend" data-id="${targetLot?.id || ''}">
              ${icon('zap', 15)}
              <span>Отправить сейчас по каналам</span>
            </button>
            <button class="btn btn-secondary" data-action="copy-vr" data-id="${targetLot?.id || ''}">
              ${icon('copy', 15)}
              <span>Скопировать /vr строку</span>
            </button>
          </div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">Журнал автоотправок</div>
          <span class="delta-pill delta-good">Онлайн</span>
        </div>
        <div class="autosend-log-list">
          ${state.autoSend.logs
            .map(
              (log) => `
              <div class="autosend-log-row">
                <div style="display:flex;justify-content:space-between;gap:8px">
                  <strong style="color:var(--accent-cyan)">${escapeHtml(log.channel)}</strong>
                  <span style="color:var(--text-muted)">${escapeHtml(log.time)}</span>
                </div>
                <div>${escapeHtml(log.listingTitle)}</div>
                <div style="color:var(--accent-emerald);font-size:11.5px">${escapeHtml(log.status)}</div>
              </div>`
            )
            .join('')}
        </div>
      </div>
    </section>

    <section class="panel" aria-label="Разовые турбо-бусты">
      <div class="panel-header">
        <div>
          <div class="panel-title">Разовые турбо-услуги для выбранного лота</div>
          <div style="font-size:12.5px;color:var(--text-secondary)">
            Применяется к: <strong style="color:var(--text-primary)">${escapeHtml(targetLot?.title || 'Лот')}</strong>
            ${state.subscription ? ' · Действует скидка VIP -25%' : ''}
          </div>
        </div>
      </div>
      <div class="boosts-grid">
        ${ONE_TIME_BOOSTS.map((b) => {
          const finalPrice = state.subscription ? Math.round(b.priceRub * 0.75) : b.priceRub;
          return `
            <div class="spec-box" style="padding:14px;display:flex;flex-direction:column;gap:8px">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <span class="badge badge-vc">${escapeHtml(b.badge)}</span>
                <strong class="tabular" style="color:var(--accent-gold)">${finalPrice} ₽</strong>
              </div>
              <strong style="font-size:14px">${escapeHtml(b.name)}</strong>
              <p style="font-size:12.5px;color:var(--text-secondary);flex:1">${escapeHtml(b.desc)}</p>
              <button class="btn btn-secondary btn-sm" data-action="quick-boost" data-id="${targetLot?.id || ''}" data-boost="${b.id}">
                Активировать за ${finalPrice} ₽
              </button>
            </div>`;
        }).join('')}
      </div>
    </section>
  `;
}

// ==================== MODALS ====================
export function renderListingModal(listingId) {
  const item = state.listings.find((l) => l.id === listingId);
  if (!item) return '';
  const server = getServerById(item.serverId);
  const seller = getSeller(item.sellerId);
  const delta = getMarketDelta(item);
  const isFav = state.favorites.includes(item.id);
  const isOwner = state.user && state.user.id === item.sellerId;

  return `
    <div class="modal-card">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>

      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
        ${item.vip ? '<span class="badge badge-vip">VIP</span>' : ''}
        <span class="badge badge-deal-${item.dealType}">${getDealTypeLabel(item.dealType)}</span>
        <span class="badge badge-server">${escapeHtml(server.name)}</span>
        ${item.vcAvailable ? '<span class="badge badge-vc">Передача на Vice City</span>' : ''}
      </div>

      <h2 style="font-family:var(--font-display);font-size:19px;line-height:1.3;padding-right:36px">${escapeHtml(item.title)}</h2>

      <div class="detail-grid">
        <div>
          <div class="detail-art-box" style="aspect-ratio:16/9" id="detail-main-media">${renderListingMedia(item)}</div>
          ${
            (item.images || []).length > 1
              ? `<div class="detail-gallery-thumbs">
                  ${item.images
                    .map(
                      (src, idx) => `
                      <button type="button" class="detail-thumb-btn ${idx === 0 ? 'active' : ''}" data-action="select-detail-photo" data-src="${escapeHtml(src)}">
                        <img src="${escapeHtml(src)}" alt="Фото ${idx + 1}" />
                      </button>`
                    )
                    .join('')}
                </div>`
              : ''
          }

          <div class="specs-grid">
            ${Object.entries(item.specs || {})
              .map(
                ([k, v]) => `
                <div class="spec-box">
                  <div class="spec-key">${escapeHtml(k)}</div>
                  <div class="spec-val">${escapeHtml(v)}</div>
                </div>`
              )
              .join('')}
          </div>

          <div style="font-size:13.5px;color:var(--text-secondary);line-height:1.55">
            ${escapeHtml(item.description)}
          </div>
        </div>

        <div>
          <div style="background:var(--bg-input);border:1px solid var(--border-subtle);border-radius:var(--radius-md);padding:16px">
            <div style="font-size:24px;font-weight:800" class="tabular">
              ${formatPrice(item.priceSA)}${item.priceUnit ? ` <span style="font-size:14px;color:var(--text-secondary)">${escapeHtml(item.priceUnit)}</span>` : ''}
            </div>
            <div style="font-size:13px;color:var(--text-secondary);margin-top:4px" class="tabular">
              ${formatExactNumber(item.priceSA)} SA$ · ${formatExactNumber(saToVc(item.priceSA))} VC$
            </div>
            ${delta ? `<div style="margin-top:10px"><span class="delta-pill delta-${delta.tone}">${delta.label}</span></div>` : ''}

            <div style="display:flex;gap:8px;margin-top:16px;flex-wrap:wrap">
              ${
                isOwner
                  ? `<button class="btn btn-gold" style="flex:1" data-action="bump-listing" data-id="${item.id}">${icon('rocket', 15)}<span>Поднять в VIP</span></button>`
                  : `<button class="btn btn-primary" style="flex:1" data-action="start-chat" data-id="${item.id}">${icon('chat', 15)}<span>Написать</span></button>
                     <button class="btn btn-gold" style="flex:1" data-action="open-offer-modal" data-id="${item.id}">🤝 Предложить цену</button>`
              }
              <button class="btn btn-secondary" data-action="toggle-fav" data-id="${item.id}" title="В избранное">
                ${icon(isFav ? 'heartFilled' : 'heart', 16)}
              </button>
            </div>

            <div style="display:flex;gap:8px;margin-top:8px">
              <button class="btn btn-ghost btn-sm" style="flex:1" data-action="copy-vr" data-id="${item.id}">
                ${icon('copy', 14)}
                <span>Скопировать для /vr</span>
              </button>
              <button class="btn btn-gold btn-sm" data-action="quick-boost" data-id="${item.id}" data-boost="boost_autosend">
                ${icon('zap', 14)}
                <span>Автоотправка (49 ₽)</span>
              </button>
            </div>
          </div>

          <div class="seller-card-box">
            <div>
              <div style="display:flex;align-items:center;gap:6px">
                <strong>${escapeHtml(seller.nick)}</strong>
                ${seller.verified ? `<span style="color:#38BDF8;display:inline-flex">${icon('verified', 14)}</span>` : ''}
              </div>
              <div style="font-size:12px;color:var(--text-secondary);margin-top:2px">
                ★ ${seller.rating} · ${seller.deals} сделок · ${escapeHtml(seller.tg)}
              </div>
            </div>
            <button class="btn btn-ghost btn-sm" data-action="open-seller" data-id="${seller.id}">Отзывы</button>
          </div>

          <div style="font-size:12px;color:var(--text-muted);margin-top:12px;display:flex;justify-content:space-between">
            <span>Опубликовано: ${formatTimeAgo(item.createdAt)}</span>
            <span>Просмотров: ${item.views}</span>
          </div>
        </div>
      </div>
      ${renderSimilarLotsBlock(item)}
    </div>
  `;
}

export function renderSellerModal(sellerId) {
  const seller = getSeller(sellerId);
  const srv = getServerById(seller.serverId);
  const reviews = seller.reviews || [];

  return `
    <div class="modal-card modal-sm">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>

      <div style="display:flex;align-items:center;gap:12px;margin-bottom:14px">
        <div class="user-avatar" style="width:48px;height:48px;font-size:20px">${escapeHtml(seller.nick[0].toUpperCase())}</div>
        <div>
          <div style="display:flex;align-items:center;gap:6px;font-size:17px;font-weight:800">
            ${escapeHtml(seller.nick)}
            ${seller.verified ? `<span style="color:#38BDF8;display:inline-flex">${icon('verified', 16)}</span>` : ''}
          </div>
          <div style="font-size:12.5px;color:var(--text-secondary)">${escapeHtml(srv.name)} · ${escapeHtml(seller.tg)}</div>
        </div>
      </div>

      <p style="font-size:13.5px;color:var(--text-secondary);margin-bottom:14px">${escapeHtml(seller.bio || '')}</p>

      <div class="chart-stats-row" style="grid-template-columns:repeat(3,1fr)">
        <div class="mini-stat">
          <div class="mini-stat-label">Рейтинг</div>
          <div class="mini-stat-value" style="color:var(--accent-gold)">★ ${seller.deals > 0 ? seller.rating : 0}</div>
        </div>
        <div class="mini-stat">
          <div class="mini-stat-label">Выполнено сделок</div>
          <div class="mini-stat-value">${seller.deals || 0}</div>
        </div>
        <div class="mini-stat">
          <div class="mini-stat-label">На сайте с</div>
          <div class="mini-stat-value" style="font-size:12.5px">${escapeHtml(seller.joined)}</div>
        </div>
      </div>

      <h3 style="font-size:14px;margin:14px 0 8px">Отзывы по выполненным заказам (${reviews.length})</h3>
      <div style="display:flex;flex-direction:column;gap:8px;max-height:190px;overflow-y:auto;margin-bottom:14px">
        ${
          reviews.length
            ? reviews
                .map(
                  (r) => `
                  <div class="spec-box">
                    <div style="display:flex;justify-content:space-between;font-size:12px">
                      <strong>${escapeHtml(r.author)}</strong>
                      <span style="color:var(--accent-gold)">${'★'.repeat(r.rating)}</span>
                    </div>
                    <div style="font-size:12.5px;color:var(--text-secondary);margin-top:4px">${escapeHtml(r.text)}</div>
                  </div>`
                )
                .join('')
            : '<div style="font-size:13px;color:var(--text-muted)">Отзывов пока нет.</div>'
        }
      </div>

      <form id="seller-review-form" data-seller-id="${seller.id}" style="display:flex;flex-direction:column;gap:8px">
        <div style="display:flex;gap:8px">
          <select id="review-rating" class="field-select" style="width:130px">
            <option value="5">★★★★★ (5)</option>
            <option value="4">★★★★ (4)</option>
            <option value="3">★★★ (3)</option>
            <option value="2">★★ (2)</option>
            <option value="1">★ (1)</option>
          </select>
          <input type="text" id="review-text" class="field-input" placeholder="Отзыв после выполненной сделки..." required />
        </div>
        <button type="submit" class="btn btn-primary btn-sm">Подтвердить сделку и оставить отзыв</button>
      </form>
    </div>
  `;
}

export function renderCompareModal() {
  const lots = state.compareIds
    .map((id) => state.listings.find((l) => l.id === id))
    .filter(Boolean);

  return `
    <div class="modal-card">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>
      <h2 style="font-family:var(--font-display);font-size:18px;padding-right:40px">Сравнение лотов (${lots.length})</h2>

      ${
        lots.length
          ? `<div class="compare-grid">
              ${lots
                .map((lot) => {
                  const srv = getServerById(lot.serverId);
                  const payback =
                    lot.category === 'businesses' && lot.dailyIncomeSA > 0
                      ? `${Math.round(lot.priceSA / lot.dailyIncomeSA)} дн.`
                      : '—';
                  return `
                    <div class="compare-col">
                      <div style="aspect-ratio:16/9;border-radius:8px;overflow:hidden">${renderListingMedia(lot)}</div>
                      <strong style="font-size:14px">${escapeHtml(lot.title)}</strong>
                      <div class="tabular" style="font-size:16px;font-weight:800;color:var(--accent-gold)">${formatPrice(lot.priceSA)}</div>
                      <div style="font-size:12px;color:var(--text-secondary)">Сервер: ${escapeHtml(srv.name)}</div>
                      <div style="font-size:12px;color:var(--text-secondary)">Сделка: ${getDealTypeLabel(lot.dealType)}</div>
                      <div style="font-size:12px;color:var(--text-secondary)">Vice City: ${lot.vcAvailable ? 'Да' : 'Нет'}</div>
                      ${
                        lot.category === 'businesses'
                          ? `<div style="font-size:12px;color:var(--accent-emerald);font-weight:700">Окупаемость: ${payback}</div>`
                          : ''
                      }
                      ${Object.entries(lot.specs || {})
                        .map(([k, v]) => `<div style="font-size:12px;color:var(--text-secondary)">${escapeHtml(k)}: <strong style="color:var(--text-primary)">${escapeHtml(v)}</strong></div>`)
                        .join('')}
                      <button type="button" class="btn btn-secondary btn-sm" style="margin-top:auto" data-action="open-listing" data-id="${lot.id}">Открыть</button>
                    </div>`;
                })
                .join('')}
            </div>`
          : '<p style="margin-top:12px;color:var(--text-secondary)">Выберите до 3 лотов в каталоге.</p>'
      }
    </div>
  `;
}

export function renderPostModal(defaultDealType = 'sell') {
  const serverOpts = SERVERS.filter((s) => s.id !== 'all')
    .map((s) => `<option value="${s.id}" ${s.id === (state.user?.serverId || 'vc') ? 'selected' : ''}>${escapeHtml(s.name)}</option>`)
    .join('');

  const catOpts = CATEGORIES.filter((c) => c.id !== 'all')
    .map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`)
    .join('');

  const isBuy = defaultDealType === 'buy';

  return `
    <div class="modal-card">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>
      <h2 style="font-family:var(--font-display);font-size:18px;margin-bottom:16px;padding-right:40px">${isBuy ? 'Заявка на скупку (Хочу купить)' : 'Подать объявление'}</h2>

      <form id="post-listing-form" style="display:flex;flex-direction:column;gap:12px">
        <div class="filter-group">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
            <label class="filter-label">Фотографии лота (до 5 шт.)</label>
            <button type="button" class="btn btn-secondary btn-sm" data-action="pick-post-images">Загрузить фото</button>
          </div>
          <input type="file" id="post-image-file" accept="image/*" multiple class="hidden" />
          <div id="post-upload-dropzone" class="upload-dropzone">
            <div style="font-size:13px;font-weight:600">Перетащите скриншоты сюда или нажмите «Загрузить фото»</div>
            <div style="font-size:12px;color:var(--text-muted);margin-top:3px">PNG, JPG, WebP до 6 МБ</div>
          </div>
          <div id="post-thumbs-grid" class="upload-thumbs-grid hidden"></div>
        </div>

        <div class="filter-group">
          <label class="filter-label">${isBuy ? 'Что хотите купить? *' : 'Заголовок лота *'}</label>
          <input type="text" id="post-title" class="field-input" placeholder="${isBuy ? 'Куплю Маг шар #3 +16 дефф или Brabus 700 TT2' : 'Магический шар #1 (+16 Дефф) или Brabus 700 TT2'}" required />
          <div id="post-smart-hints" style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px"></div>
        </div>

        <div class="form-grid-2">
          <div class="filter-group">
            <label class="filter-label">Категория</label>
            <select id="post-category" class="field-select">${catOpts}</select>
          </div>
          <div class="filter-group">
            <label class="filter-label">Тип сделки</label>
            <select id="post-deal" class="field-select">
              <option value="sell" ${defaultDealType === 'sell' ? 'selected' : ''}>Продажа</option>
              <option value="buy" ${defaultDealType === 'buy' ? 'selected' : ''}>Скупка (Хочу купить)</option>
              <option value="rent" ${defaultDealType === 'rent' ? 'selected' : ''}>Аренда</option>
              <option value="trade" ${defaultDealType === 'trade' ? 'selected' : ''}>Обмен</option>
            </select>
          </div>
        </div>

        <div class="form-grid-2">
          <div class="filter-group">
            <label class="filter-label">Сервер</label>
            <select id="post-server" class="field-select">${serverOpts}</select>
          </div>
          <div class="filter-group">
            <label class="filter-label">${isBuy ? 'Ваш бюджет до *' : 'Цена и валюта *'}</label>
            <div style="display:flex;gap:8px">
              <input type="number" id="post-price" class="field-input tabular" placeholder="Например: 150000000" min="1" required />
              <select id="post-currency" class="field-select" style="width:92px">
                <option value="SA$">SA$</option>
                <option value="VC$">VC$</option>
              </select>
            </div>
            <div id="post-price-verdict" style="margin-top:6px;font-size:12px"></div>
          </div>
        </div>

        <div class="form-grid-2">
          <div class="filter-group">
            <label class="filter-label">Ключевая характеристика (Заточка / Тюнинг / Финка)</label>
            <input type="text" id="post-spec1" class="field-input" placeholder="Например: +16 Дефф / ФТ+ ТТ2 / 15кк в день" />
          </div>
          <div class="filter-group">
            <label class="filter-label">Финка в сутки в SA$ (для расчёта окупаемости бизнеса)</label>
            <input type="number" id="post-daily-income" class="field-input tabular" placeholder="Например: 15000000" min="0" />
          </div>
        </div>

        <div class="filter-group">
          <label class="filter-label">Теги (через запятую)</label>
          <input type="text" id="post-tags" class="field-input" placeholder="Сет -90, Торг, Срочно" />
        </div>

        <div class="filter-group">
          <label class="filter-label">Подробное описание *</label>
          <textarea id="post-desc" class="field-textarea" placeholder="Опишите комплектацию, возможность передачи через Vice City, условия торга..." required></textarea>
        </div>

        <div class="form-grid-2">
          <label class="toggle-row">
            <span>Готов передать на Vice City</span>
            <input type="checkbox" id="post-vc" ${state.user?.defaultVc !== false ? 'checked' : ''} />
          </label>
          <label class="toggle-row">
            <span>Опубликовать в канал @arizona_rp_market_news</span>
            <input type="checkbox" id="post-to-channel" checked />
          </label>
        </div>

        <label class="toggle-row">
          <span>Выделить как VIP-лот (${state.subscription ? `Бесплатно по ${getTierBadgeLabel(state.subscription.tier)}` : 'Стиль VIP'})</span>
          <input type="checkbox" id="post-vip" ${state.subscription ? 'checked' : ''} />
        </label>

        <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:6px">
          <button type="button" class="btn btn-ghost" data-action="close-modal">Отмена</button>
          <button type="submit" class="btn btn-primary">${isBuy ? 'Разместить заявку' : 'Опубликовать объявление'}</button>
        </div>
      </form>
    </div>
  `;
}

export function renderPaymentModal(payCtx) {
  const ctx = payCtx || {
    purpose: 'topup',
    amountRub: 500,
    provider: 'cryptobot',
    providers: null,
    activePayment: null,
  };
  const providers = ctx.providers || {
    stars: { id: 'stars', name: 'Telegram Stars (Звёзды)', subtitle: 'Оплата звёздами прямо в Telegram (~1.8 ₽ = 1 ⭐)', configured: true },
    cryptobot: { id: 'cryptobot', name: 'CryptoBot (USDT / TON / BTC)', subtitle: 'Криптовалюта и P2P (вывод в Беларусь и СНГ)', configured: true },
  };

  const title =
    ctx.purpose === 'topup'
      ? 'Пополнение AM-Баланса'
      : `Оплата тарифа ${getTierBadgeLabel(ctx.purpose)}`;

  // Step 2: Active Invoice View
  if (ctx.activePayment) {
    const p = ctx.activePayment;
    const isPaid = p.status === 'paid';
    return `
      <div class="modal-card modal-sm">
        <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>
        <h2 style="font-family:var(--font-display);font-size:17px;padding-right:40px">${escapeHtml(title)}</h2>

        <div class="tg-code-box" style="margin-top:14px">
          <div style="font-size:12px;color:var(--text-secondary)">Заказ ${escapeHtml(p.id)}</div>
          <div class="tg-code-val tabular" style="color:${isPaid ? '#4ADE80' : 'var(--accent-gold)'}">${formatExactNumber(p.amount_rub)} ₽</div>
          <div style="font-size:12.5px;color:${isPaid ? '#4ADE80' : 'var(--text-secondary)'};margin-top:6px">
            ${
              isPaid
                ? 'Оплата подтверждена и зачислена!'
                : p.status === 'cancelled'
                  ? 'Оплата отменена.'
                  : 'Ожидание подтверждения оплаты...'
            }
          </div>
        </div>

        ${
          !isPaid && p.pay_url
            ? `<a href="${escapeHtml(p.pay_url)}" target="_blank" rel="noopener" class="btn btn-primary" style="width:100%;margin-bottom:10px">
                 ${p.provider === 'stars' ? 'Оплатить звёздами в Telegram' : 'Оплатить через CryptoBot'}
               </a>`
            : ''
        }

        <div style="display:flex;gap:8px">
          <button type="button" class="btn btn-secondary" style="flex:1" data-action="check-payment-now" data-id="${escapeHtml(p.id)}">Проверить статус</button>
          <button type="button" class="btn btn-ghost" data-action="close-modal">Закрыть</button>
        </div>
      </div>
    `;
  }

  // Step 1: Select Amount & Gateway
  const presets = [199, 449, 899, 1500];
  return `
    <div class="modal-card modal-sm">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>
      <h2 style="font-family:var(--font-display);font-size:17px;padding-right:40px">${escapeHtml(title)}</h2>

      <form id="payment-create-form" style="display:flex;flex-direction:column;gap:14px;margin-top:14px">
        ${
          ctx.purpose === 'topup'
            ? `
            <div class="filter-group">
              <label class="filter-label">Сумма пополнения (₽)</label>
              <div class="pay-presets">
                ${presets
                  .map(
                    (v) => `<button type="button" class="pay-preset-btn tabular ${Number(ctx.amountRub) === v ? 'active' : ''}" data-action="set-pay-amount" data-amount="${v}">${v} ₽</button>`
                  )
                  .join('')}
              </div>
              <input type="number" id="pay-amount-input" class="field-input tabular" min="50" max="100000" value="${Number(ctx.amountRub)}" required />
            </div>`
            : `<div class="spec-box">
                 <div class="spec-key">К оплате</div>
                 <div class="spec-val tabular" style="font-size:18px;color:var(--accent-gold)">${formatExactNumber(ctx.amountRub)} ₽</div>
               </div>`
        }

        <div class="filter-group">
          <label class="filter-label">Способ оплаты</label>
          <div class="pay-methods-list">
            ${Object.values(providers)
              .map(
                (m) => `
                <div class="pay-method-card ${ctx.provider === m.id ? 'selected' : ''}" data-action="select-pay-provider" data-provider="${m.id}">
                  <div>
                    <div style="font-size:13.5px;font-weight:700">${escapeHtml(m.name)}</div>
                    <div style="font-size:11.5px;color:var(--text-secondary)">${escapeHtml(m.subtitle)}</div>
                  </div>
                  <span class="delta-pill ${m.configured ? 'delta-good' : 'delta-neutral'}">
                    ${m.configured ? 'Активен' : 'Нужен ключ'}
                  </span>
                </div>`
              )
              .join('')}
          </div>
        </div>

        <button type="submit" class="btn btn-primary" style="width:100%">
          Перейти к оплате — ${formatExactNumber(ctx.amountRub)} ₽
        </button>
      </form>
    </div>
  `;
}

export function renderAuthModal(authSession = null) {
  const code = authSession?.code || 'Загрузка...';
  const botUsername = authSession?.botUsername || 'arizona_market_auth_bot';
  const deepLink = authSession?.deepLink || `https://t.me/${botUsername}`;
  const statusText =
    authSession?.status === 'confirmed'
      ? 'Вход подтверждён!'
      : authSession?.status === 'cancelled'
        ? 'Запрос отменён в Telegram. Обновите код.'
        : authSession?.status === 'expired'
          ? 'Срок действия кода истёк. Нажмите «Обновить код».'
          : 'Ожидание подтверждения в Telegram...';

  return `
    <div class="modal-card modal-sm">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>
      <h2 style="font-family:var(--font-display);font-size:17px;padding-right:40px">Вход через Telegram</h2>
      <p style="font-size:13px;color:var(--text-secondary);margin-top:6px">
        Откройте бота <strong>@${escapeHtml(botUsername)}</strong> и подтвердите вход в 1 клик — сайт авторизует вас автоматически.
      </p>

      <div class="tg-code-box">
        <div style="font-size:12px;color:var(--text-secondary)">Ваш одноразовый код входа:</div>
        <div class="tg-code-val tabular" id="auth-session-code">${escapeHtml(code)}</div>
        <div style="font-size:12px;color:${authSession?.status === 'confirmed' ? '#4ADE80' : '#9AA3B5'};margin-top:6px;display:flex;align-items:center;justify-content:center;gap:6px">
          <span class="pulse-dot" style="width:6px;height:6px"></span>
          <span>${escapeHtml(statusText)}</span>
        </div>
      </div>

      <div style="display:flex;gap:8px">
        <a href="${escapeHtml(deepLink)}" target="_blank" rel="noopener" class="btn btn-primary" style="flex:1">
          ${icon('telegram', 15)}
          <span>Открыть @${escapeHtml(botUsername)}</span>
        </a>
        <button type="button" class="btn btn-secondary" data-action="copy-auth-code" data-code="${escapeHtml(code)}" title="Скопировать код">
          ${icon('copy', 15)}
        </button>
        <button type="button" class="btn btn-ghost" data-action="refresh-auth-code" title="Новый код">
          ↻
        </button>
      </div>
    </div>
  `;
}

// ==================== MINING / DEPOSIT / AZ CALCULATOR ====================
function renderEconomyCalc() {
  const e = state.economyCalc;
  // GPU hourly output by level (1..10) in BTC or ASC
  const btcPerHourByLvl = [0, 0.04, 0.07, 0.11, 0.16, 0.21, 0.27, 0.34, 0.42, 0.51, 0.62];
  const ascPerHourByLvl = [0, 0.05, 0.09, 0.14, 0.19, 0.26, 0.33, 0.41, 0.50, 0.61, 0.74];
  const lvl = Math.max(1, Math.min(10, Number(e.gpuLevel) || 7));
  const count = Math.max(1, Math.min(100, Number(e.gpuCount) || 20));
  const rate = e.gpuType === 'asc' ? (Number(e.ascRateSA) || 55000) : (Number(e.btcRateSA) || 62000);
  const coinPerHour = (e.gpuType === 'asc' ? ascPerHourByLvl[lvl] : btcPerHourByLvl[lvl]) * count;
  const hourlySA = Math.round(coinPerHour * rate);
  const dailySA = hourlySA * 24;
  const monthlySA = dailySA * 30;
  const totalInvestSA = count * (Number(e.gpuPriceSA) || 45000000);
  const paybackDays = dailySA > 0 ? Math.round(totalInvestSA / dailySA) : 0;

  // Deposit calculation (Arizona RP PayDay: 2x per hour)
  const depDivisors = { none: 1500, titan: 1150, premium: 800, add_prem: 650 };
  const depBase = Math.min(200000000, Number(e.depAmountSA) || 0);
  const div = depDivisors[e.depVip] || 800;
  const famMult = e.depFam ? 1.3 : 1.0;
  const perPayDaySA = Math.round((depBase / div) * famMult);
  const depDailySA = perPayDaySA * 48; // 48 PayDays per 24h (every 30 min)

  // AZ-Coins converter
  const az = Math.max(0, Number(e.azAmount) || 0);
  const azDirectSA = az * (Number(e.azRateSA) || 18000);
  const azResaleSA = Math.round(az * (Number(e.azRateSA) || 18000) * 1.45);

  return `
    <div class="economy-grid">
      <div class="panel">
        <div class="panel-header">
          <div>
            <div class="panel-title">⛏️ Калькулятор майнинг-фермы</div>
            <div style="font-size:12px;color:var(--text-secondary)">1 дом = до 20 видеокарт · расчёт дохода и окупаемости</div>
          </div>
          <span class="delta-pill delta-good">Окупаемость: ~${paybackDays} дн.</span>
        </div>
        <div class="calc-grid-2">
          <label class="field">
            <span>Тип фермы</span>
            <select class="select" data-eco-field="gpuType">
              <option value="btc" ${e.gpuType === 'btc' ? 'selected' : ''}>BTC (Bitcoin)</option>
              <option value="asc" ${e.gpuType === 'asc' ? 'selected' : ''}>ASC (Arizona Stable Coin)</option>
            </select>
          </label>
          <label class="field">
            <span>Уровень видеокарт (1–10 lvl)</span>
            <input type="number" class="input" min="1" max="10" value="${lvl}" data-eco-field="gpuLevel" />
          </label>
          <label class="field">
            <span>Количество видеокарт</span>
            <input type="number" class="input" min="1" max="100" value="${count}" data-eco-field="gpuCount" />
          </label>
          <label class="field">
            <span>Цена 1 видеокарты (SA$)</span>
            <input type="number" class="input" min="0" step="1000000" value="${e.gpuPriceSA}" data-eco-field="gpuPriceSA" />
          </label>
          <label class="field">
            <span>Курс ${e.gpuType.toUpperCase()} (SA$)</span>
            <input type="number" class="input" min="1000" step="1000" value="${rate}" data-eco-field="${e.gpuType === 'asc' ? 'ascRateSA' : 'btcRateSA'}" />
          </label>
        </div>
        <div class="eco-results">
          <div class="mini-stat"><div class="mini-stat-label">В час</div><div class="mini-stat-value tabular">${formatCompactPrice(hourlySA)}</div></div>
          <div class="mini-stat"><div class="mini-stat-label">В сутки</div><div class="mini-stat-value tabular" style="color:#4ADE80">${formatCompactPrice(dailySA)}</div></div>
          <div class="mini-stat"><div class="mini-stat-label">В месяц</div><div class="mini-stat-value tabular" style="color:var(--accent-gold)">${formatCompactPrice(monthlySA)}</div></div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div>
            <div class="panel-title">🏦 Калькулятор депозита и AZ-Coins</div>
            <div style="font-size:12px;color:var(--text-secondary)">PayDay каждые 30 мин (48/сутки) · сравнение обмена AZ</div>
          </div>
        </div>
        <div class="calc-grid-2">
          <label class="field">
            <span>Сумма на депозите (SA$)</span>
            <input type="number" class="input" min="0" step="10000000" value="${e.depAmountSA}" data-eco-field="depAmountSA" />
          </label>
          <label class="field">
            <span>VIP-статус</span>
            <select class="select" data-eco-field="depVip">
              <option value="none" ${e.depVip === 'none' ? 'selected' : ''}>Без VIP</option>
              <option value="titan" ${e.depVip === 'titan' ? 'selected' : ''}>Titan VIP</option>
              <option value="premium" ${e.depVip === 'premium' ? 'selected' : ''}>Premium VIP</option>
              <option value="add_prem" ${e.depVip === 'add_prem' ? 'selected' : ''}>Premium + ADD VIP</option>
            </select>
          </label>
        </div>
        <label style="display:flex;align-items:center;gap:8px;font-size:13px;margin:10px 0 14px;cursor:pointer">
          <input type="checkbox" ${e.depFam ? 'checked' : ''} data-eco-check="depFam" />
          <span>Улучшение «Депозитные условия» в семье (+30%)</span>
        </label>
        <div class="eco-results" style="margin-bottom:18px">
          <div class="mini-stat"><div class="mini-stat-label">За 1 PayDay</div><div class="mini-stat-value tabular">${formatCompactPrice(perPayDaySA)}</div></div>
          <div class="mini-stat"><div class="mini-stat-label">В сутки (24ч)</div><div class="mini-stat-value tabular" style="color:#4ADE80">${formatCompactPrice(depDailySA)}</div></div>
        </div>

        <div class="calc-grid-2">
          <label class="field">
            <span>Количество AZ-Coins</span>
            <input type="number" class="input" min="0" step="100" value="${az}" data-eco-field="azAmount" />
          </label>
          <label class="field">
            <span>Курс обмена 1 AZ (SA$)</span>
            <input type="number" class="input" min="1000" step="1000" value="${e.azRateSA}" data-eco-field="azRateSA" />
          </label>
        </div>
        <div class="eco-results" style="margin-top:12px">
          <div class="mini-stat"><div class="mini-stat-label">Прямой обмен (/donate)</div><div class="mini-stat-value tabular">${formatCompactPrice(azDirectSA)}</div></div>
          <div class="mini-stat"><div class="mini-stat-label">Через товары ЦР (+45%)</div><div class="mini-stat-value tabular" style="color:var(--accent-gold)">${formatCompactPrice(azResaleSA)}</div></div>
        </div>
      </div>
    </div>
  `;
}

// ==================== AUCTIONS SEPARATE WINDOW / VIEW ====================
function formatCountdown(endsAtSec) {
  const diff = Math.max(0, endsAtSec - Math.floor(Date.now() / 1000));
  if (diff <= 0) return 'Завершён';
  const h = Math.floor(diff / 3600);
  const m = Math.floor((diff % 3600) / 60);
  const s = diff % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export function renderAuctionsView() {
  const filtered = state.auctions.filter((a) =>
    state.auctionServerFilter === 'all' ? true : a.server_id === state.auctionServerFilter
  );
  const srvOpts = SERVERS.map(
    (s) => `<option value="${s.id}" ${s.id === state.auctionServerFilter ? 'selected' : ''}>${escapeHtml(s.name)}</option>`
  ).join('');

  return `
    <div class="page-head">
      <div>
        <h1>⚡ Аукционы Arizona RP</h1>
        <div style="font-size:13px;color:var(--text-secondary);margin-top:4px">
          Торги на редкие аксессуары, сеты -90, топ-бизнесы и эксклюзивные авто. Уведомление в Telegram, если вашу ставку перебили.
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <select class="select" style="width:auto;min-width:190px" data-action="auction-server-filter">${srvOpts}</select>
        <button class="btn btn-primary" data-action="open-create-auction">${icon('plus', 15)}<span>Создать аукцион</span></button>
        <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
      </div>
    </div>

    ${
      filtered.length
        ? `<div class="auction-grid">
            ${filtered
              .map((a) => {
                const srv = getServerById(a.server_id);
                const isActive = a.status === 'active' && a.ends_at > Math.floor(Date.now() / 1000);
                const currVal = a.bids_count > 0 ? a.current_bid : a.start_price;
                const nextMin = a.bids_count > 0 ? a.current_bid + a.step_price : a.start_price;
                return `
                  <article class="auction-card ${isActive ? '' : 'ended'}">
                    <div class="auction-media">
                      ${
                        a.image
                          ? `<img src="${escapeHtml(a.image)}" alt="${escapeHtml(a.title)}" />`
                          : `<div class="auction-media-stub">${escapeHtml(getCategoryById(a.category).name)}</div>`
                      }
                      <span class="auction-timer-pill ${isActive ? 'live' : ''}" data-auction-timer="${a.ends_at}">
                        ${isActive ? `⏱ ${formatCountdown(a.ends_at)}` : a.status === 'sold' ? '🏆 Выкуплен' : 'Завершён'}
                      </span>
                      <span class="auction-srv-pill">${escapeHtml(srv.short)}</span>
                    </div>
                    <div class="auction-body">
                      <h3 class="auction-title">${escapeHtml(a.title)}</h3>
                      ${a.description ? `<p class="auction-desc">${escapeHtml(a.description)}</p>` : ''}
                      <div class="auction-prices">
                        <div>
                          <div class="auction-price-lbl">${a.bids_count > 0 ? 'Текущая ставка' : 'Стартовая цена'}</div>
                          <div class="auction-price-val tabular">${formatCompactPrice(currVal)}</div>
                        </div>
                        <div style="text-align:right">
                          <div class="auction-price-lbl">Шаг / Ставок</div>
                          <div style="font-size:13px;font-weight:600" class="tabular">+${formatCompactPrice(a.step_price)} · ${a.bids_count}</div>
                        </div>
                      </div>
                      ${
                        a.buyout_price > 0
                          ? `<div class="auction-buyout-row">Блиц-выкуп: <strong class="tabular" style="color:var(--accent-gold)">${formatCompactPrice(a.buyout_price)}</strong></div>`
                          : ''
                      }
                      <div class="auction-meta-row">
                        <span>Продавец: <button class="link-btn" data-action="open-shop-nick" data-nick="${escapeHtml(a.seller_nick)}">${escapeHtml(a.seller_nick)}</button></span>
                        ${a.leader_nick ? `<span>Лидер: <strong style="color:#4ADE80">${escapeHtml(a.leader_nick)}</strong></span>` : '<span style="color:var(--text-muted)">Ставок пока нет</span>'}
                      </div>
                      <div style="display:flex;gap:8px;margin-top:auto;padding-top:10px">
                        ${
                          isActive
                            ? `<button class="btn btn-primary btn-sm" style="flex:1" data-action="open-bid-modal" data-id="${escapeHtml(a.id)}">Ставка от ${formatCompactPrice(nextMin)}</button>`
                            : `<button class="btn btn-secondary btn-sm" style="flex:1" data-action="open-bid-modal" data-id="${escapeHtml(a.id)}">История ставок</button>`
                        }
                      </div>
                    </div>
                  </article>`;
              })
              .join('')}
          </div>`
        : `<div class="empty-state">
             <h3>Активных аукционов пока нет</h3>
             <p>Выставьте редкий аксессуар, сет -90 или бизнес на торги — игроки смогут перебивать ставки с уведомлениями в Telegram.</p>
             <button class="btn btn-primary" data-action="open-create-auction">${icon('plus', 15)}<span>Создать первый аукцион</span></button>
           </div>`
    }
  `;
}

export function renderCreateAuctionModal() {
  const srvOpts = SERVERS.filter((s) => s.id !== 'all')
    .map((s) => `<option value="${s.id}" ${state.user?.serverId === s.id ? 'selected' : ''}>${escapeHtml(s.name)}</option>`)
    .join('');
  const catOpts = CATEGORIES.filter((c) => c.id !== 'all')
    .map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`)
    .join('');

  return `
    <div class="modal" style="max-width:560px">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>
      <div class="modal-body" style="padding:24px">
        <h2 style="font-family:var(--font-display);font-size:18px;margin-bottom:4px">⚡ Создать аукцион</h2>
        <p style="font-size:12.5px;color:var(--text-secondary);margin-bottom:16px">При перебитии ставки в последние 3 минуты таймер автоматически продлевается на 5 минут (анти-снайпер).</p>
        <form id="create-auction-form" class="form-stack">
          <label class="field">
            <span>Название лота *</span>
            <input type="text" class="input" name="title" placeholder="Например: Магический шар +16 с нашивкой Защита" required />
          </label>
          <div class="calc-grid-2">
            <label class="field"><span>Сервер</span><select class="select" name="serverId">${srvOpts}</select></label>
            <label class="field"><span>Категория</span><select class="select" name="category">${catOpts}</select></label>
          </div>
          <div class="calc-grid-2">
            <label class="field"><span>Стартовая цена (SA$) *</span><input type="number" class="input" name="startPrice" placeholder="500000000" min="1" required /></label>
            <label class="field"><span>Шаг ставки (SA$) *</span><input type="number" class="input" name="stepPrice" value="25000000" min="1" required /></label>
          </div>
          <div class="calc-grid-2">
            <label class="field"><span>Блиц-выкуп (SA$, 0 = без блица)</span><input type="number" class="input" name="buyoutPrice" placeholder="1500000000" min="0" /></label>
            <label class="field">
              <span>Длительность торгов</span>
              <select class="select" name="durationHours">
                <option value="6">6 часов</option>
                <option value="12">12 часов</option>
                <option value="24" selected>24 часа</option>
                <option value="48">48 часов</option>
                <option value="72">72 часа</option>
              </select>
            </label>
          </div>
          <label class="field">
            <span>Фотография лота (необязательно)</span>
            <input type="file" class="input" id="auction-image-input" accept="image/*" />
            <input type="hidden" name="image" id="auction-image-url" value="" />
          </label>
          <label class="field">
            <span>Описание (заточка, нашивки, условия передачи)</span>
            <textarea class="textarea" name="description" rows="3" placeholder="Передача через Vice City или на сервере..."></textarea>
          </label>
          <button type="submit" class="btn btn-primary" style="width:100%">Запустить аукцион</button>
        </form>
      </div>
    </div>
  `;
}

export function renderAuctionBidModal(auctionId) {
  const a = state.auctions.find((x) => x.id === auctionId);
  if (!a) return '';
  const isActive = a.status === 'active' && a.ends_at > Math.floor(Date.now() / 1000);
  const nextMin = a.bids_count > 0 ? a.current_bid + a.step_price : a.start_price;
  const bids = a.bids || [];

  return `
    <div class="modal" style="max-width:480px">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>
      <div class="modal-body" style="padding:24px">
        <div style="font-size:12px;color:var(--text-secondary)">${escapeHtml(getServerById(a.server_id).name)} · Продавец: ${escapeHtml(a.seller_nick)}</div>
        <h2 style="font-family:var(--font-display);font-size:17px;margin:4px 0 12px">${escapeHtml(a.title)}</h2>

        <div class="eco-results" style="margin-bottom:14px">
          <div class="mini-stat"><div class="mini-stat-label">Текущая цена</div><div class="mini-stat-value tabular">${formatCompactPrice(a.bids_count > 0 ? a.current_bid : a.start_price)}</div></div>
          <div class="mini-stat"><div class="mini-stat-label">Осталось</div><div class="mini-stat-value tabular">${isActive ? formatCountdown(a.ends_at) : 'Завершён'}</div></div>
        </div>

        ${
          isActive
            ? `<form id="auction-bid-form" data-auction-id="${escapeHtml(a.id)}" class="form-stack" style="margin-bottom:16px">
                 <label class="field">
                   <span>Ваша ставка (SA$, минимум ${formatExactNumber(nextMin)})</span>
                   <input type="number" class="input" name="amount" value="${nextMin}" min="${nextMin}" step="${a.step_price}" required />
                 </label>
                 <div style="display:flex;gap:8px">
                   <button type="submit" class="btn btn-primary" style="flex:1">Сделать ставку</button>
                   ${
                     a.buyout_price > 0
                       ? `<button type="button" class="btn btn-secondary" data-action="auction-buyout" data-id="${escapeHtml(a.id)}" style="border-color:var(--accent-gold);color:var(--accent-gold)">Блиц ${formatCompactPrice(a.buyout_price)}</button>`
                       : ''
                   }
                 </div>
               </form>`
            : `<div style="padding:10px 12px;border-radius:10px;background:rgba(255,255,255,0.04);font-size:13px;margin-bottom:14px">
                 Торги завершены. ${a.leader_nick ? `Победитель: <strong>${escapeHtml(a.leader_nick)}</strong>` : 'Ставок не было.'}
               </div>`
        }

        <div style="font-size:12.5px;font-weight:700;margin-bottom:8px;color:var(--text-secondary)">История ставок (${a.bids_count})</div>
        ${
          bids.length
            ? `<div class="cards-stack">
                 ${bids
                   .map(
                     (b) => `
                   <div class="sniper-item">
                     <strong>${escapeHtml(b.bidder_nick)}</strong>
                     <span class="tabular" style="color:#4ADE80;font-weight:700">${formatCompactPrice(b.amount)}</span>
                   </div>`
                   )
                   .join('')}
               </div>`
            : '<div style="font-size:12.5px;color:var(--text-muted)">Пока нет ставок — станьте первым!</div>'
        }
      </div>
    </div>
  `;
}

// ==================== ANTI-SCAM VIEW & MODAL ====================
export function renderAntiscamView() {
  const res = state.antiscamResult;
  return `
    <div class="page-head">
      <div>
        <h1>🛡️ Анти-Скам база Arizona RP</h1>
        <div style="font-size:13px;color:var(--text-secondary);margin-top:4px">
          Проверьте игровой ник или Telegram продавца перед сделкой на ЦР, АБ или Vice City.
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="btn btn-danger" data-action="open-scam-report-modal">Пожаловаться на развод</button>
        <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
      </div>
    </div>

    <section class="panel" style="margin-bottom:20px">
      <form id="antiscam-search-form" style="display:flex;gap:10px;flex-wrap:wrap">
        <input type="text" class="input" name="q" value="${escapeHtml(state.antiscamQuery)}" placeholder="Введите Nick_Name или @telegram продавца..." style="flex:1;min-width:240px" required />
        <button type="submit" class="btn btn-primary">${icon('shield', 15)}<span>Проверить</span></button>
      </form>

      ${
        res && res.query
          ? `<div class="antiscam-result ${res.risk}">
               <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
                 <div>
                   <div style="font-size:16px;font-weight:700">${escapeHtml(res.query)}</div>
                   <div style="font-size:12.5px;color:var(--text-secondary);margin-top:2px">
                     ${
                       res.found_user
                         ? `Зарегистрирован на площадке · ${escapeHtml(getServerById(res.found_user.server_id).short)} · Лотов: ${res.listings_count}`
                         : `Не найден среди зарегистрированных пользователей · Лотов: ${res.listings_count}`
                     }
                   </div>
                 </div>
                 <span class="delta-pill ${res.risk === 'clean' ? 'delta-good' : 'delta-high'}">
                   ${res.risk === 'clean' ? '✓ Жалоб не найдено' : res.risk === 'warning' ? `⚠ 1 жалоба` : `⛔ Опасно (${res.reports.length} жалоб)`}
                 </span>
               </div>
               ${
                 res.reports.length
                   ? `<div class="cards-stack" style="margin-top:12px">
                        ${res.reports
                          .map(
                            (r) => `
                          <div class="sniper-item" style="align-items:flex-start">
                            <div>
                              <strong>${escapeHtml(r.target_nick)}</strong> ${r.target_tg ? `<span style="color:var(--text-muted)">@${escapeHtml(r.target_tg)}</span>` : ''} · <span class="tag-chip">${escapeHtml(getServerById(r.server_id).short)}</span>
                              <div style="font-size:13px;color:var(--text-secondary);margin-top:4px">${escapeHtml(r.reason)}</div>
                              ${r.proof_url ? `<a href="${escapeHtml(r.proof_url)}" target="_blank" rel="noopener" style="font-size:12px;color:#38BDF8;display:inline-block;margin-top:4px">Открыть доказательство →</a>` : ''}
                            </div>
                          </div>`
                          )
                          .join('')}
                      </div>`
                   : ''
               }
             </div>`
          : ''
      }
    </section>

    <h2 style="font-size:16px;margin-bottom:12px">Последние жалобы игроков (${state.antiscamRecent.length})</h2>
    ${
      state.antiscamRecent.length
        ? `<div class="cards-stack">
            ${state.antiscamRecent
              .map(
                (r) => `
              <div class="search-card">
                <div class="search-card-head">
                  <div>
                    <strong style="font-size:15px">${escapeHtml(r.target_nick)}</strong>
                    ${r.target_tg ? `<span style="font-size:12.5px;color:var(--text-muted);margin-left:6px">@${escapeHtml(r.target_tg)}</span>` : ''}
                  </div>
                  <span class="tag-chip">${escapeHtml(getServerById(r.server_id).short)}</span>
                </div>
                <p style="font-size:13px;color:var(--text-secondary);margin:4px 0">${escapeHtml(r.reason)}</p>
                <div style="display:flex;justify-content:space-between;align-items:center;font-size:11.5px;color:var(--text-muted)">
                  <span>Отправил: ${escapeHtml(r.reporter_nick)}</span>
                  ${r.proof_url ? `<a href="${escapeHtml(r.proof_url)}" target="_blank" rel="noopener" style="color:#38BDF8">Скриншот / фрапс →</a>` : ''}
                </div>
              </div>`
              )
              .join('')}
          </div>`
        : `<div class="empty-state">
             <h3>База жалоб пока чиста</h3>
             <p>Если вы столкнулись с разводом на ЦР, АБ или при переносе через VC — добавьте запись, чтобы предупредить других игроков.</p>
           </div>`
    }
  `;
}

export function renderScamReportModal() {
  const srvOpts = SERVERS.map((s) => `<option value="${s.id}">${escapeHtml(s.name)}</option>`).join('');
  return `
    <div class="modal" style="max-width:500px">
      <button class="modal-close" data-action="close-modal" aria-label="Закрыть">${icon('close', 18)}</button>
      <div class="modal-body" style="padding:24px">
        <h2 style="font-family:var(--font-display);font-size:18px;margin-bottom:14px">🛡️ Пожаловаться на развод</h2>
        <form id="scam-report-form" class="form-stack">
          <label class="field">
            <span>Игровой ник нарушителя (Nick_Name) *</span>
            <input type="text" class="input" name="targetNick" placeholder="Scammer_Nick" required />
          </label>
          <div class="calc-grid-2">
            <label class="field"><span>Telegram (@username)</span><input type="text" class="input" name="targetTg" placeholder="@username" /></label>
            <label class="field"><span>Сервер</span><select class="select" name="serverId">${srvOpts}</select></label>
          </div>
          <label class="field">
            <span>Подробности ситуации *</span>
            <textarea class="textarea" name="reason" rows="3" placeholder="Опишите, на что и как обманул игрок..." required></textarea>
          </label>
          <label class="field">
            <span>Ссылка на фрапс / скрин (или загрузите ниже)</span>
            <input type="text" class="input" name="proofUrl" id="scam-proof-url" placeholder="https://imgur.com/... или загрузите файл" />
            <input type="file" class="input" id="scam-proof-file" accept="image/*" style="margin-top:6px" />
          </label>
          <button type="submit" class="btn btn-danger" style="width:100%">Добавить в Анти-Скам базу</button>
        </form>
      </div>
    </div>
  `;
}

// ==================== PUBLIC SHOP / VITRINA VIEW (?shop=Nick) ====================
export function renderShopView() {
  const nick = state.shopNick || state.user?.nick || '';
  const data = state.shopData;
  const seller = data?.seller;
  const isOwn = state.user && nick.toLowerCase() === state.user.nick.toLowerCase();
  const displayNick = seller?.nick || nick || 'Продавец';
  const srv = getServerById(seller?.server_id || state.user?.serverId || 'vc');
  const shopUrl = `${window.location.origin}/?shop=${encodeURIComponent(displayNick)}`;

  const localLots = state.listings.filter(
    (l) => (l.sellerNick || '').toLowerCase() === displayNick.toLowerCase() || (isOwn && l.sellerId === state.user.id)
  );

  return `
    <div class="page-head">
      <div>
        <h1>🏪 Лавка игрока ${escapeHtml(displayNick)}</h1>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="btn btn-primary" data-action="copy-shop-link" data-url="${escapeHtml(shopUrl)}" data-nick="${escapeHtml(displayNick)}">${icon('copy', 15)}<span>Скопировать ссылку на лавку</span></button>
        <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
      </div>
    </div>

    <section class="profile-header-card" style="margin-bottom:20px">
      <div class="profile-identity">
        <div class="profile-avatar-lg">${escapeHtml((displayNick[0] || 'A').toUpperCase())}</div>
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <h2 style="font-family:var(--font-display);font-size:19px">${escapeHtml(displayNick)}</h2>
            ${seller?.vip_tier ? `<span class="badge badge-vip">${getTierBadgeLabel(seller.vip_tier)}</span>` : ''}
            ${seller?.verified ? '<span class="delta-pill delta-good">✅ Проверенный</span>' : ''}
            ${seller?.elite ? '<span class="badge badge-vip-plus">🏆 100+ сделок</span>' : ''}
            <span class="delta-pill ${(data?.reports_count || 0) === 0 ? 'delta-good' : 'delta-high'}">
              ${(data?.reports_count || 0) === 0 ? '✓ Чист по Анти-Скаму' : `⚠ Жалоб: ${data.reports_count}`}
            </span>
          </div>
          <div style="font-size:13px;color:var(--text-secondary);margin-top:4px">
            ${escapeHtml(srv.name)} ${seller?.tg_username ? `· @${escapeHtml(seller.tg_username)}` : ''} · Лотов: ${localLots.length}
          </div>
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        ${seller?.tg_username ? `<a href="https://t.me/${escapeHtml(seller.tg_username)}" target="_blank" rel="noopener" class="btn btn-secondary btn-sm">${icon('telegram', 14)}<span>Написать в ТГ</span></a>` : ''}
        <button class="btn btn-ghost btn-sm" data-action="copy-vr-shop" data-url="${escapeHtml(shopUrl)}" data-nick="${escapeHtml(displayNick)}">Текст для /vr</button>
      </div>
    </section>

    ${
      localLots.length
        ? `<div class="listings-grid">${localLots.map(renderListingCard).join('')}</div>`
        : `<div class="empty-state">
             <h3>В этой лавке пока нет активных объявлений</h3>
             <p>Вы можете поделиться ссылкой <code>${escapeHtml(shopUrl)}</code> — все ваши новые лоты появятся здесь автоматически.</p>
             ${isOwn ? `<button class="btn btn-primary" data-action="open-post-modal">${icon('plus', 15)}<span>Добавить первый лот</span></button>` : ''}
           </div>`
    }
  `;
}


// ==================== PROFILE OFFERS TAB (1-CLICK BARGAIN) ====================
function renderProfileOffersTab() {
  const inc = state.offers.incoming || [];
  const out = state.offers.outgoing || [];
  const statusPill = (st) =>
    st === 'accepted'
      ? '<span class="delta-pill delta-good">✅ Принято</span>'
      : st === 'declined'
        ? '<span class="delta-pill delta-high">❌ Отклонено</span>'
        : '<span class="tag-chip">⏳ Ожидает</span>';

  return `
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">Входящие предложения цены (${inc.length})</div>
        </div>
        ${
          inc.length
            ? `<div class="cards-stack">
                ${inc
                  .map(
                    (o) => `
                  <div class="search-card">
                    <div class="search-card-head">
                      <strong>${escapeHtml(o.listing_title)}</strong>
                      ${statusPill(o.status)}
                    </div>
                    <div style="font-size:13px;color:var(--text-secondary)">
                      От <strong>${escapeHtml(o.buyer_nick)}</strong> ${o.buyer_tg ? `(${escapeHtml(o.buyer_tg)})` : ''} ·
                      <strong style="color:var(--accent-gold)">${formatExactNumber(o.offered_price)} ${escapeHtml(o.currency)}</strong>
                    </div>
                    ${o.comment ? `<div style="font-size:12.5px;color:var(--text-muted);margin-top:4px">«${escapeHtml(o.comment)}»</div>` : ''}
                    ${
                      o.status === 'pending'
                        ? `<div style="display:flex;gap:8px;margin-top:8px">
                             <button class="btn btn-primary btn-sm" data-action="respond-offer" data-id="${o.id}" data-decision="accepted">✅ Принять</button>
                             <button class="btn btn-danger btn-sm" data-action="respond-offer" data-id="${o.id}" data-decision="declined">❌ Отклонить</button>
                           </div>`
                        : ''
                    }
                  </div>`
                  )
                  .join('')}
              </div>`
            : '<div style="font-size:13px;color:var(--text-muted)">Входящих предложений пока нет. Когда покупатель нажмёт «Предложить цену», уведомление придёт сюда и в Telegram.</div>'
        }
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">Мои отправленные предложения (${out.length})</div>
        </div>
        ${
          out.length
            ? `<div class="cards-stack">
                ${out
                  .map(
                    (o) => `
                  <div class="search-card">
                    <div class="search-card-head">
                      <strong>${escapeHtml(o.listing_title)}</strong>
                      ${statusPill(o.status)}
                    </div>
                    <div style="font-size:13px;color:var(--text-secondary)">
                      Продавцу <strong>${escapeHtml(o.seller_nick)}</strong> ·
                      <strong style="color:var(--accent-gold)">${formatExactNumber(o.offered_price)} ${escapeHtml(o.currency)}</strong>
                    </div>
                  </div>`
                  )
                  .join('')}
              </div>`
            : '<div style="font-size:13px;color:var(--text-muted)">Вы ещё не отправляли предложений торга.</div>'
        }
      </div>
    </div>
  `;
}

// ==================== PROFILE GROWTH TAB (REFERRALS + VERIFICATION + 100 DEALS ELITE) ====================
function renderProfileGrowthTab() {
  const sp = state.sellerProfile;
  const ref = state.referralStats;
  const deals = Number(sp.deals_count || 0);
  const pct = Math.min(100, Math.round((deals / 100) * 100));

  return `
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">🛡️ Верификация и 🏆 Клуб 100+ сделок</div>
          ${sp.verified ? '<span class="delta-pill delta-good">✅ Проверенный</span>' : sp.verify_status === 'pending' ? '<span class="tag-chip">⏳ На проверке</span>' : '<span class="tag-chip">Обычный продавец</span>'}
        </div>

        <div style="margin-bottom:14px">
          <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:6px">
            <span>Прогресс до роли <strong>🏆 Элитный продавец (100+)</strong></span>
            <strong class="tabular" style="color:var(--accent-gold)">${deals} / 100 сделок</strong>
          </div>
          <div style="height:10px;background:var(--bg-input);border-radius:99px;overflow:hidden;border:1px solid var(--border-subtle)">
            <div style="width:${pct}%;height:100%;background:linear-gradient(90deg,var(--accent-crimson),var(--accent-gold));transition:width 0.3s"></div>
          </div>
          <div style="font-size:12px;color:var(--text-secondary);margin-top:6px">
            ${
              deals >= 100
                ? '🏆 Достигнуто! Вам выдана роль <strong>🏆 Элитный продавец (100+)</strong> и открыт <strong>секретный канал</strong> в Discord.'
                : `При достижении 100 выполненных сделок бот автоматически выдаст вам новую роль в Discord и откроет <strong>секретный закрытый канал топов</strong>.`
            }
          </div>
        </div>

        ${
          !sp.verified && sp.verify_status !== 'pending'
            ? `
          <form id="verify-seller-form" class="calc-form" style="border-top:1px solid var(--border-subtle);padding-top:14px">
            <div style="font-size:13px;color:var(--text-secondary);margin-bottom:6px">
              Загрузите скриншот из игры с командой <code>/stats + /time</code> (или отправьте фото через команду <code>/verify</code> в Telegram-боте):
            </div>
            <div class="filter-group">
              <input type="file" id="verify-proof-file" accept="image/*" class="field-input" />
            </div>
            <button type="submit" class="btn btn-primary btn-sm">🛡️ Отправить на верификацию ✅</button>
          </form>`
            : ''
        }

        <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap">
          <button class="btn btn-secondary btn-sm" data-action="mark-deal-complete">✅ Засчитать выполненную сделку (+1)</button>
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">🎁 Реферальная программа</div>
          <span class="delta-pill delta-good">+50 ₽ за друга</span>
        </div>
        <p style="font-size:13px;color:var(--text-secondary);margin-bottom:14px">
          Делитесь ссылкой с игроками Arizona RP. Как только друг разместит первый лот или пополнит баланс — вы получите <strong>+50 АМ-₽</strong>, а друг <strong>+25 АМ-₽</strong>!
        </p>

        <div class="profile-stats-bar" style="margin-bottom:14px">
          <div class="mini-stat">
            <div class="mini-stat-label">Приглашено</div>
            <div class="mini-stat-value tabular">${ref.invited || 0}</div>
          </div>
          <div class="mini-stat">
            <div class="mini-stat-label">Активных</div>
            <div class="mini-stat-value tabular">${ref.rewarded || 0}</div>
          </div>
          <div class="mini-stat">
            <div class="mini-stat-label">Заработано</div>
            <div class="mini-stat-value tabular" style="color:var(--accent-gold)">${ref.earned_rub || 0} ₽</div>
          </div>
        </div>

        <div class="calc-form">
          <div class="filter-group">
            <label class="filter-label">Реферальная ссылка на сайт</label>
            <div style="display:flex;gap:8px">
              <input type="text" readonly class="field-input" value="${escapeHtml(ref.siteLink || `${window.location.origin}/?ref=${state.user?.tgId || ''}`)}" />
              <button class="btn btn-secondary btn-sm" data-action="copy-text" data-text="${escapeHtml(ref.siteLink || `${window.location.origin}/?ref=${state.user?.tgId || ''}`)}">Копировать</button>
            </div>
          </div>
          <div class="filter-group">
            <label class="filter-label">Реферальная ссылка на Telegram-бота</label>
            <div style="display:flex;gap:8px">
              <input type="text" readonly class="field-input" value="${escapeHtml(ref.botLink || `https://t.me/arizona_market_auth_bot?start=ref_${state.user?.tgId || ''}`)}" />
              <button class="btn btn-secondary btn-sm" data-action="copy-text" data-text="${escapeHtml(ref.botLink || `https://t.me/arizona_market_auth_bot?start=ref_${state.user?.tgId || ''}`)}">Копировать</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
}

// ==================== OFFER PRICE MODAL (1-CLICK BARGAIN) ====================
export function renderOfferModal(listingId) {
  const item = state.listings.find((l) => l.id === listingId);
  if (!item) return '';
  const p5 = Math.round(item.priceSA * 0.95);
  const p10 = Math.round(item.priceSA * 0.90);
  const p15 = Math.round(item.priceSA * 0.85);

  return `
    <div class="modal" style="max-width:480px">
      <div class="modal-head">
        <div>
          <h2 style="font-family:var(--font-display);font-size:18px">🤝 Предложить свою цену</h2>
          <div style="font-size:12.5px;color:var(--text-secondary);margin-top:2px">${escapeHtml(item.title)}</div>
        </div>
        <button class="modal-close" data-action="close-modal">${icon('close', 18)}</button>
      </div>
      <form id="offer-price-form" class="modal-body" data-listing-id="${item.id}">
        <div style="font-size:13px;color:var(--text-secondary);margin-bottom:10px">
          Текущая цена продавца: <strong style="color:var(--text-primary)">${formatExactNumber(item.priceSA)} SA$</strong>
        </div>

        <div style="display:flex;gap:6px;margin-bottom:12px;flex-wrap:wrap">
          <button type="button" class="btn btn-secondary btn-sm" data-action="set-offer-preset" data-val="${p5}">-5% (${formatCompactNumber(p5)})</button>
          <button type="button" class="btn btn-secondary btn-sm" data-action="set-offer-preset" data-val="${p10}">-10% (${formatCompactNumber(p10)})</button>
          <button type="button" class="btn btn-secondary btn-sm" data-action="set-offer-preset" data-val="${p15}">-15% (${formatCompactNumber(p15)})</button>
        </div>

        <div class="filter-group">
          <label class="filter-label">Ваша цена (SA$)</label>
          <input type="number" id="offer-price-input" class="field-input tabular" value="${p10}" min="1000" required />
        </div>

        <div class="filter-group" style="margin-top:10px">
          <label class="filter-label">Комментарий продавцу (необязательно)</label>
          <input type="text" id="offer-comment-input" class="field-input" placeholder="Например: заберу прямо сейчас на ЦР / VC" maxlength="180" />
        </div>

        <div style="font-size:12px;color:var(--text-muted);margin-top:10px">
          Продавцу мгновенно придёт уведомление в Telegram с кнопками «✅ Принять» / «❌ Отклонить».
        </div>

        <div style="display:flex;gap:8px;margin-top:16px">
          <button type="submit" class="btn btn-primary" style="flex:1">Отправить предложение</button>
          <button type="button" class="btn btn-ghost" data-action="close-modal">Отмена</button>
        </div>
      </form>
    </div>
  `;
}

// ==================== SERVERS MONITORING VIEW (33 SERVERS + VICE CITY) ====================
export function renderMonitoringView() {
  const m = state.serversMonitor || { servers: [], totalOnline: 0, serversOnline: 34, x4Payday: false, x4Donate: false };
  const list = m.servers || [];

  return `
    <section class="page-head">
      <div>
        <h1 class="page-title">📡 Мониторинг серверов Arizona RP</h1>
        <p class="page-sub">Онлайн всех 33 серверов + Vice City и статус акций X4. Нажмите на любой сервер, чтобы открыть его рынок.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="btn btn-secondary" data-action="refresh-monitoring">🔄 Обновить</button>
        <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
      </div>
    </section>

    <section class="profile-stats-bar" style="margin-bottom:18px">
      <div class="mini-stat">
        <div class="mini-stat-label">Общий онлайн</div>
        <div class="mini-stat-value tabular" style="color:var(--accent-emerald)">${formatExactNumber(m.totalOnline || 0)}</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Активных серверов</div>
        <div class="mini-stat-value tabular">${m.serversOnline || list.length} / 34</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Акция X4 PayDay</div>
        <div class="mini-stat-value" style="color:${m.x4Payday ? 'var(--accent-gold)' : 'var(--text-secondary)'}">${m.x4Payday ? '🔥 Активна (выходные)' : 'Обычный режим'}</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Остров Vice City</div>
        <div class="mini-stat-value" style="color:var(--accent-emerald)">● Открыт</div>
      </div>
    </section>

    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px">
      ${list
        .map((s) => {
          const pct = Math.min(100, Math.round((s.online / Math.max(1, s.max)) * 100));
          const barColor = pct >= 90 ? 'var(--accent-crimson)' : pct >= 65 ? 'var(--accent-gold)' : 'var(--accent-emerald)';
          return `
            <div class="panel" style="padding:12px 14px;cursor:pointer" data-action="jump-server-catalog" data-server="${escapeHtml(s.id)}">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                <strong style="font-size:13.5px">${escapeHtml(s.name)}</strong>
                ${s.x4 ? '<span class="badge badge-vip" style="font-size:10px;padding:2px 6px">X4</span>' : '<span style="width:8px;height:8px;border-radius:50%;background:var(--accent-emerald);display:inline-block"></span>'}
              </div>
              <div style="display:flex;justify-content:space-between;font-size:12.5px;color:var(--text-secondary);margin-top:8px" class="tabular">
                <span>Игроков онлайн</span>
                <strong style="color:var(--text-primary)">${s.online} / ${s.max}</strong>
              </div>
              <div style="height:6px;background:var(--bg-input);border-radius:99px;overflow:hidden;margin-top:6px">
                <div style="width:${pct}%;height:100%;background:${barColor}"></div>
              </div>
            </div>`;
        })
        .join('')}
    </div>
  `;
}


// ==================== SIMILAR LOTS ON OTHER SERVERS / VC (ITEM 4) ====================
function renderSimilarLotsBlock(item) {
  const words = (item.title || '')
    .toLowerCase()
    .split(/[^a-zа-яё0-9]+/i)
    .filter((w) => w.length >= 3);
  const similar = state.listings
    .filter((l) => l.id !== item.id)
    .map((l) => {
      const low = (l.title || '').toLowerCase();
      let score = l.category === item.category ? 2 : 0;
      for (const w of words) {
        if (low.includes(w)) score += 3;
      }
      if (l.serverId !== item.serverId || l.serverId === 'vc') score += 1;
      return { lot: l, score };
    })
    .filter((x) => x.score >= 2)
    .sort((a, b) => b.score - a.score || a.lot.priceSA - b.lot.priceSA)
    .slice(0, 4)
    .map((x) => x.lot);

  if (!similar.length) return '';

  return `
    <div style="margin-top:18px;border-top:1px solid var(--border-subtle);padding-top:14px">
      <div style="font-size:13px;font-weight:700;margin-bottom:10px">🔍 Похожие лоты на других серверах и Vice City</div>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px">
        ${similar
          .map((s) => {
            const srv = getServerById(s.serverId);
            const cheaper = s.priceSA < item.priceSA;
            return `
              <div class="panel" style="padding:10px 12px;cursor:pointer" data-action="open-listing" data-id="${s.id}">
                <div style="font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${escapeHtml(s.title)}</div>
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px;gap:6px">
                  <strong class="tabular" style="font-size:13px;color:var(--accent-gold)">${formatPrice(s.priceSA)}</strong>
                  ${cheaper ? '<span class="delta-pill delta-good" style="font-size:10px;padding:1px 6px">Дешевле</span>' : ''}
                </div>
                <div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">${escapeHtml(srv.short)}</div>
              </div>`;
          })
          .join('')}
      </div>
    </div>
  `;
}

// ==================== TRADE EXCHANGE CALCULATOR (ITEM 1) ====================
function renderTradeCalc() {
  const tc = state.tradeCalc || { give: [], take: [], giveCashSA: 0, takeCashSA: 0 };
  const rate = state.vcRate || 105;
  const itemById = (id) => ANALYTICS_ITEMS.find((i) => i.id === id);

  const giveItems = (tc.give || []).map(itemById).filter(Boolean);
  const takeItems = (tc.take || []).map(itemById).filter(Boolean);

  const giveItemsSA = giveItems.reduce((s, i) => s + i.avgVC * rate, 0);
  const takeItemsSA = takeItems.reduce((s, i) => s + i.avgVC * rate, 0);
  const totalGiveSA = giveItemsSA + Number(tc.giveCashSA || 0);
  const totalTakeSA = takeItemsSA + Number(tc.takeCashSA || 0);
  const diffSA = totalTakeSA - totalGiveSA;
  const diffVC = Math.round(diffSA / Math.max(1, rate));

  const opts = ANALYTICS_ITEMS.map(
    (i) => `<option value="${i.id}">${escapeHtml(i.name)} (~${formatCompactNumber(i.avgVC)} VC$)</option>`
  ).join('');

  const verdict =
    Math.abs(diffSA) <= 15_000_000
      ? { label: '✅ Честный равный обмен', tone: 'delta-good', sub: 'Разница в пределах погрешности рынка.' }
      : diffSA > 0
        ? { label: `🟢 Вы в плюсе на +${formatCompactNumber(diffSA)} SA$`, tone: 'delta-good', sub: `Выгодная сделка (+${formatCompactNumber(diffVC)} VC$)` }
        : { label: `🔴 Вы в минусе на ${formatCompactNumber(diffSA)} SA$`, tone: 'delta-high', sub: `Попросите доплату минимум ${formatCompactNumber(Math.abs(diffSA))} SA$` };

  return `
    <div class="analytics-grid">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">📤 Вы отдаёте</div>
          <strong class="tabular" style="color:var(--accent-crimson)">${formatCompactNumber(totalGiveSA)} SA$</strong>
        </div>
        <div style="display:flex;gap:8px;margin-bottom:10px">
          <select id="trade-add-give-sel" class="field-select" style="flex:1">${opts}</select>
          <button class="btn btn-secondary btn-sm" data-action="trade-add-item" data-side="give">+ Добавить</button>
        </div>
        <div class="cards-stack" style="margin-bottom:12px">
          ${
            giveItems.length
              ? giveItems
                  .map(
                    (it, idx) => `
                  <div class="tx-row">
                    <span><strong>${escapeHtml(it.name)}</strong> <span style="font-size:12px;color:var(--text-muted)">(${formatCompactNumber(it.avgVC * rate)} SA$)</span></span>
                    <button class="btn btn-ghost btn-sm" data-action="trade-remove-item" data-side="give" data-idx="${idx}">✕</button>
                  </div>`
                  )
                  .join('')
              : '<div style="font-size:12.5px;color:var(--text-muted)">Предметы не выбраны</div>'
          }
        </div>
        <div class="filter-group">
          <label class="filter-label">Ваша доплата деньгами (SA$)</label>
          <input type="number" id="trade-give-cash" class="field-input tabular" value="${tc.giveCashSA || 0}" step="10000000" min="0" />
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">📥 Вы получаете</div>
          <strong class="tabular" style="color:var(--accent-emerald)">${formatCompactNumber(totalTakeSA)} SA$</strong>
        </div>
        <div style="display:flex;gap:8px;margin-bottom:10px">
          <select id="trade-add-take-sel" class="field-select" style="flex:1">${opts}</select>
          <button class="btn btn-secondary btn-sm" data-action="trade-add-item" data-side="take">+ Добавить</button>
        </div>
        <div class="cards-stack" style="margin-bottom:12px">
          ${
            takeItems.length
              ? takeItems
                  .map(
                    (it, idx) => `
                  <div class="tx-row">
                    <span><strong>${escapeHtml(it.name)}</strong> <span style="font-size:12px;color:var(--text-muted)">(${formatCompactNumber(it.avgVC * rate)} SA$)</span></span>
                    <button class="btn btn-ghost btn-sm" data-action="trade-remove-item" data-side="take" data-idx="${idx}">✕</button>
                  </div>`
                  )
                  .join('')
              : '<div style="font-size:12.5px;color:var(--text-muted)">Предметы не выбраны</div>'
          }
        </div>
        <div class="filter-group">
          <label class="filter-label">Доплата вам деньгами (SA$)</label>
          <input type="number" id="trade-take-cash" class="field-input tabular" value="${tc.takeCashSA || 0}" step="10000000" min="0" />
        </div>
      </div>
    </div>

    <div class="panel" style="margin-top:16px">
      <div class="panel-header">
        <div>
          <div class="panel-title">⚖️ Вердикт трейд-калькулятора</div>
          <div style="font-size:12.5px;color:var(--text-secondary)">${verdict.sub}</div>
        </div>
        <span class="delta-pill ${verdict.tone}">${verdict.label}</span>
      </div>
    </div>
  `;
}

// ==================== TOP SELLERS LEADERBOARD VIEW (ITEM 2) ====================
export function renderLeadersView() {
  const list = state.leaders || [];
  return `
    <section class="page-head">
      <div>
        <h1 class="page-title">🏆 Таблица лидеров — Топ продавцы</h1>
        <p class="page-sub">Лучшие игроки Arizona RP Market по выполненным сделкам, рейтингу и статусу. При 100+ сделках открывается закрытый клуб в Discord.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="btn btn-secondary" data-action="refresh-leaders">🔄 Обновить</button>
        <button class="btn btn-secondary" data-action="nav" data-view="catalog">В каталог</button>
      </div>
    </section>

    ${
      list.length
        ? `<div class="cards-stack">
            ${list
              .map((u, idx) => {
                const srv = getServerById(u.server_id);
                const medal = idx === 0 ? '🥇' : idx === 1 ? '🥈' : idx === 2 ? '🥉' : `#${idx + 1}`;
                return `
                  <div class="panel" style="padding:14px 16px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
                    <div style="display:flex;align-items:center;gap:12px">
                      <div style="font-size:18px;font-weight:800;width:36px;text-align:center">${medal}</div>
                      <div>
                        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                          <strong style="font-size:15px">${escapeHtml(u.nick)}</strong>
                          ${u.verified ? '<span class="delta-pill delta-good" style="font-size:11px;padding:2px 7px">✅ Проверенный</span>' : ''}
                          ${u.elite ? '<span class="badge badge-vip-plus" style="font-size:11px">🏆 100+ сделок</span>' : ''}
                          ${u.vip_tier ? `<span class="badge badge-vip" style="font-size:11px">${getTierBadgeLabel(u.vip_tier)}</span>` : ''}
                        </div>
                        <div style="font-size:12.5px;color:var(--text-secondary);margin-top:3px">
                          ${escapeHtml(srv.name)} · Сделок: <strong>${u.deals_count}</strong> · Активных лотов: <strong>${u.lots_count}</strong> · ★ ${u.rating || '0.0'}
                        </div>
                      </div>
                    </div>
                    <div style="display:flex;gap:8px">
                      <button class="btn btn-secondary btn-sm" data-action="open-shop" data-nick="${escapeHtml(u.nick)}">🏪 Лавка</button>
                    </div>
                  </div>`;
              })
              .join('')}
          </div>`
        : `<div class="empty-state">
             <h3>Лидерборд формируется</h3>
             <p>Войдите через Telegram, выставляйте лоты и закрывайте сделки, чтобы попасть в Топ-25 продавцов Arizona RP Market!</p>
             <button class="btn btn-primary" data-action="open-post-modal">${icon('plus', 15)}<span>Подать объявление</span></button>
           </div>`
    }
  `;
}


// ==================== RESELLER PORTFOLIO P&L TAB (ITEM 1) ====================
function renderProfilePortfolioTab() {
  const pf = state.portfolio || { trades: [], totalProfitSA: 0, totalBuySA: 0, roi: 0 };
  const trades = pf.trades || [];
  const rate = state.vcRate || 105;
  const totalProfitVC = Math.round((pf.totalProfitSA || 0) / Math.max(1, rate));

  return `
    <div class="profile-stats-bar" style="margin-bottom:16px">
      <div class="mini-stat">
        <div class="mini-stat-label">Чистый профит (SA$)</div>
        <div class="mini-stat-value tabular" style="color:${pf.totalProfitSA >= 0 ? 'var(--accent-emerald)' : 'var(--accent-crimson)'}">
          ${pf.totalProfitSA >= 0 ? '+' : ''}${formatCompactNumber(pf.totalProfitSA)} SA$
        </div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">В эквиваленте VC$</div>
        <div class="mini-stat-value tabular">${totalProfitVC >= 0 ? '+' : ''}${formatCompactNumber(totalProfitVC)} VC$</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Средний ROI</div>
        <div class="mini-stat-value tabular">${pf.roi || 0}%</div>
      </div>
      <div class="mini-stat">
        <div class="mini-stat-label">Сделок в трекере</div>
        <div class="mini-stat-value tabular">${trades.length}</div>
      </div>
    </div>

    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">➕ Записать сделку перекупа</div>
        </div>
        <form id="portfolio-add-form" class="calc-form">
          <div class="filter-group">
            <label class="filter-label">Предмет / Авто / Бизнес</label>
            <input type="text" id="pf-item-name" class="field-input" placeholder="Например: Магический шар +12" required />
          </div>
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Купил за (SA$)</label>
              <input type="number" id="pf-buy-sa" class="field-input tabular" placeholder="500000000" min="1" required />
            </div>
            <div class="filter-group">
              <label class="filter-label">Продал за (SA$)</label>
              <input type="number" id="pf-sell-sa" class="field-input tabular" placeholder="610000000" min="1" required />
            </div>
          </div>
          <div class="filter-group">
            <label class="filter-label">Комиссия продажи (%)</label>
            <select id="pf-comm" class="field-select">
              <option value="1">1% (ADD VIP + улучшение)</option>
              <option value="2" selected>2% (ADD VIP)</option>
              <option value="4">4% (Обычная лавка)</option>
              <option value="0">0% (Без комиссии)</option>
            </select>
          </div>
          <button type="submit" class="btn btn-primary btn-sm">💾 Сохранить в портфель</button>
        </form>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">📊 История сделок (${trades.length})</div>
          ${trades.length ? '<button class="btn btn-secondary btn-sm" data-action="export-portfolio-csv">📥 Экспорт CSV (VIP)</button>' : ''}
        </div>
        ${
          trades.length
            ? `<div class="tx-list">
                ${trades
                  .map(
                    (t) => `
                  <div class="tx-row">
                    <div>
                      <strong>${escapeHtml(t.item_name)}</strong>
                      <div style="font-size:12px;color:var(--text-muted)">
                        Купил: ${formatCompactNumber(t.buy_sa)} → Продал: ${formatCompactNumber(t.sell_sa)} (ком. ${t.comm_pct}%)
                      </div>
                    </div>
                    <div style="display:flex;align-items:center;gap:8px">
                      <strong class="tabular" style="color:${t.profit_sa >= 0 ? 'var(--accent-emerald)' : 'var(--accent-crimson)'}">
                        ${t.profit_sa >= 0 ? '+' : ''}${formatCompactNumber(t.profit_sa)} SA$
                      </strong>
                      <button class="btn btn-ghost btn-sm" data-action="delete-portfolio-trade" data-id="${t.id}" title="Удалить">✕</button>
                    </div>
                  </div>`
                  )
                  .join('')}
              </div>`
            : '<div style="font-size:13px;color:var(--text-muted)">Сделок пока нет. Запишите первую перепродажу слева, чтобы отслеживать свой чистый профит!</div>'
        }
      </div>
    </div>
  `;
}

// ==================== ENCHANTMENT CALCULATOR (+0 -> +16 — ITEM 2) ====================
function renderEnchantCalc() {
  const e = state.enchantCalc || { fromLvl: 0, toLvl: 12, addVip: true, stonePriceSA: 85000, amuletPriceSA: 1200000, baseItemPriceSA: 450000000, readyMarketPriceSA: 620000000 };
  // Realistic Arizona RP base success rates per level (1..16); ADD VIP doubles success up to +12
  const baseRates = {
    1: 0.50, 2: 0.45, 3: 0.40, 4: 0.35, 5: 0.30, 6: 0.25,
    7: 0.20, 8: 0.15, 9: 0.10, 10: 0.06, 11: 0.04, 12: 0.02,
    13: 0.015, 14: 0.01, 15: 0.008, 16: 0.006,
  };
  let expectedAttempts = 0;
  let expectedAmulets = 0;
  const startL = Math.max(0, Math.min(15, Number(e.fromLvl || 0)));
  const endL = Math.max(startL + 1, Math.min(16, Number(e.toLvl || 12)));
  for (let lvl = startL + 1; lvl <= endL; lvl++) {
    let p = baseRates[lvl] || 0.02;
    if (e.addVip && lvl <= 12) p = Math.min(0.95, p * 2);
    const tries = 1 / p;
    expectedAttempts += tries;
    if (lvl >= 10) expectedAmulets += tries * 0.35;
  }
  const attemptsRound = Math.round(expectedAttempts);
  const amuletsRound = Math.round(expectedAmulets);
  const enchantCostSA = attemptsRound * (Number(e.stonePriceSA || 85000) + 20000) + amuletsRound * Number(e.amuletPriceSA || 1200000);
  const totalCraftSA = Number(e.baseItemPriceSA || 0) + enchantCostSA;
  const readySA = Number(e.readyMarketPriceSA || 0);
  const diffSA = readySA - totalCraftSA;

  return `
    <div class="analytics-grid">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">⚒️ Калькулятор заточки аксессуаров Arizona RP</div>
        </div>
        <div class="calc-form">
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Текущая заточка (+)</label>
              <input type="number" id="ench-from" class="field-input tabular" value="${startL}" min="0" max="15" />
            </div>
            <div class="filter-group">
              <label class="filter-label">Целевая заточка (+)</label>
              <input type="number" id="ench-to" class="field-input tabular" value="${endL}" min="1" max="16" />
            </div>
          </div>
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Цена точильного камня (SA$)</label>
              <input type="number" id="ench-stone" class="field-input tabular" value="${e.stonePriceSA}" step="5000" />
            </div>
            <div class="filter-group">
              <label class="filter-label">Цена точильного амулета (SA$)</label>
              <input type="number" id="ench-amulet" class="field-input tabular" value="${e.amuletPriceSA}" step="100000" />
            </div>
          </div>
          <div class="form-grid-2">
            <div class="filter-group">
              <label class="filter-label">Цена стокового акса (SA$)</label>
              <input type="number" id="ench-base" class="field-input tabular" value="${e.baseItemPriceSA}" step="10000000" />
            </div>
            <div class="filter-group">
              <label class="filter-label">Цена готового +${endL} на рынке (SA$)</label>
              <input type="number" id="ench-ready" class="field-input tabular" value="${readySA}" step="10000000" />
            </div>
          </div>
          <label style="display:flex;align-items:center;gap:8px;font-size:13px;cursor:pointer">
            <input type="checkbox" id="ench-addvip" ${e.addVip ? 'checked' : ''} />
            <span>У меня есть <strong>ADD VIP</strong> (удвоенный шанс заточки до +12)</span>
          </label>
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">Итог расчёта (+${startL} → +${endL})</div>
          <span class="delta-pill ${diffSA >= 0 ? 'delta-good' : 'delta-high'}">${diffSA >= 0 ? '⚒️ Выгоднее точить' : '🛒 Выгоднее купить'}</span>
        </div>
        <div class="calc-result tabular">
          <div class="calc-row">
            <span>Среднее число попыток (камней):</span>
            <strong>~${formatExactNumber(attemptsRound)} шт.</strong>
          </div>
          <div class="calc-row">
            <span>Ориентир амулетов (на +10..+${endL}):</span>
            <strong>~${formatExactNumber(amuletsRound)} шт.</strong>
          </div>
          <div class="calc-row">
            <span>Затраты только на заточку:</span>
            <strong>${formatCompactNumber(enchantCostSA)} SA$</strong>
          </div>
          <div class="calc-row">
            <span>Итого себестоимость (акс + заточка):</span>
            <strong>${formatCompactNumber(totalCraftSA)} SA$</strong>
          </div>
          <div class="calc-row ${diffSA >= 0 ? 'profit' : 'loss'}">
            <span>Разница vs покупка готового:</span>
            <span>${diffSA >= 0 ? `Экономия +${formatCompactNumber(diffSA)} SA$` : `Переплата ${formatCompactNumber(Math.abs(diffSA))} SA$`}</span>
          </div>
        </div>
      </div>
    </div>
  `;
}

// ==================== 33 SERVERS + VC PRICE MAP (ITEM 4) ====================
function renderPriceMapView() {
  const selId = state.priceMapItemId || ANALYTICS_ITEMS[0].id;
  const item = ANALYTICS_ITEMS.find((i) => i.id === selId) || ANALYTICS_ITEMS[0];
  const opts = ANALYTICS_ITEMS.map(
    (i) => `<option value="${i.id}" ${i.id === item.id ? 'selected' : ''}>${escapeHtml(i.name)} (${formatCompactNumber(i.avgVC)} VC$)</option>`
  ).join('');

  const rows = SERVERS.filter((s) => s.id !== 'all').map((s, idx) => {
    const rate = s.vcRate || 105;
    // Check if there's an actual live listing on this server for this item
    const qFirst = item.name.split(' ')[0].toLowerCase();
    const liveMatch = state.listings.find(
      (l) => l.serverId === s.id && (l.title || '').toLowerCase().includes(qFirst)
    );
    const localFactor = s.id === 'vc' ? 1.0 : 0.94 + ((idx * 17) % 13) * 0.01;
    const estSA = liveMatch ? liveMatch.priceSA : Math.round(item.avgVC * rate * localFactor);
    const estVC = Math.round(estSA / Math.max(1, rate));
    return { server: s, rate, estSA, estVC, isLive: Boolean(liveMatch) };
  });

  rows.sort((a, b) => a.estVC - b.estVC);
  const cheapest = rows[0];
  const priciest = rows[rows.length - 1];
  const spreadVC = priciest ? priciest.estVC - cheapest.estVC : 0;

  return `
    <div class="panel" style="margin-bottom:16px">
      <div class="panel-header" style="flex-wrap:wrap;gap:10px">
        <div>
          <div class="panel-title">🗺️ Карта цен по всем 33 серверам + Vice City</div>
          <div style="font-size:12.5px;color:var(--text-secondary)">Выберите предмет, чтобы увидеть, где дешевле купить и куда выгоднее перегнать</div>
        </div>
        <select id="pricemap-item-select" class="field-select" style="max-width:300px">${opts}</select>
      </div>
      ${
        cheapest && priciest
          ? `<div class="profile-stats-bar" style="margin-top:8px">
               <div class="mini-stat">
                 <div class="mini-stat-label">🟢 Дешевле всего купить</div>
                 <div class="mini-stat-value" style="font-size:15px;color:var(--accent-emerald)">${escapeHtml(cheapest.server.short)} · ${formatCompactNumber(cheapest.estVC)} VC$</div>
               </div>
               <div class="mini-stat">
                 <div class="mini-stat-label">🔥 Дороже всего продать</div>
                 <div class="mini-stat-value" style="font-size:15px;color:var(--accent-gold)">${escapeHtml(priciest.server.short)} · ${formatCompactNumber(priciest.estVC)} VC$</div>
               </div>
               <div class="mini-stat">
                 <div class="mini-stat-label">💰 Потенциал перегона</div>
                 <div class="mini-stat-value tabular" style="color:var(--accent-emerald)">+${formatCompactNumber(spreadVC)} VC$</div>
               </div>
             </div>`
          : ''
      }
    </div>

    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px">
      ${rows
        .map(
          (r, i) => `
        <div class="panel" style="padding:11px 13px;cursor:pointer" data-action="jump-server-catalog" data-server="${escapeHtml(r.server.id)}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
            <strong style="font-size:13px">${escapeHtml(r.server.name)}</strong>
            ${i < 3 ? '<span class="delta-pill delta-good" style="font-size:10px;padding:1px 6px">Выгодно</span>' : r.isLive ? '<span class="tag-chip" style="font-size:10px">Лот</span>' : ''}
          </div>
          <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-top:6px" class="tabular">
            <strong style="color:var(--accent-gold)">${formatCompactNumber(r.estSA)} SA$</strong>
            <span style="color:var(--text-secondary)">${formatCompactNumber(r.estVC)} VC$ (×${r.rate})</span>
          </div>
        </div>`
        )
        .join('')}
    </div>
  `;
}


// ==================== VIP DEAL RADAR (BELOW MARKET FINDER) ====================
function renderVipDealRadar() {
  const tier = state.subscription?.tier || '';
  const hasAccess = tier === 'vip_pro' || tier === 'vip_plus';
  const rate = state.vcRate || 105;

  const bargains = state.listings
    .map((lot) => {
      const low = (lot.title || '').toLowerCase();
      const ref = ANALYTICS_ITEMS.find((a) => low.includes(a.name.split(' ')[0].toLowerCase()));
      if (!ref || !lot.priceSA) return null;
      const marketSA = ref.avgVC * rate;
      const diffPct = Math.round(((marketSA - lot.priceSA) / Math.max(1, marketSA)) * 100);
      if (diffPct < 8) return null;
      return { lot, ref, marketSA, diffPct, profitSA: marketSA - lot.priceSA };
    })
    .filter(Boolean)
    .sort((a, b) => b.diffPct - a.diffPct)
    .slice(0, 12);

  return `
    <div class="panel" style="margin-bottom:16px">
      <div class="panel-header" style="flex-wrap:wrap;gap:10px">
        <div>
          <div class="panel-title">🔥 VIP-Радар «Дешевле рынка» (Сливы ЦР / АБ / VC)</div>
          <div style="font-size:12.5px;color:var(--text-secondary)">Автоматически находит лоты, которые продаются минимум на 8–10% ниже средней цены Vice City</div>
        </div>
        <span class="badge ${hasAccess ? 'badge-vip-plus' : 'badge-vip'}">${hasAccess ? '✅ Доступ открыт' : '🔒 Нужен VIP Pro / VIP Plus'}</span>
      </div>
    </div>

    ${
      !hasAccess
        ? `<div class="panel" style="text-align:center;padding:34px 20px;border:1px solid rgba(242,169,59,0.4)">
             <div style="font-size:32px;margin-bottom:8px">🔥</div>
             <h3 style="font-family:var(--font-display);font-size:18px">Найдено выгодных сливов ниже рынка: ${bargains.length || 'сканирование...'}</h3>
             <p style="font-size:13.5px;color:var(--text-secondary);max-width:480px;margin:8px auto 16px">
               VIP-Радар показывает точные лоты с потенциальным профитом перепродажи, сервер и прямой контакт продавца.
               Окупается с первой же сделки на ЦР или Vice City!
             </p>
             <button class="btn btn-gold" data-action="nav" data-view="vip">${icon('crown', 15)}<span>Открыть доступ с VIP Pro / VIP Plus</span></button>
           </div>`
        : bargains.length
          ? `<div class="cards-stack">
              ${bargains
                .map((b) => {
                  const srv = getServerById(b.lot.serverId);
                  return `
                    <div class="panel" style="padding:14px 16px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;cursor:pointer" data-action="open-listing" data-id="${b.lot.id}">
                      <div>
                        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                          <strong>${escapeHtml(b.lot.title)}</strong>
                          <span class="delta-pill delta-good">-${b.diffPct}% от рынка</span>
                        </div>
                        <div style="font-size:12.5px;color:var(--text-secondary);margin-top:4px">
                          ${escapeHtml(srv.name)} · Цена: <strong style="color:var(--accent-gold)">${formatCompactNumber(b.lot.priceSA)} SA$</strong>
                          · Рынок: ${formatCompactNumber(b.marketSA)} SA$ · Потенциал: <strong style="color:var(--accent-emerald)">+${formatCompactNumber(b.profitSA)} SA$</strong>
                        </div>
                      </div>
                      <button class="btn btn-primary btn-sm">Открыть лот →</button>
                    </div>`;
                })
                .join('')}
            </div>`
          : `<div class="empty-state">
               <h3>Пока нет лотов ниже рынка на 8%+</h3>
               <p>Как только кто-то выставит товар ниже средней цены Vice City — он мгновенно появится здесь!</p>
             </div>`
    }
  `;
}
