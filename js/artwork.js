// Clean Media Renderer — Real Uploaded Photo or Minimal Category Stub
import { icon } from './icons.js';

const CAT_LABELS = {
  accessories: { icon: 'gem', label: 'Аксессуар' },
  vehicles: { icon: 'car', label: 'Транспорт' },
  houses: { icon: 'home', label: 'Дом' },
  businesses: { icon: 'store', label: 'Бизнес' },
  skins: { icon: 'shirt', label: 'Скин' },
  guards: { icon: 'shield', label: 'Охранник' },
  numbers: { icon: 'hash', label: 'Номер / Сим' },
  resources: { icon: 'box', label: 'Ресурсы' },
  services: { icon: 'key', label: 'Аренда / Услуга' },
};

function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function renderListingMedia(listing) {
  if (listing.image) {
    return `<img src="${esc(listing.image)}" alt="${esc(listing.title)}" class="listing-photo" loading="lazy" />`;
  }
  const meta = CAT_LABELS[listing.category] || { icon: 'box', label: 'Лот' };
  return `
    <div class="listing-no-photo">
      <div class="no-photo-icon">${icon(meta.icon, 26)}</div>
      <span class="no-photo-label">${meta.label} · без фото</span>
    </div>
  `;
}
