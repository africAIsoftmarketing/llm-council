import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { paymentsApi } from '../api';
import { CHARIOW_COUNTRIES, formatChariowPrice } from './chariowUtils';
import './ChariowCheckoutModal.css';

const STORAGE_KEY = 'chariow_buyer';

function loadSaved() {
  try { return JSON.parse(window.localStorage.getItem(STORAGE_KEY) || 'null') || {}; } catch { return {}; }
}

function saveBuyer(v) {
  try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(v)); } catch { /* storage unavailable */ }
}

export default function ChariowCheckoutModal({ pack, user, defaultCountry, locale, onClose, onCompleted }) {
  const { t } = useTranslation();
  const saved = loadSaved();
  const nameParts = (user?.display_name || '').trim().split(/\s+/);
  const [form, setForm] = useState({
    first_name: saved.first_name || nameParts[0] || '',
    last_name: saved.last_name || nameParts.slice(1).join(' ') || '',
    phone_country_code: saved.phone_country_code || defaultCountry || 'BF',
    phone_number: saved.phone_number || '',
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    saveBuyer(form);
    try {
      const res = await paymentsApi.chariowCheckout({ pack_id: pack.id, ...form });
      if (res.checkout_url) {
        window.location.assign(res.checkout_url);
        return; // leaving the page
      }
      onCompleted?.(res);
    } catch (err) {
      const key = `credits.chariow.errors.${err.message}`;
      setError(t(key, { defaultValue: err.message || t('credits.chariow.errors.generic') }));
      setBusy(false);
    }
  };

  return (
    <div className="credits-modal-overlay" data-testid="chariow-modal">
      <form className="chariow-modal" onSubmit={submit}>
        <h3>{t('credits.chariow.modalTitle', { pack: pack.name })}</h3>
        <p className="chariow-modal-sub">
          {t('credits.chariow.modalSubtitle', {
            credits: pack.credits,
            price: formatChariowPrice(pack.chariow_price, pack.chariow_currency, locale),
          })}
        </p>
        <div className="chariow-row">
          <label>{t('credits.chariow.firstName')}
            <input required maxLength={50} value={form.first_name} onChange={set('first_name')} data-testid="chariow-first-name" />
          </label>
          <label>{t('credits.chariow.lastName')}
            <input required maxLength={50} value={form.last_name} onChange={set('last_name')} data-testid="chariow-last-name" />
          </label>
        </div>
        <div className="chariow-row">
          <label className="chariow-country">{t('credits.chariow.country')}
            <select value={form.phone_country_code} onChange={set('phone_country_code')} data-testid="chariow-country">
              {CHARIOW_COUNTRIES.map(([code, name, dial]) => (
                <option key={code} value={code}>{name} ({dial})</option>
              ))}
            </select>
          </label>
          <label>{t('credits.chariow.phone')}
            <input required inputMode="tel" pattern="[0-9 ]{6,20}" placeholder="70 12 34 56"
              value={form.phone_number} onChange={set('phone_number')} data-testid="chariow-phone" />
          </label>
        </div>
        <p className="chariow-note">{t('credits.chariow.note')}</p>
        {error && <div className="chariow-error" data-testid="chariow-error">{error}</div>}
        <div className="credits-modal-actions">
          <button type="button" className="cm-secondary" onClick={onClose} disabled={busy}>{t('credits.chariow.cancel')}</button>
          <button type="submit" className="cm-primary chariow-submit" disabled={busy} data-testid="chariow-submit">
            {busy ? t('credits.chariow.redirecting') : t('credits.chariow.continue')}
          </button>
        </div>
      </form>
    </div>
  );
}
