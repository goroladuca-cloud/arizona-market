// Arizona Role Play — Full Servers, Categories, Listings & Price Analytics Data

export const VC_EXCHANGE_RATE = 105; // 1 VC$ = 105 SA$ (default, customizable by user)

export const SERVERS = [
  { id: 'all', name: 'Все серверы', short: 'Все', group: 'global', vcRate: 105 },
  { id: 'vc', name: 'Vice City [Межсервер]', short: 'Vice City', group: 'vc', vcRate: 105, highlight: true },
  { id: '01', name: '[01] Phoenix', short: 'Phoenix', group: 'pc', vcRate: 108 },
  { id: '02', name: '[02] Tucson', short: 'Tucson', group: 'pc', vcRate: 112 },
  { id: '03', name: '[03] Scottdale', short: 'Scottdale', group: 'pc', vcRate: 106 },
  { id: '04', name: '[04] Chandler', short: 'Chandler', group: 'pc', vcRate: 105 },
  { id: '05', name: '[05] Brainburg', short: 'Brainburg', group: 'pc', vcRate: 104 },
  { id: '06', name: '[06] Saint Rose', short: 'Saint Rose', group: 'pc', vcRate: 107 },
  { id: '07', name: '[07] Mesa', short: 'Mesa', group: 'pc', vcRate: 109 },
  { id: '08', name: '[08] Red-Rock', short: 'Red-Rock', group: 'pc', vcRate: 110 },
  { id: '09', name: '[09] Yuma', short: 'Yuma', group: 'pc', vcRate: 106 },
  { id: '10', name: '[10] Surprise', short: 'Surprise', group: 'pc', vcRate: 105 },
  { id: '11', name: '[11] Prescott', short: 'Prescott', group: 'pc', vcRate: 103 },
  { id: '12', name: '[12] Glendale', short: 'Glendale', group: 'pc', vcRate: 104 },
  { id: '13', name: '[13] Kingman', short: 'Kingman', group: 'pc', vcRate: 105 },
  { id: '14', name: '[14] Winslow', short: 'Winslow', group: 'pc', vcRate: 106 },
  { id: '15', name: '[15] Payson', short: 'Payson', group: 'pc', vcRate: 104 },
  { id: '16', name: '[16] Gilbert', short: 'Gilbert', group: 'pc', vcRate: 105 },
  { id: '17', name: '[17] Show Low', short: 'Show Low', group: 'pc', vcRate: 104 },
  { id: '18', name: '[18] Casa-Grande', short: 'Casa-Grande', group: 'pc', vcRate: 103 },
  { id: '19', name: '[19] Page', short: 'Page', group: 'pc', vcRate: 104 },
  { id: '20', name: '[20] Sun-City', short: 'Sun-City', group: 'pc', vcRate: 102 },
  { id: '21', name: '[21] Queen-Creek', short: 'Queen-Creek', group: 'pc', vcRate: 103 },
  { id: '22', name: '[22] Sedona', short: 'Sedona', group: 'pc', vcRate: 102 },
  { id: '23', name: '[23] Holiday', short: 'Holiday', group: 'pc', vcRate: 104 },
  { id: '24', name: '[24] Wednesday', short: 'Wednesday', group: 'pc', vcRate: 105 },
  { id: '25', name: '[25] Yava', short: 'Yava', group: 'pc', vcRate: 101 },
  { id: '26', name: '[26] Faraway', short: 'Faraway', group: 'pc', vcRate: 100 },
  { id: '27', name: '[27] Bumble Bee', short: 'Bumble Bee', group: 'pc', vcRate: 99 },
  { id: '28', name: '[28] Christmas', short: 'Christmas', group: 'pc', vcRate: 98 },
  { id: '29', name: '[29] Mirage', short: 'Mirage', group: 'pc', vcRate: 96 },
  { id: '30', name: '[30] Love', short: 'Love', group: 'pc', vcRate: 95 },
  { id: '31', name: '[31] Drake', short: 'Drake', group: 'pc', vcRate: 92 },
  { id: '32', name: '[32] Space', short: 'Space', group: 'pc', vcRate: 90 },
  { id: '33', name: '[33] Home', short: 'Home', group: 'pc', vcRate: 88 },
];

export const CATEGORIES = [
  { id: 'all', name: 'Все категории', icon: 'grid' },
  { id: 'accessories', name: 'Аксессуары ЦР', icon: 'gem' },
  { id: 'vehicles', name: 'Автобазар', icon: 'car' },
  { id: 'houses', name: 'Дома', icon: 'home' },
  { id: 'businesses', name: 'Бизнесы', icon: 'store' },
  { id: 'skins', name: 'Скины', icon: 'shirt' },
  { id: 'guards', name: 'Охранники', icon: 'shield' },
  { id: 'numbers', name: 'Номера и Сим', icon: 'hash' },
  { id: 'resources', name: 'Ресурсы и Ларцы', icon: 'box' },
  { id: 'services', name: 'Аренда и Услуги', icon: 'key' },
];

export const DEAL_TYPES = [
  { id: 'all', name: 'Все сделки' },
  { id: 'sell', name: 'Продажа' },
  { id: 'buy', name: 'Скупка' },
  { id: 'rent', name: 'Аренда' },
  { id: 'trade', name: 'Обмен' },
];

export const INITIAL_SELLERS = {};

export const INITIAL_LISTINGS = [];

// Price Analytics Dataset (30-day history & liquidity table)
export const ANALYTICS_ITEMS = [
  {
    id: 'an-1',
    name: 'Магический шар #3 (+16)',
    category: 'accessories',
    avgVC: 16400000,
    avgSA: 1720000000,
    change7d: +4.8,
    volume24h: 19,
    liquidity: 'Высокая',
    minVC: 15100000,
    maxVC: 17400000,
    history: [14.9, 15.1, 15.0, 15.4, 15.7, 15.6, 15.9, 16.2, 16.0, 16.3, 16.5, 16.4],
  },
  {
    id: 'an-2',
    name: 'Огненная Кирка (+15)',
    category: 'accessories',
    avgVC: 30950000,
    avgSA: 3250000000,
    change7d: +9.2,
    volume24h: 11,
    liquidity: 'Очень высокая',
    minVC: 28100000,
    maxVC: 32500000,
    history: [26.8, 27.2, 27.9, 28.1, 28.5, 29.0, 29.4, 29.8, 30.2, 30.6, 31.1, 30.95],
  },
  {
    id: 'an-3',
    name: 'Brabus 700 (ФТ+ / ТТ2)',
    category: 'vehicles',
    avgVC: 8100000,
    avgSA: 850000000,
    change7d: -2.1,
    volume24h: 27,
    liquidity: 'Высокая',
    minVC: 7400000,
    maxVC: 8900000,
    history: [8.6, 8.5, 8.55, 8.4, 8.35, 8.3, 8.2, 8.25, 8.15, 8.1, 8.05, 8.1],
  },
  {
    id: 'an-4',
    name: 'Скин Хикка ID 708 (+12)',
    category: 'skins',
    avgVC: 2190000,
    avgSA: 230000000,
    change7d: +1.4,
    volume24h: 44,
    liquidity: 'Очень высокая',
    minVC: 1980000,
    maxVC: 2350000,
    history: [2.05, 2.08, 2.1, 2.12, 2.09, 2.14, 2.15, 2.17, 2.16, 2.18, 2.2, 2.19],
  },
  {
    id: 'an-5',
    name: 'Bugatti Bolide (Лимитка)',
    category: 'vehicles',
    avgVC: 24750000,
    avgSA: 2600000000,
    change7d: +6.3,
    volume24h: 5,
    liquidity: 'Средняя',
    minVC: 23200000,
    maxVC: 26500000,
    history: [22.1, 22.4, 22.8, 23.0, 23.1, 23.5, 23.8, 24.0, 24.2, 24.5, 24.6, 24.75],
  },
  {
    id: 'an-6',
    name: 'Видеокарта BTC 7 LVL',
    category: 'resources',
    avgVC: 400000,
    avgSA: 42000000,
    change7d: -0.8,
    volume24h: 186,
    liquidity: 'Мгновенная',
    minVC: 375000,
    maxVC: 430000,
    history: [0.42, 0.42, 0.415, 0.41, 0.412, 0.408, 0.405, 0.403, 0.405, 0.402, 0.401, 0.4],
  },
];

export const INITIAL_CHATS = [];

export const INITIAL_SAVED_SEARCHES = [];

// Monetization: VIP, VIP Pro, VIP Plus Plans & Boosts
export const VIP_PLANS = [
  {
    id: 'vip',
    name: 'VIP',
    badge: 'VIP',
    tagline: 'Поднятие и автоотправка в 1 канал',
    priceRub: 199,
    periodLabel: 'мес',
    accent: 'gold',
    popular: false,
    autoSendMinInterval: 180,
    maxChannels: 1,
    features: [
      'Бейдж VIP и выделение карточки',
      'Автоподнятие каждые 6 часов',
      'Автоотправка в 1 Telegram-канал (раз в 3 ч)',
      'До 15 активных лотов',
      'Скидка 25% на разовые услуги',
    ],
  },
  {
    id: 'vip_pro',
    name: 'VIP Pro',
    badge: 'VIP PRO',
    tagline: 'Автоотправка в TG и Discord каждый час',
    priceRub: 449,
    periodLabel: 'мес',
    accent: 'violet',
    popular: true,
    autoSendMinInterval: 60,
    maxChannels: 3,
    features: [
      'Бейдж VIP PRO, приоритет выше VIP',
      'Автоотправка в TG + Discord (раз в час)',
      'Автоподнятие каждые 2 часа',
      'Уведомления о дешёвых лотах в TG',
      'До 40 активных лотов',
    ],
  },
  {
    id: 'vip_plus',
    name: 'VIP Plus',
    badge: 'VIP PLUS',
    tagline: 'Закреп в ТОП и отправка каждые 15 минут',
    priceRub: 899,
    periodLabel: 'мес',
    accent: 'crimson',
    popular: false,
    autoSendMinInterval: 15,
    maxChannels: 4,
    features: [
      'Бейдж VIP PLUS и закреп вверху каталога',
      'Автоотправка во все каналы каждые 15 мин',
      'Автоподнятие каждый час',
      'Готовые шаблоны под /vr и /ad',
      'Безлимит объявлений и поисков',
    ],
  },
];

export const ONE_TIME_BOOSTS = [
  {
    id: 'boost_autosend',
    name: 'Автоотправка на 24ч',
    desc: 'Репост лота в TG и Discord каждый час в течение суток.',
    priceRub: 49,
    badge: 'Автоотправка',
  },
  {
    id: 'boost_pin',
    name: 'Закреп в ТОП на 24ч',
    desc: 'Лот держится в верхних строках выдачи.',
    priceRub: 99,
    badge: 'ТОП-24ч',
  },
  {
    id: 'boost_urgent',
    name: 'Метка «Срочно» + VIP',
    desc: 'Красная метка «Срочно» и выделение карточки.',
    priceRub: 39,
    badge: 'Срочно',
  },
];

export const AUTO_SEND_CHANNELS = [
  { id: 'tg_server', name: 'Telegram-канал сервера', desc: 'Торговая лента вашего сервера (ЦР / АБ)' },
  { id: 'tg_vc', name: 'Vice City Trade TG', desc: 'Межсерверный поток для сделок в VC$' },
  { id: 'discord_cr', name: 'Discord Торговля ЦР / АБ', desc: 'Вебхук в официальные торговые ветки' },
  { id: 'vr_macro', name: 'Шаблон для игрового /vr чата', desc: 'Готовая строка с ценой для биндера' },
];

