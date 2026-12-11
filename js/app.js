// Main Application Controller & Event Wiring
import {
  state,
  subscribe,
  notify,
  toggleFavorite,
  saveCurrentSearch,
  deleteSavedSearch,
  applySavedSearch,
  loginWithTelegram,
  updateUserProfile,
  logoutUser,
  addListing,
  mergeServerListings,
  toggleCompare,
  toggleSmartTag,
  bumpListing,
  deleteListing,
  openOrCreateChat,
  sendChatMessage,
  addSellerReview,
  topUpWallet,
  purchaseVipPlan,
  applyBoostToListing,
  applyServerWalletSync,
  buildVrAdText,
  triggerAutoSendNow,
} from './store.js';
import { ANALYTICS_ITEMS } from './data.js';
import {
  renderTopbar,
  renderMobileNav,
  renderCatalogView,
  renderAnalyticsView,
  renderVipView,
  renderChatsView,
  renderFavoritesView,
  renderSavedSearchesView,
  renderMyListingsView,
  renderListingModal,
  renderSellerModal,
  renderPostModal,
  renderCompareModal,
  renderPaymentModal,
  renderAuthModal,
  renderAuctionsView,
  renderCreateAuctionModal,
  renderAuctionBidModal,
  renderAntiscamView,
  renderScamReportModal,
  renderShopView,
  renderOfferModal,
  renderMonitoringView,
  renderLeadersView,
} from './views.js';

const topbarEl = document.getElementById('topbar');
const mainEl = document.getElementById('main-view');
const mobileNavEl = document.getElementById('mobile-nav');
const modalRootEl = document.getElementById('modal-root');
const toastRootEl = document.getElementById('toast-root');

let currentModal = null; // { type: 'listing'|'seller'|'post'|'auth'|'payment', id?: string }
let authSession = null;
let authPollTimer = null;
let paymentCtx = null;
let paymentPollTimer = null;
let pendingPostImages = [];
let deferredInstallPrompt = null;

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredInstallPrompt = e;
  state.pwaPromptReady = true;
});

function updatePostPriceVerdict(title, price, currency) {
  const el = document.getElementById('post-price-verdict');
  if (!el) return;
  const q = (title || '').trim().toLowerCase();
  if (!q || !price || price <= 0) {
    el.innerHTML = '';
    return;
  }
  const match = ANALYTICS_ITEMS.find((i) => q.includes(i.name.toLowerCase()) || i.name.toLowerCase().includes(q));
  if (!match) {
    el.innerHTML = '';
    return;
  }
  const rate = state.vcRate || 105;
  const avgSA = match.avgVC * rate;
  const inputSA = currency === 'VC$' ? price * rate : price;
  const pct = Math.round(((inputSA - avgSA) / Math.max(1, avgSA)) * 100);
  if (pct <= -10) {
    el.innerHTML = `<span class="delta-pill delta-good">⚡ Ниже рынка на ${Math.abs(pct)}% — купят очень быстро (рынок ~${Math.round(avgSA / 1e6)}кк SA$)</span>`;
  } else if (pct >= 15) {
    el.innerHTML = `<span class="delta-pill delta-high">🔴 Выше рынка на +${pct}% (средняя ~${Math.round(avgSA / 1e6)}кк SA$)</span>`;
  } else {
    el.innerHTML = `<span class="delta-pill delta-good">🟢 В рынке (${pct >= 0 ? '+' : ''}${pct}% к средней ~${Math.round(avgSA / 1e6)}кк SA$)</span>`;
  }
}

async function loadPortfolio() {
  if (!state.user?.tgId) return;
  try {
    const r = await fetch(`/api/portfolio?tg_id=${encodeURIComponent(state.user.tgId)}`);
    if (r.ok) {
      state.portfolio = await r.json();
      notify();
    }
  } catch { /* ignore */ }
}

async function loadLeaders() {
  try {
    const r = await fetch('/api/leaders');
    if (r.ok) {
      const d = await r.json();
      state.leaders = d.leaders || [];
      notify();
    }
  } catch { /* ignore */ }
}

async function loadServersMonitor() {
  try {
    const r = await fetch('/api/servers/status');
    if (r.ok) {
      state.serversMonitor = await r.json();
      notify();
    }
  } catch { /* ignore */ }
}

async function loadUserOffers() {
  if (!state.user?.tgId) return;
  try {
    const r = await fetch(`/api/offers?tg_id=${encodeURIComponent(state.user.tgId)}`);
    if (r.ok) {
      state.offers = await r.json();
      notify();
    }
  } catch { /* ignore */ }
}

async function loadReferralAndSellerProfile() {
  if (!state.user?.tgId) return;
  try {
    const [rRef, rSp] = await Promise.all([
      fetch(`/api/referrals?tg_id=${encodeURIComponent(state.user.tgId)}`),
      fetch(`/api/seller/profile?tg_id=${encodeURIComponent(state.user.tgId)}`),
    ]);
    if (rRef.ok) state.referralStats = await rRef.json();
    if (rSp.ok) state.sellerProfile = await rSp.json();
    // Apply pending referral from ?ref=
    const pendingRef = localStorage.getItem('arz_ref');
    if (pendingRef && pendingRef !== String(state.user.tgId)) {
      fetch('/api/referrals/apply', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ referredTgId: state.user.tgId, referrerTgId: pendingRef }),
      }).catch(() => {});
      localStorage.removeItem('arz_ref');
    }
    notify();
  } catch { /* ignore */ }
}

async function loadAuctions() {
  try {
    const r = await fetch(`/api/auctions?server_id=${encodeURIComponent(state.auctionServerFilter || 'all')}`);
    if (r.ok) {
      const d = await r.json();
      state.auctions = d.auctions || [];
      notify();
    }
  } catch {}
}

async function loadSniperAlerts() {
  if (!state.user?.tgId) return;
  try {
    const r = await fetch(`/api/alerts?tg_id=${encodeURIComponent(state.user.tgId)}`);
    if (r.ok) {
      const d = await r.json();
      state.sniperAlerts = d.alerts || [];
      notify();
    }
  } catch {}
}

async function loadAntiscamRecent() {
  try {
    const r = await fetch('/api/antiscam/recent');
    if (r.ok) {
      const d = await r.json();
      state.antiscamRecent = d.reports || [];
      notify();
    }
  } catch {}
}

async function openShopByNick(nick) {
  if (!nick) return;
  state.shopNick = nick;
  state.view = 'shop';
  closeModal();
  notify();
  try {
    const r = await fetch(`/api/shop?nick=${encodeURIComponent(nick)}`);
    if (r.ok) {
      state.shopData = await r.json();
      notify();
    }
  } catch {}
}

async function uploadSingleFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const res = await fetch('/api/upload', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ dataUrl: reader.result, filename: file.name }),
        });
        const d = await res.json();
        if (res.ok && d.url) resolve(d.url);
        else reject(new Error(d.error || 'Ошибка загрузки'));
      } catch (err) {
        reject(err);
      }
    };
    reader.onerror = () => reject(new Error('Ошибка чтения файла'));
    reader.readAsDataURL(file);
  });
}

function stopPaymentPolling() {
  if (paymentPollTimer) {
    clearInterval(paymentPollTimer);
    paymentPollTimer = null;
  }
}

async function openPaymentFlow(purpose = 'topup', amountRub = 500) {
  if (!state.user) {
    openModal({ type: 'auth' });
    startTelegramAuthSession();
    showToast('Войдите в аккаунт для оплаты');
    return;
  }
  stopPaymentPolling();
  paymentCtx = {
    purpose,
    amountRub: Number(amountRub) || 500,
    provider: 'cryptobot',
    providers: null,
    activePayment: null,
  };
  openModal({ type: 'payment' });
  try {
    const res = await fetch('/api/payments/providers');
    if (res.ok) {
      const providers = await res.json();
      paymentCtx.providers = providers;
      if (providers.cryptobot?.configured) paymentCtx.provider = 'cryptobot';
      else if (providers.stars?.configured) paymentCtx.provider = 'stars';
      if (currentModal?.type === 'payment') renderModal();
    }
  } catch {
    // Keep default providers
  }
}

function startPaymentPolling(payId) {
  stopPaymentPolling();
  paymentPollTimer = setInterval(async () => {
    if (!paymentCtx?.activePayment || currentModal?.type !== 'payment') {
      stopPaymentPolling();
      return;
    }
    try {
      const r = await fetch(`/api/payments/status?id=${encodeURIComponent(payId)}`);
      if (!r.ok) return;
      const data = await r.json();
      if (data.payment) {
        paymentCtx.activePayment = data.payment;
        if (data.payment.status === 'paid') {
          stopPaymentPolling();
          applyServerWalletSync(data.wallet, data.payment);
          showToast(`Оплата ${data.payment.amount_rub} ₽ успешно зачислена!`, 'success');
        }
        renderModal();
      }
    } catch {
      // Ignore transient errors
    }
  }, 2500);
}

function stopAuthPolling() {
  if (authPollTimer) {
    clearInterval(authPollTimer);
    authPollTimer = null;
  }
}

async function startTelegramAuthSession() {
  stopAuthPolling();
  try {
    const res = await fetch('/api/auth/start', { method: 'POST' });
    if (!res.ok) throw new Error('API error');
    authSession = await res.json();
    authSession.status = 'pending';
  } catch {
    // Offline fallback if opened via file://
    const fallbackCode = 'ARZ-' + Math.floor(100000 + Math.random() * 900000);
    authSession = {
      code: fallbackCode,
      botUsername: 'arizona_market_auth_bot',
      deepLink: `https://t.me/arizona_market_auth_bot?start=login_${fallbackCode}`,
      botConfigured: false,
      status: 'pending',
    };
  }
  if (currentModal?.type === 'auth') renderModal();

  // Poll server every 2s for Telegram bot confirmation
  authPollTimer = setInterval(async () => {
    if (!authSession || currentModal?.type !== 'auth') {
      stopAuthPolling();
      return;
    }
    try {
      const r = await fetch(`/api/auth/status?code=${encodeURIComponent(authSession.code)}`);
      if (!r.ok) return;
      const data = await r.json();
      if (data.status === 'confirmed') {
        stopAuthPolling();
        loginWithTelegram({
          tgId: data.tg_id,
          nick: data.rp_nick || 'Arizona_Player',
          tg: data.tg_username || '@telegram_user',
          serverId: data.server_id || '07',
        });
        closeModal();
        showToast(`Вход через Telegram подтверждён! Привет, ${data.rp_nick}`, 'success');
      } else if (data.status === 'cancelled' || data.status === 'expired') {
        authSession.status = data.status;
        stopAuthPolling();
        renderModal();
      }
    } catch {
      // Ignore transient network errors
    }
  }, 2000);
}

function showToast(message, type = 'default') {
  const el = document.createElement('div');
  el.className = `toast ${type === 'success' ? 'toast-success' : ''}`;
  el.textContent = message;
  toastRootEl.appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

function openModal(modal) {
  currentModal = modal;
  renderModal();
}

function closeModal() {
  stopAuthPolling();
  stopPaymentPolling();
  currentModal = null;
  modalRootEl.classList.add('hidden');
  modalRootEl.innerHTML = '';
}

function renderModal() {
  if (!currentModal) {
    modalRootEl.classList.add('hidden');
    return;
  }
  let html = '';
  if (currentModal.type === 'listing') html = renderListingModal(currentModal.id);
  else if (currentModal.type === 'seller') html = renderSellerModal(currentModal.id);
  else if (currentModal.type === 'post') html = renderPostModal(currentModal.dealType || 'sell');
  else if (currentModal.type === 'compare') html = renderCompareModal();
  else if (currentModal.type === 'payment') html = renderPaymentModal(paymentCtx);
  else if (currentModal.type === 'auth') html = renderAuthModal(authSession);
  else if (currentModal.type === 'create-auction') html = renderCreateAuctionModal();
  else if (currentModal.type === 'auction-bid') html = renderAuctionBidModal(currentModal.id);
  else if (currentModal.type === 'scam-report') html = renderScamReportModal();
  else if (currentModal.type === 'offer') html = renderOfferModal(currentModal.id);

  modalRootEl.innerHTML = html;
  modalRootEl.classList.remove('hidden');
}

function renderApp() {
  // Preserve search focus & cursor if user is typing in global search
  const activeEl = document.activeElement;
  const activeId = activeEl?.id;
  const selectionStart = activeEl?.selectionStart;

  topbarEl.innerHTML = renderTopbar();
  mobileNavEl.innerHTML = renderMobileNav();

  switch (state.view) {
    case 'analytics':
      mainEl.innerHTML = renderAnalyticsView();
      break;
    case 'vip':
      mainEl.innerHTML = renderVipView();
      break;
    case 'chats':
      mainEl.innerHTML = renderChatsView();
      break;
    case 'favorites':
      mainEl.innerHTML = renderFavoritesView();
      break;
    case 'searches':
      mainEl.innerHTML = renderSavedSearchesView();
      break;
    case 'my-listings':
      mainEl.innerHTML = renderMyListingsView();
      break;
    case 'auctions':
      mainEl.innerHTML = renderAuctionsView();
      break;
    case 'antiscam':
      mainEl.innerHTML = renderAntiscamView();
      break;
    case 'shop':
      mainEl.innerHTML = renderShopView();
      break;
    case 'monitoring':
      mainEl.innerHTML = renderMonitoringView();
      break;
    case 'leaders':
      mainEl.innerHTML = renderLeadersView();
      break;
    default:
      mainEl.innerHTML = renderCatalogView();
  }

  if (currentModal) renderModal();

  // Scroll chat to bottom
  const msgBox = document.getElementById('chat-messages-box');
  if (msgBox) msgBox.scrollTop = msgBox.scrollHeight;

  // Restore focus for continuous typing inputs
  if (activeId && ['global-search-input', 'analytics-search-input', 'filter-min-price', 'filter-max-price', 'vc-rate-input', 'calc-buy', 'calc-sell', 'calc-rate', 'arb-buy-sa', 'arb-sell-sa', 'arb-buy-rate', 'arb-sell-rate', 'arb-flight-sa', 'trade-give-cash', 'trade-take-cash', 'ench-from', 'ench-to', 'ench-stone', 'ench-amulet', 'ench-base', 'ench-ready'].includes(activeId)) {
    const restored = document.getElementById(activeId);
    if (restored) {
      restored.focus();
      if (typeof selectionStart === 'number' && restored.type === 'text') {
        restored.setSelectionRange(selectionStart, selectionStart);
      }
    }
  }
}

// ==================== GLOBAL CLICK DELEGATION ====================
document.addEventListener('click', (e) => {
  // Close custom server dropdown when clicking outside
  if (state.serverMenuOpen && !e.target.closest('#server-dropdown')) {
    state.serverMenuOpen = false;
    notify();
  }

  // Close modal when clicking backdrop directly
  if (e.target === modalRootEl) {
    closeModal();
    return;
  }

  const target = e.target.closest('[data-action]');
  if (!target) return;

  const action = target.dataset.action;

  if (action === 'toggle-server-menu') {
    e.stopPropagation();
    state.serverMenuOpen = !state.serverMenuOpen;
    notify();
    return;
  }

  if (action === 'pick-server') {
    state.filters.serverId = target.dataset.server;
    state.serverMenuOpen = false;
    if (state.view !== 'catalog') state.view = 'catalog';
    notify();
    return;
  }

  if (action === 'set-profile-tab') {
    state.profileTab = target.dataset.tab;
    if (state.profileTab === 'offers') loadUserOffers();
    if (state.profileTab === 'growth') loadReferralAndSellerProfile();
    if (state.profileTab === 'portfolio') loadPortfolio();
    notify();
    return;
  }

  if (action === 'export-portfolio-csv') {
    const tier = state.subscription?.tier || '';
    if (!tier) {
      showToast('Экспорт портфеля в CSV доступен владельцам VIP / VIP Pro / VIP Plus!');
      state.view = 'vip';
      notify();
      return;
    }
    const rows = state.portfolio?.trades || [];
    if (!rows.length) {
      showToast('Портфель пуст');
      return;
    }
    const header = 'Предмет;Купил SA$;Продал SA$;Комиссия %;Чистая прибыль SA$\n';
    const body = rows.map((t) => `"${String(t.item_name).replace(/"/g, '""')}";${t.buy_sa};${t.sell_sa};${t.comm_pct};${t.profit_sa}`).join('\n');
    const blob = new Blob(['\uFEFF' + header + body], { type: 'text/csv;charset=utf-8;' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'arizona_portfolio.csv';
    a.click();
    showToast('📥 Портфель выгружен в CSV!', 'success');
    return;
  }

  if (action === 'delete-portfolio-trade') {
    if (!state.user?.tgId) return;
    fetch('/api/portfolio/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: target.dataset.id, tgId: state.user.tgId }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d.ok) {
          showToast('Сделка удалена из портфеля');
          loadPortfolio();
        }
      })
      .catch(() => {});
    return;
  }

  if (action === 'drop-lot-price') {
    if (!state.user?.tgId) return;
    const lid = target.dataset.id;
    const oldP = Number(target.dataset.price || 0);
    const input = prompt(`Новая цена в SA$ (сейчас ${oldP.toLocaleString('ru-RU')} SA$).\nЕсли цена станет ниже — все, кто добавил лот в Избранное, получат алерт в Telegram:`, String(Math.round(oldP * 0.9)));
    const newP = Number((input || '').replace(/\s+/g, ''));
    if (!newP || newP <= 0) return;
    fetch('/api/listings/update-price', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: lid, sellerTgId: state.user.tgId, newPriceSA: newP }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d.ok) {
          const lot = state.listings.find((l) => l.id === lid);
          if (lot) lot.priceSA = newP;
          notify();
          showToast(
            d.notifiedWatchers > 0
              ? `📉 Цена обновлена! Уведомлено в Telegram: ${d.notifiedWatchers} чел.`
              : '📉 Цена обновлена!',
            'success'
          );
        } else {
          showToast(d.error || 'Не удалось обновить цену');
        }
      })
      .catch(() => showToast('Ошибка сети'));
    return;
  }

  if (action === 'open-offer-modal') {
    if (!state.user) {
      openModal({ type: 'auth' });
      showToast('Войдите через Telegram, чтобы предложить цену');
      return;
    }
    openModal({ type: 'offer', id: target.dataset.id });
    return;
  }

  if (action === 'set-offer-preset') {
    const inp = document.getElementById('offer-price-input');
    if (inp) inp.value = target.dataset.val || '';
    return;
  }

  if (action === 'respond-offer') {
    const offerId = target.dataset.id;
    const decision = target.dataset.decision;
    fetch('/api/offers/respond', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ offerId, decision }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d.ok) {
          showToast(decision === 'accepted' ? 'Предложение принято! Покупателю отправлено уведомление в ТГ' : 'Предложение отклонено', 'success');
          loadUserOffers();
        }
      })
      .catch(() => showToast('Ошибка сети'));
    return;
  }

  if (action === 'refresh-leaders') {
    loadLeaders().then(() => showToast('Таблица лидеров обновлена', 'success'));
    return;
  }

  if (action === 'trade-add-item') {
    const side = target.dataset.side === 'take' ? 'take' : 'give';
    const sel = document.getElementById(side === 'give' ? 'trade-add-give-sel' : 'trade-add-take-sel');
    if (sel?.value && state.tradeCalc[side].length < 5) {
      state.tradeCalc[side].push(sel.value);
      notify();
    }
    return;
  }

  if (action === 'trade-remove-item') {
    const side = target.dataset.side === 'take' ? 'take' : 'give';
    const idx = Number(target.dataset.idx);
    if (!Number.isNaN(idx)) {
      state.tradeCalc[side].splice(idx, 1);
      notify();
    }
    return;
  }

  if (action === 'apply-post-hint') {
    const hid = target.dataset.hintId;
    const found = ANALYTICS_ITEMS.find((i) => i.id === hid);
    if (found) {
      const titleEl = document.getElementById('post-title');
      const catEl = document.getElementById('post-category');
      const priceEl = document.getElementById('post-price');
      const curEl = document.getElementById('post-currency');
      const tagsEl = document.getElementById('post-tags');
      if (titleEl) titleEl.value = found.name;
      if (catEl && found.category) catEl.value = found.category;
      if (curEl) curEl.value = 'SA$';
      if (priceEl) priceEl.value = Math.round(found.avgVC * (state.vcRate || 105));
      if (tagsEl && !tagsEl.value) tagsEl.value = `${found.category === 'vehicles' ? 'Тюнинг, АБ' : 'ЦР, VC'}, торг`;
      const hintsEl = document.getElementById('post-smart-hints');
      if (hintsEl) hintsEl.innerHTML = '';
      updatePostPriceVerdict(found.name, Number(priceEl?.value || 0), 'SA$');
      showToast(`Подставлена рыночная цена для «${found.name}»`, 'success');
    }
    return;
  }

  if (action === 'refresh-monitoring') {
    loadServersMonitor().then(() => showToast('Онлайн серверов обновлён', 'success'));
    return;
  }

  if (action === 'jump-server-catalog') {
    state.filters.serverId = target.dataset.server || 'all';
    state.view = 'catalog';
    notify();
    window.scrollTo({ top: 0, behavior: 'smooth' });
    return;
  }

  if (action === 'copy-text') {
    const txt = target.dataset.text || '';
    navigator.clipboard?.writeText(txt).then(() => showToast('Скопировано в буфер обмена', 'success'));
    return;
  }

  if (action === 'mark-deal-complete') {
    if (!state.user?.tgId) return;
    fetch('/api/seller/deal-complete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tgId: state.user.tgId, delta: 1 }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d.ok) {
          state.sellerProfile = {
            ...state.sellerProfile,
            deals_count: d.profile.deals_count,
            elite: d.profile.deals_count >= 100,
          };
          notify();
          showToast(
            d.justReached100
              ? '🏆 100 сделок! Выдана роль Элитный продавец (100+) и открыт секретный Discord-канал!'
              : `✅ Сделка засчитана (${d.profile.deals_count} / 100)`,
            'success'
          );
        }
      })
      .catch(() => showToast('Ошибка сети'));
    return;
  }

  if (action === 'toggle-fav') {
    e.stopPropagation();
    const added = toggleFavorite(target.dataset.id);
    if (state.user?.tgId) {
      fetch('/api/favorites/watch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ listingId: target.dataset.id, tgId: state.user.tgId, active: added }),
      }).catch(() => {});
    }
    showToast(added ? 'Добавлено в избранное (алерты снижения цены вкл)' : 'Убрано из избранного', added ? 'success' : 'default');
    return;
  }

  if (action === 'nav') {
    state.view = target.dataset.view;
    closeModal();
    notify();
    if (state.view === 'auctions') loadAuctions();
    else if (state.view === 'searches') loadSniperAlerts();
    else if (state.view === 'antiscam') loadAntiscamRecent();
    else if (state.view === 'monitoring') loadServersMonitor();
    else if (state.view === 'leaders') loadLeaders();
    else if (state.view === 'my-listings') {
      loadUserOffers();
      loadReferralAndSellerProfile();
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
    return;
  }

  if (action === 'open-create-auction') {
    if (!state.user) {
      openModal({ type: 'auth' });
      startTelegramAuthSession();
      showToast('Войдите через Telegram, чтобы создать аукцион');
      return;
    }
    openModal({ type: 'create-auction' });
    return;
  }

  if (action === 'open-bid-modal') {
    openModal({ type: 'auction-bid', id: target.dataset.id });
    return;
  }

  if (action === 'auction-buyout') {
    if (!state.user) {
      openModal({ type: 'auth' });
      startTelegramAuthSession();
      showToast('Войдите через Telegram для выкупа');
      return;
    }
    const aucId = target.dataset.id;
    fetch('/api/auctions/bid', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        auctionId: aucId,
        bidderTgId: state.user.tgId || state.user.id,
        bidderNick: state.user.nick,
        isBuyout: true,
      }),
    })
      .then((r) => r.json().then((d) => ({ ok: r.ok, d })))
      .then(({ ok, d }) => {
        if (!ok) {
          showToast(d.error || 'Не удалось оформить выкуп');
          return;
        }
        showToast(d.message || 'Блиц-выкуп оформлен!', 'success');
        closeModal();
        loadAuctions();
      })
      .catch(() => showToast('Ошибка соединения'));
    return;
  }

  if (action === 'delete-sniper-alert') {
    const id = target.dataset.id;
    fetch('/api/alerts/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, tgId: state.user?.tgId || '' }),
    })
      .then(() => {
        state.sniperAlerts = state.sniperAlerts.filter((a) => a.id !== id);
        notify();
        showToast('Снайпер-фильтр удалён');
      })
      .catch(() => {});
    return;
  }

  if (action === 'open-scam-report-modal') {
    openModal({ type: 'scam-report' });
    return;
  }

  if (action === 'open-my-shop') {
    if (state.user) openShopByNick(state.user.nick);
    return;
  }

  if (action === 'open-shop-nick') {
    openShopByNick(target.dataset.nick);
    return;
  }

  if (action === 'copy-shop-link') {
    const url = target.dataset.url;
    navigator.clipboard?.writeText(url).catch(() => {});
    showToast('Ссылка на лавку скопирована!', 'success');
    return;
  }

  if (action === 'copy-vr-shop') {
    const txt = `/vr Продаю аксы, скины и авто! Все лоты в моей лавке: ${target.dataset.url}`;
    navigator.clipboard?.writeText(txt).catch(() => {});
    showToast('Текст для /vr скопирован!', 'success');
    return;
  }

  if (action === 'install-pwa') {
    if (deferredInstallPrompt) {
      deferredInstallPrompt.prompt();
      deferredInstallPrompt.userChoice.finally(() => {
        deferredInstallPrompt = null;
        state.pwaPromptReady = false;
      });
    } else {
      showToast('Нажмите «Поделиться» → «На экран Домой» (iOS) или ⋮ → «Установить приложение» (Android/Chrome)');
    }
    return;
  }

  if (action === 'sync-discord-vip') {
    if (!state.user) return;
    const handle = document.getElementById('prof-discord')?.value?.trim() || state.user.discord || '';
    if (!handle) {
      showToast('Сначала укажите ваш Discord-ник в поле «Discord» и сохраните профиль');
      return;
    }
    showToast('Синхронизируем VIP-роль в Discord...');
    fetch('/api/discord/sync-vip', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tgId: state.user.tgId || state.user.id,
        discordHandle: handle,
        vipTier: state.subscription?.tier || '',
      }),
    })
      .then((r) => r.json().then((d) => ({ ok: r.ok, d })))
      .then(({ ok, d }) => {
        showToast(d.message || (ok ? 'Роль выдана!' : 'Не удалось выдать роль'), ok ? 'success' : 'default');
      })
      .catch(() => showToast('Ошибка связи с сервером'));
    return;
  }

  if (action === 'set-currency') {
    state.currency = target.dataset.currency;
    notify();
    return;
  }

  if (action === 'set-category') {
    state.filters.category = target.dataset.category;
    state.filters.smartTags = [];
    notify();
    return;
  }

  if (action === 'toggle-smart-tag') {
    toggleSmartTag(target.dataset.tag);
    return;
  }

  if (action === 'set-analytics-tab') {
    state.analyticsTab = target.dataset.tab;
    notify();
    return;
  }

  if (action === 'search-set-parts') {
    state.filters.category = 'accessories';
    state.view = 'catalog';
    notify();
    return;
  }

  if (action === 'toggle-compare') {
    e.stopPropagation();
    const res = toggleCompare(target.dataset.id);
    if (res.full) showToast('Можно сравнить максимум 3 лота');
    return;
  }

  if (action === 'open-compare-modal') {
    openModal({ type: 'compare' });
    return;
  }

  if (action === 'clear-compare') {
    state.compareIds = [];
    notify();
    return;
  }

  if (action === 'open-buy-request') {
    if (!state.user) {
      openModal({ type: 'auth' });
      startTelegramAuthSession();
      showToast('Войдите в аккаунт, чтобы разместить заявку на скупку');
      return;
    }
    pendingPostImages = [];
    openModal({ type: 'post', dealType: 'buy' });
    return;
  }

  if (action === 'publish-lot-channel') {
    const lot = state.listings.find((l) => l.id === target.dataset.id);
    if (!lot) return;
    fetch('/api/listings/publish-channel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...lot,
        sellerNick: state.user?.nick || 'Player',
        sellerTg: state.user?.tg || '',
      }),
    })
      .then((r) => r.json())
      .then((d) => showToast(d.ok ? 'Лот опубликован в @arizona_rp_market_news!' : (d.message || 'Ошибка публикации'), d.ok ? 'success' : 'default'))
      .catch(() => showToast('Не удалось отправить в канал'));
    return;
  }

  if (action === 'set-deal-type') {
    state.filters.dealType = target.dataset.deal;
    notify();
    return;
  }

  if (action === 'clear-search') {
    state.filters.query = '';
    notify();
    return;
  }

  if (action === 'reset-filters') {
    state.filters = {
      serverId: 'all',
      category: 'all',
      dealType: 'all',
      query: '',
      minPrice: '',
      maxPrice: '',
      vcOnly: false,
      verifiedOnly: false,
      smartTags: [],
      sort: 'newest',
    };
    notify();
    showToast('Фильтры сброшены');
    return;
  }

  if (action === 'save-search') {
    const label = state.filters.query
      ? `Поиск «${state.filters.query}»`
      : 'Подписка на текущие фильтры';
    saveCurrentSearch(label);
    showToast('Поиск сохранён! Уведомления включены.', 'success');
    return;
  }

  if (action === 'apply-saved-search') {
    applySavedSearch(target.dataset.id);
    showToast('Фильтры применены');
    return;
  }

  if (action === 'delete-saved-search') {
    deleteSavedSearch(target.dataset.id);
    showToast('Поиск удалён');
    return;
  }

  if (action === 'open-listing') {
    const item = state.listings.find((l) => l.id === target.dataset.id);
    if (item) {
      item.views += 1;
      openModal({ type: 'listing', id: item.id });
    }
    return;
  }

  if (action === 'open-seller') {
    openModal({ type: 'seller', id: target.dataset.id });
    return;
  }

  if (action === 'open-post-modal') {
    if (!state.user) {
      openModal({ type: 'auth' });
      startTelegramAuthSession();
      showToast('Войдите в аккаунт, чтобы подать объявление');
      return;
    }
    pendingPostImages = [];
    openModal({ type: 'post' });
    return;
  }

  if (action === 'open-auth-modal') {
    openModal({ type: 'auth' });
    startTelegramAuthSession();
    return;
  }

  if (action === 'refresh-auth-code') {
    startTelegramAuthSession();
    showToast('Сгенерирован новый код входа');
    return;
  }

  if (action === 'copy-auth-code') {
    const code = target.dataset.code;
    if (code && navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code).catch(() => {});
    }
    showToast(`Код ${code} скопирован! Отправьте его боту в Telegram.`, 'success');
    return;
  }

  if (action === 'pick-profile-avatar') {
    document.getElementById('prof-avatar-file')?.click();
    return;
  }

  if (action === 'remove-profile-avatar') {
    updateUserProfile({ avatar: '' });
    showToast('Аватар удалён');
    return;
  }

  if (action === 'pick-post-images') {
    document.getElementById('post-image-file')?.click();
    return;
  }

  if (action === 'remove-post-thumb') {
    const idx = Number(target.dataset.index);
    if (!Number.isNaN(idx)) {
      pendingPostImages.splice(idx, 1);
      renderPostThumbs();
    }
    return;
  }

  if (action === 'select-detail-photo') {
    const src = target.dataset.src;
    const mainBox = document.getElementById('detail-main-media');
    if (mainBox && src) {
      mainBox.innerHTML = `<img src="${src}" alt="Фото лота" class="listing-photo" />`;
    }
    document.querySelectorAll('.detail-thumb-btn').forEach((b) => b.classList.remove('active'));
    target.classList.add('active');
    return;
  }

  if (action === 'close-modal') {
    e.stopPropagation();
    closeModal();
    return;
  }

  if (action === 'start-chat') {
    closeModal();
    openOrCreateChat(target.dataset.id);
    return;
  }

  if (action === 'select-chat') {
    const chat = state.chats.find((c) => c.id === target.dataset.id);
    if (chat) {
      chat.unread = 0;
      state.activeChatId = chat.id;
      notify();
    }
    return;
  }

  if (action === 'quick-msg') {
    if (state.activeChatId) {
      sendChatMessage(state.activeChatId, target.dataset.text);
    }
    return;
  }

  if (action === 'select-analytics') {
    state.selectedAnalyticsId = target.dataset.id;
    notify();
    return;
  }

  if (action === 'bump-listing') {
    bumpListing(target.dataset.id);
    showToast('Объявление поднято в VIP-топ!', 'success');
    return;
  }

  if (action === 'delete-listing') {
    deleteListing(target.dataset.id);
    closeModal();
    showToast('Объявление снято с публикации');
    return;
  }

  if (action === 'logout') {
    logoutUser();
    showToast('Вы вышли из аккаунта');
    return;
  }

  if (action === 'topup-wallet') {
    const amount = Number(target.dataset.amount) || 500;
    const res = topUpWallet(amount);
    if (res.needAuth) {
      openModal({ type: 'auth' });
      startTelegramAuthSession();
      showToast(res.error);
      return;
    }
    if (res.ok) showToast(`Баланс пополнен на +${amount} ₽`, 'success');
    return;
  }

  if (action === 'open-payment-modal') {
    openPaymentFlow(target.dataset.purpose || 'topup', Number(target.dataset.amount) || 500);
    return;
  }

  if (action === 'set-pay-amount') {
    if (paymentCtx) {
      paymentCtx.amountRub = Number(target.dataset.amount) || 500;
      renderModal();
    }
    return;
  }

  if (action === 'select-pay-provider') {
    if (paymentCtx) {
      paymentCtx.provider = target.dataset.provider;
      renderModal();
    }
    return;
  }

  if (action === 'confirm-sandbox-pay') {
    const payId = target.dataset.id;
    (async () => {
      try {
        const res = await fetch('/api/payments/confirm-sandbox', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: payId }),
        });
        if (res.ok) {
          const data = await res.json();
          paymentCtx.activePayment = data.payment;
          stopPaymentPolling();
          applyServerWalletSync(data.wallet, data.payment);
          renderModal();
          showToast(`Оплата ${data.payment.amount_rub} ₽ подтверждена!`, 'success');
          return;
        }
      } catch {
        // Offline static fallback
      }
      if (paymentCtx?.activePayment) {
        paymentCtx.activePayment.status = 'paid';
        topUpWallet(paymentCtx.activePayment.amount_rub);
        renderModal();
        showToast(`Оплата ${paymentCtx.activePayment.amount_rub} ₽ подтверждена!`, 'success');
      }
    })();
    return;
  }

  if (action === 'check-payment-now') {
    const payId = target.dataset.id;
    fetch(`/api/payments/status?id=${encodeURIComponent(payId)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!data?.payment) return;
        paymentCtx.activePayment = data.payment;
        if (data.payment.status === 'paid') {
          stopPaymentPolling();
          applyServerWalletSync(data.wallet, data.payment);
          showToast('Оплата подтверждена!', 'success');
        } else {
          showToast('Оплата ещё не поступила');
        }
        renderModal();
      })
      .catch(() => showToast('Не удалось проверить статус'));
    return;
  }

  if (action === 'buy-vip') {
    const res = purchaseVipPlan(target.dataset.tier);
    if (res.needAuth) {
      openModal({ type: 'auth' });
      startTelegramAuthSession();
      showToast(res.error);
      return;
    }
    if (res.ok) {
      showToast(`Тариф ${res.plan.name} активирован для аккаунта ${state.user.nick}!`, 'success');
    } else {
      // Insufficient balance -> open checkout modal directly for this VIP plan!
      const tierPrices = { vip: 199, vip_pro: 449, vip_plus: 899 };
      openPaymentFlow(target.dataset.tier, tierPrices[target.dataset.tier] || 449);
      showToast('Недостаточно на балансе — оплатите тариф напрямую');
    }
    return;
  }

  if (action === 'quick-boost') {
    const res = applyBoostToListing(target.dataset.id, target.dataset.boost);
    if (res.needAuth) {
      openModal({ type: 'auth' });
      startTelegramAuthSession();
      showToast(res.error);
      return;
    }
    if (res.ok) {
      showToast(`Услуга «${res.boost.name}» активирована (-${res.finalPrice} ₽)`, 'success');
    } else {
      showToast(res.error);
    }
    return;
  }

  if (action === 'trigger-autosend') {
    const res = triggerAutoSendNow(target.dataset.id);
    if (res.ok) {
      showToast(`Лот отправлен в ${res.count} канал(а)!`, 'success');
    } else {
      showToast(res.error);
    }
    return;
  }

  if (action === 'copy-vr') {
    const lot = state.listings.find((l) => l.id === target.dataset.id);
    if (lot) {
      const text = buildVrAdText(lot);
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).catch(() => {});
      }
      showToast('Строка для /vr скопирована в буфер обмена!', 'success');
    }
    return;
  }
});

// ==================== INPUT & CHANGE HANDLERS ====================
document.addEventListener('input', (e) => {
  const id = e.target.id;
  if (id === 'global-search-input') {
    state.filters.query = e.target.value;
    if (state.view !== 'catalog') state.view = 'catalog';
    notify();
  } else if (id === 'analytics-search-input') {
    state.analyticsQuery = e.target.value;
    notify();
  } else if (id === 'filter-min-price') {
    state.filters.minPrice = e.target.value;
    notify();
  } else if (id === 'filter-max-price') {
    state.filters.maxPrice = e.target.value;
    notify();
  } else if (id === 'vc-rate-input') {
    const val = Number(e.target.value);
    if (val >= 50 && val <= 300) {
      state.vcRate = val;
      state.calc.rate = val;
      notify();
    }
  } else if (id === 'calc-buy') {
    state.calc.buyPriceVC = Number(e.target.value) || 0;
    notify();
  } else if (id === 'calc-sell') {
    state.calc.sellPriceVC = Number(e.target.value) || 0;
    notify();
  } else if (id === 'arb-buy-sa') {
    state.vcArb.buyPriceSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'arb-sell-sa') {
    state.vcArb.sellPriceSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'arb-buy-rate') {
    state.vcArb.customBuyRate = Number(e.target.value) || 0;
    notify();
  } else if (id === 'arb-sell-rate') {
    state.vcArb.customSellRate = Number(e.target.value) || 0;
    notify();
  } else if (id === 'arb-flight-sa') {
    state.vcArb.flightCostSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'trade-give-cash') {
    state.tradeCalc.giveCashSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'trade-take-cash') {
    state.tradeCalc.takeCashSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'ench-from') {
    state.enchantCalc.fromLvl = Number(e.target.value) || 0;
    notify();
  } else if (id === 'ench-to') {
    state.enchantCalc.toLvl = Number(e.target.value) || 12;
    notify();
  } else if (id === 'ench-stone') {
    state.enchantCalc.stonePriceSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'ench-amulet') {
    state.enchantCalc.amuletPriceSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'ench-base') {
    state.enchantCalc.baseItemPriceSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'ench-ready') {
    state.enchantCalc.readyMarketPriceSA = Number(e.target.value) || 0;
    notify();
  } else if (id === 'post-title') {
    const q = (e.target.value || '').trim().toLowerCase();
    const hintsEl = document.getElementById('post-smart-hints');
    if (hintsEl) {
      if (q.length < 2) {
        hintsEl.innerHTML = '';
      } else {
        const hits = ANALYTICS_ITEMS.filter((i) => i.name.toLowerCase().includes(q)).slice(0, 4);
        hintsEl.innerHTML = hits
          .map(
            (h) =>
              `<button type="button" class="btn btn-secondary btn-sm" style="font-size:11.5px;padding:4px 8px" data-action="apply-post-hint" data-hint-id="${h.id}">✨ ${h.name} (~${Math.round((h.avgVC * (state.vcRate || 105)) / 1e6)}кк SA$)</button>`
          )
          .join('');
      }
    }
    const curVal = Number(document.getElementById('post-price')?.value || 0);
    const curUnit = document.getElementById('post-currency')?.value || 'SA$';
    if (curVal > 0) updatePostPriceVerdict(e.target.value, curVal, curUnit);
  } else if (id === 'post-price') {
    const titleVal = document.getElementById('post-title')?.value || '';
    const curUnit = document.getElementById('post-currency')?.value || 'SA$';
    updatePostPriceVerdict(titleVal, Number(e.target.value) || 0, curUnit);
  } else if (id === 'pay-amount-input') {
    if (paymentCtx) paymentCtx.amountRub = Number(e.target.value) || 0;
  } else if (id === 'calc-rate') {
    state.calc.rate = Number(e.target.value) || 105;
    notify();
  }
});

document.addEventListener('change', (e) => {
  const id = e.target.id;
  if (id === 'global-server-select') {
    state.filters.serverId = e.target.value;
    if (state.view !== 'catalog') state.view = 'catalog';
    notify();
  } else if (id === 'analytics-cat-select') {
    state.analyticsCategory = e.target.value;
    notify();
  } else if (id === 'catalog-sort-select') {
    state.filters.sort = e.target.value;
    notify();
  } else if (id === 'filter-vc-only') {
    state.filters.vcOnly = e.target.checked;
    notify();
  } else if (id === 'filter-verified-only') {
    state.filters.verifiedOnly = e.target.checked;
    notify();
  } else if (id === 'arb-buy-srv') {
    state.vcArb.buyServerId = e.target.value;
    state.vcArb.customBuyRate = 0;
    notify();
  } else if (id === 'arb-sell-srv') {
    state.vcArb.sellServerId = e.target.value;
    state.vcArb.customSellRate = 0;
    notify();
  } else if (id === 'ench-addvip') {
    state.enchantCalc.addVip = e.target.checked;
    notify();
  } else if (id === 'pricemap-item-select') {
    state.priceMapItemId = e.target.value;
    notify();
  } else if (id === 'arb-comm') {
    state.vcArb.commPct = Number(e.target.value) || 2;
    notify();
  } else if (e.target.classList.contains('set90-item-select')) {
    const slot = e.target.dataset.slot;
    state.set90[slot] = { ...(state.set90[slot] || {}), itemId: e.target.value };
    notify();
  } else if (e.target.classList.contains('set90-upg-select')) {
    const slot = e.target.dataset.slot;
    state.set90[slot] = { ...(state.set90[slot] || {}), upgrade: Number(e.target.value) };
    notify();
  } else if (e.target.classList.contains('set90-patch-select')) {
    const slot = e.target.dataset.slot;
    state.set90[slot] = { ...(state.set90[slot] || {}), patch: e.target.value };
    notify();
  } else if (id === 'calc-comm') {
    state.calc.commissionPct = Number(e.target.value);
    notify();
  } else if (id === 'autosend-enabled-toggle') {
    state.autoSend.enabled = e.target.checked;
    notify();
    showToast(state.autoSend.enabled ? 'Автоотправка лотов запущена' : 'Автоотправка поставлена на паузу', state.autoSend.enabled ? 'success' : 'default');
  } else if (id === 'autosend-listing-select') {
    state.autoSend.listingId = e.target.value;
    notify();
  } else if (id === 'autosend-interval-select') {
    state.autoSend.intervalMin = Number(e.target.value) || 60;
    notify();
  } else if (e.target.classList.contains('autosend-channel-cb')) {
    const val = e.target.value;
    const set = new Set(state.autoSend.channels);
    if (e.target.checked) set.add(val);
    else set.delete(val);
    state.autoSend.channels = Array.from(set);
    notify();
  } else if (id === 'prof-avatar-file') {
    const file = e.target.files?.[0];
    if (file) {
      if (!file.type.startsWith('image/') || file.size > 4 * 1024 * 1024) {
        showToast('Нужно изображение PNG/JPG/WebP до 4 МБ');
      } else {
        const reader = new FileReader();
        reader.onload = async () => {
          let finalUrl = reader.result;
          try {
            const res = await fetch('/api/upload', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ dataUrl: finalUrl }),
            });
            if (res.ok) {
              const j = await res.json();
              if (j.url) finalUrl = j.url;
            }
          } catch {
            // Fallback to inline dataUrl
          }
          updateUserProfile({ avatar: finalUrl });
          showToast('Аватар профиля обновлён', 'success');
        };
        reader.readAsDataURL(file);
      }
    }
    e.target.value = '';
  } else if (id === 'post-image-file') {
    const files = Array.from(e.target.files || []);
    if (files.length) handleListingImageFiles(files);
    e.target.value = '';
  }
});

// ==================== IMAGE UPLOAD HANDLER (MULTI-PHOTO) ====================
function renderPostThumbs() {
  const grid = document.getElementById('post-thumbs-grid');
  if (!grid) return;
  if (!pendingPostImages.length) {
    grid.classList.add('hidden');
    grid.innerHTML = '';
    return;
  }
  grid.classList.remove('hidden');
  grid.innerHTML = pendingPostImages
    .map(
      (url, i) => `
      <div class="upload-thumb">
        <img src="${url}" alt="Фото ${i + 1}" />
        <button type="button" class="upload-thumb-del" data-action="remove-post-thumb" data-index="${i}" title="Удалить">×</button>
      </div>`
    )
    .join('');
}

async function handleListingImageFiles(files) {
  const remaining = Math.max(0, 5 - pendingPostImages.length);
  if (!remaining) {
    showToast('Максимум 5 изображений на один лот');
    return;
  }
  const batch = files.slice(0, remaining);
  for (const file of batch) {
    if (!file.type.startsWith('image/')) {
      showToast('Нужен файл изображения (PNG, JPG, WebP)');
      continue;
    }
    if (file.size > 6 * 1024 * 1024) {
      showToast(`Файл ${file.name} больше 6 МБ`);
      continue;
    }
    const dataUrl = await new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.readAsDataURL(file);
    });
    let finalUrl = dataUrl;
    try {
      const res = await fetch('/api/upload', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dataUrl }),
      });
      if (res.ok) {
        const json = await res.json();
        if (json.url) finalUrl = json.url;
      }
    } catch {
      // Fallback to inline data URL
    }
    pendingPostImages.push(finalUrl);
  }
  renderPostThumbs();
  showToast('Фото загружено', 'success');
}

document.addEventListener('click', (e) => {
  const dz = e.target.closest('#post-upload-dropzone');
  if (dz) {
    document.getElementById('post-image-file')?.click();
  }
});

document.addEventListener('dragover', (e) => {
  const dz = e.target.closest('#post-upload-dropzone');
  if (dz) {
    e.preventDefault();
    dz.classList.add('dragover');
  }
});

document.addEventListener('dragleave', (e) => {
  const dz = e.target.closest('#post-upload-dropzone');
  if (dz) dz.classList.remove('dragover');
});

document.addEventListener('drop', (e) => {
  const dz = e.target.closest('#post-upload-dropzone');
  if (dz) {
    e.preventDefault();
    dz.classList.remove('dragover');
    const files = Array.from(e.dataTransfer?.files || []);
    if (files.length) handleListingImageFiles(files);
  }
});

// ==================== FORM SUBMISSIONS ====================
document.addEventListener('submit', async (e) => {
  const form = e.target;

  if (form.id === 'portfolio-add-form') {
    e.preventDefault();
    if (!state.user?.tgId) {
      openModal({ type: 'auth' });
      return;
    }
    const itemName = (document.getElementById('pf-item-name')?.value || '').trim();
    const buySA = Number(document.getElementById('pf-buy-sa')?.value || 0);
    const sellSA = Number(document.getElementById('pf-sell-sa')?.value || 0);
    const commPct = Number(document.getElementById('pf-comm')?.value || 2);
    if (!itemName || buySA <= 0 || sellSA <= 0) {
      showToast('Заполните предмет, цену покупки и продажи');
      return;
    }
    try {
      const r = await fetch('/api/portfolio', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          tgId: state.user.tgId,
          itemName,
          buySA,
          sellSA,
          commPct,
          serverId: state.user.serverId || 'vc',
        }),
      });
      const d = await r.json();
      if (r.ok && d.ok) {
        showToast('💼 Сделка добавлена в портфель перекупа!', 'success');
        loadPortfolio();
      } else {
        showToast(d.error || 'Ошибка сохранения');
      }
    } catch {
      showToast('Ошибка сети');
    }
    return;
  }

  if (form.id === 'offer-price-form') {
    e.preventDefault();
    if (!state.user) {
      openModal({ type: 'auth' });
      return;
    }
    const listingId = form.dataset.listingId;
    const item = state.listings.find((l) => l.id === listingId);
    const offeredPrice = Number(document.getElementById('offer-price-input')?.value || 0);
    const comment = (document.getElementById('offer-comment-input')?.value || '').trim();
    if (!item || offeredPrice <= 0) {
      showToast('Укажите корректную цену');
      return;
    }
    try {
      const r = await fetch('/api/offers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          listingId: item.id,
          listingTitle: item.title,
          sellerTgId: item.sellerTgId || item.sellerId || '',
          sellerNick: item.sellerNick || 'Продавец',
          buyerTgId: state.user.tgId || state.user.id,
          buyerNick: state.user.nick,
          buyerTg: state.user.tg || '',
          offeredPrice,
          currency: 'SA$',
          comment,
        }),
      });
      const d = await r.json();
      if (r.ok && d.ok) {
        closeModal();
        showToast('🤝 Предложение отправлено продавцу в Telegram!', 'success');
        loadUserOffers();
      } else {
        showToast(d.error || 'Не удалось отправить предложение');
      }
    } catch {
      showToast('Ошибка сети');
    }
    return;
  }

  if (form.id === 'verify-seller-form') {
    e.preventDefault();
    if (!state.user?.tgId) return;
    const fileInp = document.getElementById('verify-proof-file');
    if (!fileInp?.files?.[0]) {
      showToast('Прикрепите скриншот /stats + /time');
      return;
    }
    try {
      showToast('Загружаем скриншот верификации...');
      const proofUrl = await uploadSingleFile(fileInp.files[0]);
      const r = await fetch('/api/seller/verify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          tgId: state.user.tgId,
          nick: state.user.nick,
          proofUrl,
        }),
      });
      const d = await r.json();
      if (r.ok && d.ok) {
        state.sellerProfile.verify_status = 'pending';
        notify();
        showToast('🛡️ Заявка на верификацию отправлена модератору!', 'success');
      } else {
        showToast(d.error || 'Ошибка отправки заявки');
      }
    } catch (err) {
      showToast(err.message || 'Не удалось загрузить файл');
    }
    return;
  }

  if (form.id === 'chat-send-form') {
    e.preventDefault();
    const input = document.getElementById('chat-input');
    if (input && input.value.trim()) {
      sendChatMessage(form.dataset.chatId, input.value);
      input.value = '';
    }
    return;
  }

  if (form.id === 'post-listing-form') {
    e.preventDefault();
    const title = document.getElementById('post-title').value;
    const category = document.getElementById('post-category').value;
    const dealType = document.getElementById('post-deal').value;
    const serverId = document.getElementById('post-server').value;
    const price = Number(document.getElementById('post-price').value);
    const currency = document.getElementById('post-currency').value;
    const spec1 = document.getElementById('post-spec1').value.trim();
    const tagsRaw = document.getElementById('post-tags').value;
    const description = document.getElementById('post-desc').value;
    const vcAvailable = document.getElementById('post-vc').checked;
    const publishToChannel = document.getElementById('post-to-channel')?.checked || false;
    const vip = document.getElementById('post-vip').checked;
    const dailyIncomeSA = Number(document.getElementById('post-daily-income')?.value) || 0;
    const images = [...pendingPostImages];
    const image = images[0] || '';

    const tags = tagsRaw
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);

    const themes = ['crimson', 'gold', 'emerald', 'violet', 'cyan', 'amber'];
    const artTheme = themes[Math.floor(Math.random() * themes.length)];

    const newLot = addListing({
      title,
      category,
      dealType,
      serverId,
      price,
      currency,
      vcAvailable,
      vip,
      dailyIncomeSA,
      image,
      images,
      artTheme,
      specs: spec1 ? { 'Параметры': spec1, 'Передача': vcAvailable ? 'Сервер / Vice City' : 'На сервере' } : { 'Передача': vcAvailable ? 'Сервер / Vice City' : 'На сервере' },
      tags: tags.length ? tags : [vcAvailable ? 'Vice City' : 'Торг'],
      description,
    });

    if (newLot) {
      fetch('/api/listings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...newLot,
          sellerTgId: state.user?.tgId || state.user?.tg || 'guest',
          sellerNick: state.user?.nick || 'Player',
          sellerTg: state.user?.tg || '',
          publishToChannel,
        }),
      })
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          if (d?.channelPublished) {
            showToast('Лот также опубликован в @arizona_rp_market_news!', 'success');
          }
        })
        .catch(() => {});
    }

    closeModal();
    state.view = 'catalog';
    notify();
    showToast(dealType === 'buy' ? 'Заявка на скупку размещена!' : 'Объявление опубликовано!', 'success');
    return;
  }

  if (form.id === 'payment-create-form') {
    e.preventDefault();
    if (!paymentCtx || !state.user) return;
    const amountEl = document.getElementById('pay-amount-input');
    const amountRub = amountEl ? Number(amountEl.value) : Number(paymentCtx.amountRub);
    if (amountRub < 50) {
      showToast('Минимальная сумма оплаты — 50 ₽');
      return;
    }
    paymentCtx.amountRub = amountRub;
    (async () => {
      try {
        const res = await fetch('/api/payments/create', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            userTgId: state.user.tgId || state.user.tg,
            userNick: state.user.nick,
            amountRub,
            provider: paymentCtx.provider,
            purpose: paymentCtx.purpose,
          }),
        });
        const data = await res.json();
        if (!res.ok) {
          showToast(data.error || 'Ошибка создания платежа');
          return;
        }
        paymentCtx.activePayment = data.payment;
        renderModal();
        startPaymentPolling(data.payment.id);
      } catch {
        // Static-host fallback
        paymentCtx.activePayment = {
          id: 'PAY-' + Math.floor(100000 + Math.random() * 900000),
          amount_rub: amountRub,
          provider: 'sandbox',
          purpose: paymentCtx.purpose,
          status: 'pending',
        };
        renderModal();
      }
    })();
    return;
  }

  if (form.id === 'profile-settings-form') {
    e.preventDefault();
    const discordVal = document.getElementById('prof-discord')?.value || '';
    updateUserProfile({
      nick: document.getElementById('prof-nick').value,
      serverId: document.getElementById('prof-server').value,
      defaultCurrency: document.getElementById('prof-currency')?.value,
      discord: discordVal,
      vk: document.getElementById('prof-vk')?.value || '',
      bio: document.getElementById('prof-bio').value,
      showTg: document.getElementById('prof-show-tg')?.checked ?? true,
      defaultVc: document.getElementById('prof-default-vc')?.checked ?? true,
      notifyChats: document.getElementById('prof-notify-chats')?.checked ?? true,
      notifySearches: document.getElementById('prof-notify-searches')?.checked ?? true,
    });
    if (state.user?.tgId && discordVal.trim()) {
      fetch('/api/discord/link', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          tgId: state.user.tgId,
          discordHandle: discordVal.trim(),
          vipTier: state.subscription?.tier || '',
        }),
      })
        .then((r) => r.json())
        .then((d) => {
          if (d?.synced) showToast(d.message, 'success');
        })
        .catch(() => {});
    }
    showToast('Настройки профиля сохранены', 'success');
    return;
  }

  if (form.id === 'seller-review-form') {
    e.preventDefault();
    const rating = document.getElementById('review-rating').value;
    const text = document.getElementById('review-text').value;
    addSellerReview(form.dataset.sellerId, rating, text);
    showToast('Отзыв опубликован', 'success');
    return;
  }

  if (form.id === 'sniper-alert-form') {
    e.preventDefault();
    if (!state.user?.tgId) {
      showToast('Войдите через Telegram для Снайпера');
      return;
    }
    const fd = new FormData(form);
    fetch('/api/alerts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tgId: state.user.tgId,
        query: fd.get('query'),
        serverId: fd.get('serverId'),
        maxPrice: Number(fd.get('maxPrice') || 0),
        currency: fd.get('currency') || 'SA$',
      }),
    })
      .then((r) => r.json().then((d) => ({ ok: r.ok, d })))
      .then(({ ok, d }) => {
        if (!ok) {
          showToast(d.error || 'Не удалось создать фильтр');
          return;
        }
        form.reset();
        showToast('Снайпер включён! Пришлём уведомление в Telegram', 'success');
        loadSniperAlerts();
      })
      .catch(() => showToast('Ошибка сети'));
    return;
  }

  if (form.id === 'create-auction-form') {
    e.preventDefault();
    if (!state.user) return;
    const fd = new FormData(form);
    fetch('/api/auctions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: fd.get('title'),
        serverId: fd.get('serverId'),
        category: fd.get('category'),
        startPrice: Number(fd.get('startPrice') || 0),
        stepPrice: Number(fd.get('stepPrice') || 1000000),
        buyoutPrice: Number(fd.get('buyoutPrice') || 0),
        durationHours: Number(fd.get('durationHours') || 24),
        image: fd.get('image') || '',
        description: fd.get('description') || '',
        sellerTgId: state.user.tgId || state.user.id,
        sellerNick: state.user.nick,
        sellerTg: state.user.tg || '',
      }),
    })
      .then((r) => r.json().then((d) => ({ ok: r.ok, d })))
      .then(({ ok, d }) => {
        if (!ok) {
          showToast(d.error || 'Не удалось создать аукцион');
          return;
        }
        closeModal();
        showToast('Аукцион запущен!', 'success');
        loadAuctions();
      })
      .catch(() => showToast('Ошибка сети'));
    return;
  }

  if (form.id === 'auction-bid-form') {
    e.preventDefault();
    if (!state.user) {
      openModal({ type: 'auth' });
      startTelegramAuthSession();
      showToast('Войдите через Telegram, чтобы делать ставки');
      return;
    }
    const fd = new FormData(form);
    fetch('/api/auctions/bid', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        auctionId: form.dataset.auctionId,
        bidderTgId: state.user.tgId || state.user.id,
        bidderNick: state.user.nick,
        amount: Number(fd.get('amount') || 0),
      }),
    })
      .then((r) => r.json().then((d) => ({ ok: r.ok, d })))
      .then(({ ok, d }) => {
        if (!ok) {
          showToast(d.error || 'Ставка не принята');
          return;
        }
        showToast(d.message || 'Ставка принята!', 'success');
        loadAuctions().then(() => {
          if (currentModal?.type === 'auction-bid') renderModal();
        });
      })
      .catch(() => showToast('Ошибка сети'));
    return;
  }

  if (form.id === 'antiscam-search-form') {
    e.preventDefault();
    const q = new FormData(form).get('q')?.toString().trim() || '';
    if (!q) return;
    state.antiscamQuery = q;
    fetch(`/api/antiscam/check?q=${encodeURIComponent(q)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        state.antiscamResult = d;
        notify();
      })
      .catch(() => showToast('Ошибка проверки'));
    return;
  }

  if (form.id === 'scam-report-form') {
    e.preventDefault();
    const fd = new FormData(form);
    fetch('/api/antiscam/report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        targetNick: fd.get('targetNick'),
        targetTg: fd.get('targetTg'),
        serverId: fd.get('serverId'),
        reason: fd.get('reason'),
        proofUrl: fd.get('proofUrl'),
        reporterTgId: state.user?.tgId || '',
        reporterNick: state.user?.nick || 'Аноним',
      }),
    })
      .then((r) => r.json().then((d) => ({ ok: r.ok, d })))
      .then(({ ok, d }) => {
        if (!ok) {
          showToast(d.error || 'Ошибка отправки жалобы');
          return;
        }
        closeModal();
        showToast('Жалоба добавлена в Анти-Скам базу', 'success');
        loadAntiscamRecent();
      })
      .catch(() => showToast('Ошибка сети'));
    return;
  }
});

// Live handlers for Economy Calc, Auction server filter, and file uploads
document.addEventListener('change', async (e) => {
  const el = e.target;
  if (el.dataset?.ecoField) {
    const key = el.dataset.ecoField;
    state.economyCalc[key] = el.type === 'number' ? Number(el.value) || 0 : el.value;
    notify();
    return;
  }
  if (el.dataset?.ecoCheck) {
    state.economyCalc[el.dataset.ecoCheck] = el.checked;
    notify();
    return;
  }
  if (el.dataset?.action === 'auction-server-filter') {
    state.auctionServerFilter = el.value;
    loadAuctions();
    return;
  }
  if (el.id === 'auction-image-input' && el.files?.[0]) {
    try {
      showToast('Загружаем фото...');
      const url = await uploadSingleFile(el.files[0]);
      const hid = document.getElementById('auction-image-url');
      if (hid) hid.value = url;
      showToast('Фото загружено!', 'success');
    } catch (err) {
      showToast(err.message || 'Не удалось загрузить фото');
    }
    return;
  }
  if (el.id === 'scam-proof-file' && el.files?.[0]) {
    try {
      showToast('Загружаем скриншот...');
      const url = await uploadSingleFile(el.files[0]);
      const inp = document.getElementById('scam-proof-url');
      if (inp) inp.value = url;
      showToast('Скриншот загружен!', 'success');
    } catch (err) {
      showToast(err.message || 'Не удалось загрузить файл');
    }
  }
});

// ==================== KEYBOARD SHORTCUTS ====================
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && currentModal) {
    closeModal();
  }
  if (e.key === '/' && document.activeElement.tagName !== 'INPUT' && document.activeElement.tagName !== 'TEXTAREA') {
    e.preventDefault();
    const search = document.getElementById('global-search-input');
    if (search) search.focus();
  }
});

// Subscribe & Initial Render + Sync shared server listings
subscribe(renderApp);
renderApp();

fetch('/api/listings')
  .then((r) => (r.ok ? r.json() : null))
  .then((d) => {
    if (d?.listings) mergeServerListings(d.listings);
  })
  .catch(() => {});

loadAuctions();
loadServersMonitor();
if (state.user?.tgId) {
  loadSniperAlerts();
  loadUserOffers();
  loadReferralAndSellerProfile();
}

// Deep link support for public shop (?shop=Nick_Name) and referrals (?ref=TG_ID)
const initialParams = new URLSearchParams(window.location.search);
if (initialParams.get('ref')) {
  localStorage.setItem('arz_ref', initialParams.get('ref'));
}
if (initialParams.get('shop')) {
  openShopByNick(initialParams.get('shop'));
}

// Live 1s countdown ticker for active auctions
setInterval(() => {
  if (state.view !== 'auctions') return;
  const now = Math.floor(Date.now() / 1000);
  document.querySelectorAll('[data-auction-timer]').forEach((el) => {
    const endsAt = Number(el.dataset.auctionTimer || 0);
    const diff = Math.max(0, endsAt - now);
    if (diff <= 0) {
      el.textContent = 'Завершён';
      el.classList.remove('live');
      return;
    }
    const h = Math.floor(diff / 3600);
    const m = Math.floor((diff % 3600) / 60);
    const s = diff % 60;
    el.textContent = `⏱ ${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  });
}, 1000);
