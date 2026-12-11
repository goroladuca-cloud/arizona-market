// Reactive State Store & Utilities for Arizona Market
import {
  SERVERS,
  CATEGORIES,
  DEAL_TYPES,
  INITIAL_LISTINGS,
  INITIAL_SELLERS,
  INITIAL_CHATS,
  INITIAL_SAVED_SEARCHES,
  VC_EXCHANGE_RATE,
  VIP_PLANS,
  ONE_TIME_BOOSTS,
  AUTO_SEND_CHANNELS,
} from './data.js';

const STORAGE_KEY = 'arizona_market_v4_state';

function loadSavedState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

const saved = loadSavedState();

export const state = {
  view: 'catalog', // catalog | analytics | vip | chats | favorites | searches | my-listings
  profileTab: 'listings', // listings | vip | settings
  serverMenuOpen: false,
  currency: saved?.currency || 'SA$', // SA$ | VC$
  vcRate: saved?.vcRate || VC_EXCHANGE_RATE,
  user: saved?.user || null, // { id, nick, tg, serverId, verified, rating, deals, bio }
  walletBalance: saved?.walletBalance ?? 0, // Real RUB balance synced with server wallet
  walletHistory: saved?.walletHistory || [],
  subscription: saved?.subscription || null, // { tier: 'vip'|'vip_pro'|'vip_plus', activeUntil: string }
  autoSend: saved?.autoSend || {
    enabled: false,
    intervalMin: 60,
    channels: ['tg_server', 'tg_vc'],
    listingId: '',
    logs: [],
  },
  sellers: saved?.sellers || structuredClone(INITIAL_SELLERS),
  listings: saved?.listings || structuredClone(INITIAL_LISTINGS),
  favorites: saved?.favorites || [],
  savedSearches: saved?.savedSearches || structuredClone(INITIAL_SAVED_SEARCHES),
  chats: saved?.chats || structuredClone(INITIAL_CHATS),
  activeChatId: saved?.chats?.[0]?.id || null,
  selectedAnalyticsId: 'an-1',
  analyticsTab: 'prices', // prices | set90 | vc_arb
  analyticsQuery: '',
  analyticsCategory: 'all',
  compareIds: [],
  set90: {
    head: { itemId: 'nimb', upgrade: 16, patch: 'def3' },
    face: { itemId: 'netrunner', upgrade: 16, patch: 'def3' },
    hand: { itemId: 'gauntlet', upgrade: 16, patch: 'def3' },
    chest: { itemId: 'chain_mah', upgrade: 16, patch: 'def3' },
    shoulder: { itemId: 'mag_shar', upgrade: 16, patch: 'def3' },
    back: { itemId: 'rus_axe', upgrade: 16, patch: 'dmg3' },
    skin: { itemId: 'hikka', upgrade: 12, patch: 'none' },
    armor: { itemId: 'cult_armor', upgrade: 12, patch: 'none' },
  },
  vcArb: {
    buyServerId: '33',
    sellServerId: '02',
    buyPriceSA: 1200000000,
    sellPriceSA: 1550000000,
    commPct: 2,
    customBuyRate: 0,
    customSellRate: 0,
    flightCostSA: 300000,
  },
  serversMonitor: {
    servers: [],
    totalOnline: 0,
    serversOnline: 34,
    x4Payday: false,
    x4Donate: false,
    source: '',
  },
  offers: {
    incoming: [],
    outgoing: [],
  },
  referralStats: {
    code: '',
    invited: 0,
    rewarded: 0,
    earned_rub: 0,
    siteLink: '',
    botLink: '',
  },
  sellerProfile: {
    verified: false,
    deals_count: 0,
    elite: false,
    verify_status: 'none',
    next_elite_target: 100,
  },
  leaders: [],
  tradeCalc: {
    give: ['mag_shar'],
    take: ['super_kirka'],
    giveCashSA: 0,
    takeCashSA: 0,
  },
  portfolio: {
    trades: [],
    totalProfitSA: 0,
    totalBuySA: 0,
    roi: 0,
  },
  enchantCalc: {
    fromLvl: 0,
    toLvl: 12,
    addVip: true,
    stonePriceSA: 85000,
    amuletPriceSA: 1200000,
    baseItemPriceSA: 450000000,
    readyMarketPriceSA: 620000000,
  },
  priceMapItemId: 'mag_shar',
  economyCalc: {
    gpuType: 'btc',
    gpuCount: 20,
    gpuLevel: 7,
    gpuPriceSA: 45000000,
    btcRateSA: 62000,
    ascRateSA: 55000,
    depAmountSA: 200000000,
    depVip: 'add_prem',
    depFam: true,
    azAmount: 10000,
    azRateSA: 18000,
  },
  auctions: [],
  auctionServerFilter: 'all',
  sniperAlerts: [],
  antiscamQuery: '',
  antiscamResult: null,
  antiscamRecent: [],
  shopNick: '',
  shopData: null,
  pwaPromptReady: false,
  filters: {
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
  },
  // Reseller calculator state
  calc: {
    buyPriceVC: 15000000,
    sellPriceVC: 16500000,
    commissionPct: 2, // 2% ADD VIP or 4% standard
    rate: VC_EXCHANGE_RATE,
  },
};

const listeners = new Set();

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function persistState() {
  try {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        currency: state.currency,
        vcRate: state.vcRate,
        user: state.user,
        walletBalance: state.walletBalance,
        walletHistory: state.walletHistory,
        subscription: state.subscription,
        autoSend: state.autoSend,
        sellers: state.sellers,
        listings: state.listings,
        favorites: state.favorites,
        savedSearches: state.savedSearches,
        chats: state.chats,
      })
    );
  } catch {
    // Ignore storage quota issues
  }
}

export function notify() {
  persistState();
  listeners.forEach((fn) => fn(state));
}

// --- Formatters & Lookups ---

export function getServerById(id) {
  return SERVERS.find((s) => s.id === id) || SERVERS[0];
}

export function getCategoryById(id) {
  return CATEGORIES.find((c) => c.id === id) || CATEGORIES[0];
}

export function getDealTypeLabel(id) {
  return DEAL_TYPES.find((d) => d.id === id)?.name || 'Продажа';
}

export function getSeller(sellerId) {
  if (state.user && state.user.id === sellerId) {
    return state.user;
  }
  return state.sellers[sellerId] || {
    id: sellerId,
    nick: 'Player_Arizona',
    tg: '@arizona_player',
    serverId: '01',
    rating: 0,
    deals: 0,
    verified: false,
    online: true,
    joined: '2026',
    bio: 'Игрок Arizona Role Play',
    reviews: [],
  };
}

export function saToVc(sa) {
  return Math.round(sa / state.vcRate);
}

export function vcToSa(vc) {
  return Math.round(vc * state.vcRate);
}

export function formatCompactNumber(num) {
  if (num >= 1_000_000_000) {
    const val = num / 1_000_000_000;
    return `${val % 1 === 0 ? val.toFixed(0) : val.toFixed(2).replace(/\.?0+$/, '')} млрд`;
  }
  if (num >= 1_000_000) {
    const val = num / 1_000_000;
    return `${val % 1 === 0 ? val.toFixed(0) : val.toFixed(1).replace(/\.0$/, '')} млн`;
  }
  if (num >= 1_000) {
    return `${Math.round(num / 1_000)} тыс`;
  }
  return String(num);
}

export function formatExactNumber(num) {
  return new Intl.NumberFormat('ru-RU').format(Math.round(num));
}

export function formatPrice(priceSA, currencyOverride = null, compact = true) {
  const cur = currencyOverride || state.currency;
  const value = cur === 'VC$' ? saToVc(priceSA) : priceSA;
  const formatted = compact ? formatCompactNumber(value) : formatExactNumber(value);
  return `${formatted} ${cur}`;
}

export function getMarketDelta(listing) {
  if (!listing.marketAvgSA || listing.marketAvgSA <= 0) return null;
  const pct = Math.round(((listing.priceSA - listing.marketAvgSA) / listing.marketAvgSA) * 100);
  if (pct <= -4) {
    return { pct, label: `${Math.abs(pct)}% ниже рынка`, tone: 'good' };
  }
  if (pct >= 6) {
    return { pct, label: `+${pct}% выше рынка`, tone: 'high' };
  }
  return { pct, label: 'Рыночная цена', tone: 'neutral' };
}

export function formatTimeAgo(ts) {
  const diffMin = Math.max(1, Math.floor((Date.now() - ts) / 60000));
  if (diffMin < 60) return `${diffMin} мин назад`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr} ч назад`;
  const diffDays = Math.floor(diffHr / 24);
  return `${diffDays} дн назад`;
}

// --- Filtering & Sorting ---

export function getFilteredListings(customFilters = null) {
  const f = customFilters || state.filters;
  const q = (f.query || '').trim().toLowerCase();

  const filtered = state.listings.filter((item) => {
    if (f.serverId && f.serverId !== 'all') {
      if (f.serverId === 'vc') {
        if (item.serverId !== 'vc' && !item.vcAvailable) return false;
      } else if (item.serverId !== f.serverId) {
        return false;
      }
    }
    if (f.vcOnly && !item.vcAvailable && item.serverId !== 'vc') return false;
    if (f.category && f.category !== 'all' && item.category !== f.category) return false;
    if (f.dealType && f.dealType !== 'all' && item.dealType !== f.dealType) return false;

    if (f.verifiedOnly) {
      const seller = getSeller(item.sellerId);
      if (!seller.verified) return false;
    }

    const displayVal = state.currency === 'VC$' ? saToVc(item.priceSA) : item.priceSA;
    if (f.minPrice !== '' && !Number.isNaN(Number(f.minPrice))) {
      if (displayVal < Number(f.minPrice) * 1_000_000) return false;
    }
    if (f.maxPrice !== '' && !Number.isNaN(Number(f.maxPrice))) {
      if (displayVal > Number(f.maxPrice) * 1_000_000) return false;
    }

    if (f.smartTags && f.smartTags.length) {
      const hay = [
        item.title,
        item.description,
        ...(item.tags || []),
        ...Object.values(item.specs || {}),
      ]
        .join(' ')
        .toLowerCase();
      const matched = f.smartTags.every((t) => hay.includes(t.toLowerCase()));
      if (!matched) return false;
    }

    if (q) {
      const seller = getSeller(item.sellerId);
      const haystack = [
        item.title,
        item.description,
        ...(item.tags || []),
        ...Object.values(item.specs || {}),
        seller.nick,
        getServerById(item.serverId).name,
      ]
        .join(' ')
        .toLowerCase();
      if (!haystack.includes(q)) return false;
    }

    return true;
  });

  // Sort
  const tierWeight = (item) => {
    if (item.vipTier === 'vip_plus') return 3;
    if (item.vipTier === 'vip_pro') return 2;
    if (item.vipTier === 'vip' || item.vip) return 1;
    return 0;
  };

  const sort = f.sort || 'newest';
  filtered.sort((a, b) => {
    if (sort === 'newest') {
      const wa = tierWeight(a);
      const wb = tierWeight(b);
      if (wa !== wb) return wb - wa;
      return b.createdAt - a.createdAt;
    }
    if (sort === 'cheapest') return a.priceSA - b.priceSA;
    if (sort === 'expensive') return b.priceSA - a.priceSA;
    if (sort === 'popular') return b.views - a.views;
    if (sort === 'best_deal') {
      const da = a.marketAvgSA ? (a.priceSA - a.marketAvgSA) / a.marketAvgSA : 0;
      const db = b.marketAvgSA ? (b.priceSA - b.marketAvgSA) / b.marketAvgSA : 0;
      return da - db;
    }
    return 0;
  });

  return filtered;
}

// --- Actions ---

export function toggleFavorite(listingId) {
  const idx = state.favorites.indexOf(listingId);
  if (idx >= 0) {
    state.favorites.splice(idx, 1);
    notify();
    return false;
  } else {
    state.favorites.unshift(listingId);
    notify();
    return true;
  }
}

export function saveCurrentSearch(name) {
  const id = 'ss-' + Date.now();
  const cleanFilters = {
    category: state.filters.category,
    serverId: state.filters.serverId,
    dealType: state.filters.dealType,
    query: state.filters.query,
    vcOnly: state.filters.vcOnly,
  };
  state.savedSearches.unshift({
    id,
    name: name.trim() || 'Новый поиск',
    filters: cleanFilters,
    notifyTg: true,
    createdAt: 'Только что',
  });
  notify();
}

export function deleteSavedSearch(id) {
  state.savedSearches = state.savedSearches.filter((s) => s.id !== id);
  notify();
}

export function applySavedSearch(id) {
  const found = state.savedSearches.find((s) => s.id === id);
  if (!found) return;
  state.filters = {
    ...state.filters,
    serverId: found.filters.serverId || 'all',
    category: found.filters.category || 'all',
    dealType: found.filters.dealType || 'all',
    query: found.filters.query || '',
    vcOnly: Boolean(found.filters.vcOnly),
  };
  state.view = 'catalog';
  notify();
}

export function loginWithTelegram({ nick, tg, serverId, tgId }) {
  const cleanNick = nick.trim() || 'Arizona_Player';
  const cleanTg = tg.trim().startsWith('@') ? tg.trim() : `@${tg.trim() || 'arizona_user'}`;
  const existing = state.sellers['user-me'];
  const userObj = {
    id: 'user-me',
    tgId: tgId ? String(tgId) : existing?.tgId || cleanTg.replace('@', ''),
    nick: cleanNick,
    tg: cleanTg,
    discord: existing?.discord || '',
    vk: existing?.vk || '',
    avatar: existing?.avatar || '',
    serverId: serverId || '07',
    showTg: existing?.showTg ?? true,
    defaultVc: existing?.defaultVc ?? true,
    notifyChats: existing?.notifyChats ?? true,
    notifySearches: existing?.notifySearches ?? true,
    rating: existing?.rating ?? 0,
    deals: existing?.deals ?? 0,
    verified: true,
    online: true,
    joined: existing?.joined || new Date().toLocaleDateString('ru-RU', { month: 'long', year: 'numeric' }),
    bio: existing?.bio || '',
    reviews: existing?.reviews || [],
  };
  state.user = userObj;
  state.sellers[userObj.id] = userObj;
  notify();
}

export function updateUserProfile(patch) {
  if (!state.user) return;
  if (patch.nick && patch.nick.trim()) state.user.nick = patch.nick.trim();
  if (patch.serverId) state.user.serverId = patch.serverId;
  if (typeof patch.bio === 'string') state.user.bio = patch.bio.trim();
  if (typeof patch.discord === 'string') state.user.discord = patch.discord.trim();
  if (typeof patch.vk === 'string') state.user.vk = patch.vk.trim();
  if (typeof patch.avatar === 'string') state.user.avatar = patch.avatar;
  if (typeof patch.showTg === 'boolean') state.user.showTg = patch.showTg;
  if (typeof patch.defaultVc === 'boolean') state.user.defaultVc = patch.defaultVc;
  if (typeof patch.notifyChats === 'boolean') state.user.notifyChats = patch.notifyChats;
  if (typeof patch.notifySearches === 'boolean') state.user.notifySearches = patch.notifySearches;
  if (patch.defaultCurrency === 'SA$' || patch.defaultCurrency === 'VC$') {
    state.currency = patch.defaultCurrency;
  }
  state.sellers[state.user.id] = state.user;
  notify();
}

export function logoutUser() {
  state.user = null;
  notify();
}

export function addListing(payload) {
  if (!state.user) {
    return null;
  }
  const priceSA = payload.currency === 'VC$' ? vcToSa(payload.price) : payload.price;
  const newLot = {
    id: 'lot-' + Date.now(),
    title: payload.title.trim(),
    category: payload.category,
    dealType: payload.dealType,
    serverId: payload.serverId,
    vcAvailable: Boolean(payload.vcAvailable || payload.serverId === 'vc'),
    priceSA,
    marketAvgSA: Math.round(priceSA * 1.05),
    priceUnit: payload.dealType === 'rent' ? '/ час' : '',
    currency: payload.currency,
    sellerId: state.user.id,
    createdAt: Date.now(),
    views: 1,
    vip: Boolean(payload.vip || state.subscription),
    vipTier: state.subscription?.tier || (payload.vip ? 'vip' : null),
    autoSendEnabled: Boolean(payload.autoSendEnabled),
    urgent: Boolean(payload.urgent),
    dailyIncomeSA: Number(payload.dailyIncomeSA) || 0,
    image: payload.images?.[0] || payload.image || '',
    images: Array.isArray(payload.images) ? payload.images : payload.image ? [payload.image] : [],
    artTheme: payload.artTheme || 'crimson',
    specs: payload.specs || {},
    tags: payload.tags || [],
    description: payload.description.trim(),
  };
  state.listings.unshift(newLot);
  notify();
  return newLot;
}

export function mergeServerListings(rows) {
  if (!Array.isArray(rows) || !rows.length) return;
  const existingIds = new Set(state.listings.map((l) => l.id));
  let changed = false;
  rows.forEach((r) => {
    if (existingIds.has(r.id)) return;
    let meta = {};
    try {
      meta = typeof r.meta_json === 'string' ? JSON.parse(r.meta_json || '{}') : (r.meta_json || {});
    } catch {
      meta = {};
    }
    const sellerId = r.seller_tg_id === state.user?.tgId ? state.user.id : `tg-${r.seller_tg_id}`;
    if (!state.sellers[sellerId]) {
      state.sellers[sellerId] = {
        id: sellerId,
        nick: r.seller_nick || 'Player',
        tg: r.seller_tg || '',
        serverId: r.server_id || 'vc',
        rating: 0,
        deals: 0,
        verified: true,
        online: true,
        joined: '2026',
        bio: '',
        reviews: [],
      };
    }
    state.listings.push({
      id: r.id,
      title: r.title,
      category: r.category || 'accessories',
      dealType: r.deal_type || 'sell',
      serverId: r.server_id || 'vc',
      vcAvailable: Boolean(meta.vcAvailable ?? r.server_id === 'vc'),
      priceSA: Number(r.price_sa) || 0,
      currency: r.currency || 'SA$',
      sellerId,
      createdAt: (Number(r.created_at) || Math.floor(Date.now() / 1000)) * 1000,
      views: 1,
      vip: Boolean(meta.vip),
      vipTier: meta.vipTier || null,
      dailyIncomeSA: Number(meta.dailyIncomeSA) || 0,
      image: r.image || '',
      images: Array.isArray(meta.images) && meta.images.length ? meta.images : r.image ? [r.image] : [],
      specs: meta.specs || {},
      tags: meta.tags || [],
      description: r.description || '',
    });
    changed = true;
  });
  if (changed) notify();
}

export function toggleCompare(listingId) {
  const idx = state.compareIds.indexOf(listingId);
  if (idx >= 0) {
    state.compareIds.splice(idx, 1);
    notify();
    return { added: false, count: state.compareIds.length };
  }
  if (state.compareIds.length >= 3) {
    return { added: false, full: true, count: state.compareIds.length };
  }
  state.compareIds.push(listingId);
  notify();
  return { added: true, count: state.compareIds.length };
}

export function toggleSmartTag(tag) {
  const idx = state.filters.smartTags.indexOf(tag);
  if (idx >= 0) state.filters.smartTags.splice(idx, 1);
  else state.filters.smartTags.push(tag);
  notify();
}

export function bumpListing(listingId) {
  const item = state.listings.find((l) => l.id === listingId);
  if (!item) return;
  item.createdAt = Date.now();
  item.vip = true;
  notify();
}

export function deleteListing(listingId) {
  state.listings = state.listings.filter((l) => l.id !== listingId);
  state.favorites = state.favorites.filter((id) => id !== listingId);
  notify();
}

export function openOrCreateChat(listingId) {
  const listing = state.listings.find((l) => l.id === listingId);
  if (!listing) return null;

  let chat = state.chats.find((c) => c.listingId === listingId);
  if (!chat) {
    chat = {
      id: 'chat-' + Date.now(),
      sellerId: listing.sellerId,
      listingId: listing.id,
      unread: 0,
      messages: [
        {
          id: 'sys-' + Date.now(),
          sender: 'system',
          text: `Открыт чат по объявлению «${listing.title}». Для безопасности проводите сделку через лавку ЦР, систему /trade или проверенного гаранта.`,
          time: new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }),
        },
      ],
    };
    state.chats.unshift(chat);
  }
  chat.unread = 0;
  state.activeChatId = chat.id;
  state.view = 'chats';
  notify();
  return chat;
}

export function sendChatMessage(chatId, text) {
  const chat = state.chats.find((c) => c.id === chatId);
  if (!chat || !text.trim()) return;
  const now = new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
  chat.messages.push({
    id: 'm-' + Date.now(),
    sender: 'me',
    text: text.trim(),
    time: now,
  });
  notify();

  // Simulated realistic Arizona RP seller reply
  const listing = state.listings.find((l) => l.id === chat.listingId);
  if (listing && listing.sellerId !== state.user?.id) {
    setTimeout(() => {
      const lower = text.toLowerCase();
      let reply = 'Ку, да актуально. Где удобно забрать — на ЦР или на VC?';
      if (lower.includes('торг') || lower.includes('предлаг')) {
        reply = 'Небольшой торг есть, сколько даешь?';
      } else if (lower.includes('финк') || lower.includes('скрин')) {
        reply = 'Ща скину скрин финки за неделю.';
      } else if (lower.includes('вайс') || lower.includes('vc')) {
        reply = 'Ок, лечу на VC, встретимся у ЦР.';
      }
      chat.messages.push({
        id: 'm-reply-' + Date.now(),
        sender: 'them',
        text: reply,
        time: new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }),
      });
      if (state.view !== 'chats' || state.activeChatId !== chat.id) {
        chat.unread = (chat.unread || 0) + 1;
      }
      notify();
    }, 900);
  }
}

export function addSellerReview(sellerId, rating, text) {
  const seller = state.sellers[sellerId] || (state.user?.id === sellerId ? state.user : null);
  if (!seller || !text.trim()) return;
  const author = state.user ? state.user.nick : 'Guest_Arizona';
  seller.reviews = seller.reviews || [];
  const score = Math.min(5, Math.max(1, Number(rating) || 5));
  seller.reviews.unshift({
    id: 'rev-' + Date.now(),
    author,
    rating: score,
    date: 'Только что',
    text: text.trim(),
  });
  seller.deals = (seller.deals || 0) + 1;
  const total = seller.reviews.reduce((sum, r) => sum + r.rating, 0);
  seller.rating = Number((total / seller.reviews.length).toFixed(2));
  if (state.user && state.user.id === sellerId) {
    state.user = seller;
  }
  notify();
}

export function getUnreadCount() {
  return state.chats.reduce((acc, c) => acc + (c.unread || 0), 0);
}

// --- Monetization, VIP Tiers & Auto-Sender ---

export function getVipPlan(tierId) {
  return VIP_PLANS.find((p) => p.id === tierId) || null;
}

export function getTierBadgeLabel(tierId) {
  if (tierId === 'vip_plus') return 'VIP PLUS';
  if (tierId === 'vip_pro') return 'VIP PRO';
  if (tierId === 'vip') return 'VIP';
  return '';
}

export function applyServerWalletSync(wallet, payment) {
  if (!wallet) return;
  if (typeof wallet.balance_rub === 'number') {
    state.walletBalance = wallet.balance_rub;
  }
  if (wallet.vip_tier) {
    const plan = getVipPlan(wallet.vip_tier);
    state.subscription = {
      tier: wallet.vip_tier,
      name: plan ? plan.name : wallet.vip_tier,
      activeUntil: wallet.vip_until || '',
    };
    if (state.user) {
      state.listings.forEach((l) => {
        if (l.sellerId === state.user.id) {
          l.vip = true;
          l.vipTier = wallet.vip_tier;
        }
      });
    }
  }
  if (payment && payment.status === 'paid') {
    const exists = state.walletHistory.some((tx) => tx.id === payment.id);
    if (!exists) {
      const label =
        payment.purpose === 'topup'
          ? `Пополнение (${payment.provider})`
          : `Оплата ${getTierBadgeLabel(payment.purpose)} (${payment.provider})`;
      state.walletHistory.unshift({
        id: payment.id,
        title: label,
        amount: payment.purpose === 'topup' ? `+${payment.amount_rub} ₽` : `${payment.amount_rub} ₽`,
        tone: payment.purpose === 'topup' ? 'plus' : 'minus',
        time: new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }),
      });
    }
  }
  notify();
}

export function topUpWallet(amountRub) {
  if (!state.user) return { ok: false, needAuth: true, error: 'Сначала войдите в аккаунт' };
  const add = Number(amountRub) || 0;
  if (add <= 0) return { ok: false, error: 'Неверная сумма' };
  state.walletBalance += add;
  state.walletHistory.unshift({
    id: 'tx-' + Date.now(),
    title: 'Пополнение AM-Баланса',
    amount: `+${add} ₽`,
    tone: 'plus',
    time: new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }),
  });
  notify();
  return { ok: true };
}

export function purchaseVipPlan(tierId) {
  if (!state.user) {
    return { ok: false, needAuth: true, error: 'Войдите в аккаунт через Telegram, чтобы купить VIP' };
  }
  const plan = getVipPlan(tierId);
  if (!plan) return { ok: false, error: 'Тариф не найден' };
  if (state.walletBalance < plan.priceRub) {
    return { ok: false, error: `Недостаточно средств. Нужно ${plan.priceRub} ₽ (на балансе ${state.walletBalance} ₽)` };
  }
  state.walletBalance -= plan.priceRub;
  const until = new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toLocaleDateString('ru-RU');
  state.subscription = {
    tier: plan.id,
    name: plan.name,
    activeUntil: until,
  };
  state.walletHistory.unshift({
    id: 'tx-' + Date.now(),
    title: `Подписка ${plan.name} (30 дней)`,
    amount: `-${plan.priceRub} ₽`,
    tone: 'minus',
    time: new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }),
  });
  // Automatically upgrade user's active listings to this tier
  state.listings.forEach((l) => {
    if (l.sellerId === state.user.id) {
      l.vip = true;
      l.vipTier = plan.id;
    }
  });
  if (state.autoSend.intervalMin < plan.autoSendMinInterval) {
    state.autoSend.intervalMin = plan.autoSendMinInterval;
  }
  notify();
  return { ok: true, plan };
}

export function applyBoostToListing(listingId, boostId) {
  if (!state.user) {
    return { ok: false, needAuth: true, error: 'Войдите в аккаунт, чтобы активировать услугу' };
  }
  const boost = ONE_TIME_BOOSTS.find((b) => b.id === boostId);
  const lot = state.listings.find((l) => l.id === listingId);
  if (!boost || !lot) return { ok: false, error: 'Лот или услуга не найдены' };

  const tier = state.subscription?.tier || '';
  const discount = tier === 'vip_plus' ? 0 : tier === 'vip_pro' ? 0.5 : tier === 'vip' ? 0.75 : 1;
  const finalPrice = Math.round(boost.priceRub * discount);
  if (finalPrice > 0 && state.walletBalance < finalPrice) {
    return { ok: false, error: `Недостаточно средств (нужно ${finalPrice} ₽)` };
  }

  state.walletBalance -= finalPrice;
  state.walletHistory.unshift({
    id: 'tx-' + Date.now(),
    title: `${boost.name} · ${lot.title}${tier === 'vip_plus' ? ' (VIP Plus: 0 ₽)' : ''}`,
    amount: finalPrice > 0 ? `-${finalPrice} ₽` : '0 ₽ (VIP+)',
    tone: finalPrice > 0 ? 'minus' : 'plus',
    time: new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }),
  });
  if (boostId === 'boost_autosend') {
    lot.autoSendEnabled = true;
  } else if (boostId === 'boost_pin') {
    lot.vip = true;
    lot.vipTier = lot.vipTier === 'vip_plus' ? 'vip_plus' : 'vip_pro';
    lot.createdAt = Date.now();
  } else if (boostId === 'boost_urgent') {
    lot.urgent = true;
    lot.vip = true;
    lot.vipTier = lot.vipTier || 'vip';
  }
  notify();
  return { ok: true, finalPrice, boost };
}

export function buildVrAdText(listing) {
  const srv = getServerById(listing.serverId);
  const seller = getSeller(listing.sellerId);
  const prefix =
    listing.dealType === 'buy'
      ? '[Куплю]'
      : listing.dealType === 'rent'
        ? '[Сдам]'
        : listing.dealType === 'trade'
          ? '[Обменяю]'
          : '[Продам]';
  const saStr = formatPrice(listing.priceSA, 'SA$', true);
  const vcStr = formatPrice(listing.priceSA, 'VC$', true);
  const vcPart = listing.vcAvailable ? ` / ${vcStr}` : '';
  return `/vr ${prefix} ${listing.title} | Цена: ${saStr}${vcPart} | ${srv.short} | ТГ: ${seller.tg}`;
}

export function triggerAutoSendNow(listingId) {
  const lot = state.listings.find((l) => l.id === listingId) || state.listings[0];
  if (!lot) return { ok: false, error: 'Выберите лот для отправки' };

  const selectedChannels = state.autoSend.channels.length
    ? state.autoSend.channels
    : ['tg_server'];

  const timeStr = new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
  selectedChannels.forEach((chId) => {
    const ch = AUTO_SEND_CHANNELS.find((c) => c.id === chId);
    state.autoSend.logs.unshift({
      id: 'log-' + Date.now() + '-' + chId,
      time: timeStr,
      channel: ch ? ch.name : chId,
      listingTitle: lot.title,
      status: 'Отправлено мгновенно',
    });
  });
  state.autoSend.logs = state.autoSend.logs.slice(0, 15);
  lot.autoSendEnabled = true;
  lot.views += selectedChannels.length * 7;
  notify();
  return { ok: true, count: selectedChannels.length, vrText: buildVrAdText(lot) };
}
