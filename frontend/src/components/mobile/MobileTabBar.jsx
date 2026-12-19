import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../../auth/AuthContext';
import LanguageSwitcher from '../LanguageSwitcher';
import { CONTACT_EMAIL } from '../TermsModal';
import { emitMobileNav } from '../../hooks/useIsMobile';

const Icon = {
  council: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 5.5h16a1.5 1.5 0 0 1 1.5 1.5v8.5A1.5 1.5 0 0 1 20 17h-8.5L7 20.5V17H4a1.5 1.5 0 0 1-1.5-1.5V7A1.5 1.5 0 0 1 4 5.5z" />
      <path d="M7.5 11h.01M12 11h.01M16.5 11h.01" strokeWidth="2.6" />
    </svg>
  ),
  history: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3.5 12a8.5 8.5 0 1 0 2.5-6" />
      <path d="M3.5 4.5V8h3.5" />
      <path d="M12 7.5V12l3 2" />
    </svg>
  ),
  plus: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
      <path d="M12 5v14M5 12h14" />
    </svg>
  ),
  credits: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <ellipse cx="12" cy="7" rx="7.5" ry="3" />
      <path d="M4.5 7v5c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V7" />
      <path d="M4.5 12v5c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-5" />
    </svg>
  ),
  chevron: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 6l6 6-6 6" />
    </svg>
  ),
};

function Avatar({ user, className = '' }) {
  const initial = (user.display_name || user.email || '?').slice(0, 1).toUpperCase();
  return user.avatar_url
    ? <img src={user.avatar_url} alt="" className={`m-avatar ${className}`} />
    : <span className={`m-avatar m-avatar-fallback ${className}`}>{initial}</span>;
}

/** Bottom sheet with a grabber; drag it down or tap outside to close. */
function Sheet({ open, onClose, labelledBy, children }) {
  const panelRef = useRef(null);
  const drag = useRef(null);
  const [dy, setDy] = useState(0);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  const onDown = (e) => { drag.current = e.clientY; e.currentTarget.setPointerCapture?.(e.pointerId); };
  const onMove = (e) => { if (drag.current != null) setDy(Math.max(0, e.clientY - drag.current)); };
  const onUp = () => {
    if (drag.current == null) return;
    drag.current = null;
    if (dy > 90) onClose();
    setDy(0);
  };

  return createPortal(
    <div className="m-sheet-layer">
      <div className="m-sheet-backdrop" onClick={onClose} />
      <div
        ref={panelRef}
        className={`m-sheet ${dy ? 'is-dragging' : ''}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={labelledBy}
        style={dy ? { transform: `translateY(${dy}px)` } : undefined}
        data-testid="account-sheet"
      >
        <div
          className="m-sheet-grab"
          onPointerDown={onDown}
          onPointerMove={onMove}
          onPointerUp={onUp}
          onPointerCancel={onUp}
        >
          <span />
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}

/**
 * Native-style bottom tab bar (mobile only; hidden by CSS above 768 px).
 * `state` comes from App on the council page: { historyOpen, view }.
 */
export default function MobileTabBar({ state = {} }) {
  const { user, logout } = useAuth();
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const [accountOpen, setAccountOpen] = useState(false);

  // Browser chrome (status bar) follows the mobile theme; desktop keeps the original colour.
  useEffect(() => {
    const meta = document.querySelector('meta[name="theme-color"]');
    if (!meta || !window.matchMedia) return undefined;
    const original = meta.getAttribute('content');
    const mobile = window.matchMedia('(max-width: 768px)');
    const dark = window.matchMedia('(prefers-color-scheme: dark)');
    const apply = () => {
      meta.setAttribute('content', mobile.matches ? (dark.matches ? '#0A1322' : '#F4F7FB') : original);
    };
    apply();
    mobile.addEventListener?.('change', apply);
    dark.addEventListener?.('change', apply);
    return () => {
      mobile.removeEventListener?.('change', apply);
      dark.removeEventListener?.('change', apply);
      meta.setAttribute('content', original);
    };
  }, []);

  if (!user) return null;

  const onCouncilPage = location.pathname === '/';
  const act = (action) => {
    setAccountOpen(false);
    if (onCouncilPage) emitMobileNav(action);
    else navigate('/', { state: { mobileNav: action } });
  };
  const go = (path) => { setAccountOpen(false); navigate(path); };
  const handleLogout = async () => {
    setAccountOpen(false);
    await logout();
    navigate('/login');
  };

  const isCouncil = onCouncilPage && !state.historyOpen && state.view !== 'settings' && !accountOpen;
  const isHistory = onCouncilPage && state.historyOpen && !accountOpen;
  const isCredits = location.pathname.startsWith('/credits') && !accountOpen;
  const isAccount = accountOpen || location.pathname.startsWith('/admin') || (onCouncilPage && state.view === 'settings');
  const isAdmin = user.role === 'admin';

  const tab = (key, label, icon, active, onClick, testId) => (
    <button
      type="button"
      className={`m-tab ${active ? 'is-active' : ''}`}
      onClick={onClick}
      aria-current={active ? 'page' : undefined}
      data-testid={testId}
    >
      <span className="m-tab-icon">{icon}</span>
      <span className="m-tab-label">{label}</span>
    </button>
  );

  return createPortal(
    <>
      <nav className="m-tabbar" aria-label={t('tabs.aria')} data-testid="mobile-tabbar">
        {tab('council', t('tabs.council'), Icon.council, isCouncil, () => act('council'), 'tab-council')}
        {tab('history', t('tabs.history'), Icon.history, isHistory, () => act('history'), 'tab-history')}
        <button
          type="button"
          className="m-tab-new"
          onClick={() => act('new')}
          aria-label={t('tabs.new')}
          data-testid="tab-new"
        >
          {Icon.plus}
        </button>
        {tab('credits', t('tabs.credits'), Icon.credits, isCredits, () => go('/credits'), 'tab-credits')}
        {tab('account', t('tabs.account'), <Avatar user={user} className="m-tab-avatar" />, isAccount,
          () => setAccountOpen(true), 'tab-account')}
      </nav>

      <Sheet open={accountOpen} onClose={() => setAccountOpen(false)} labelledBy="m-account-title">
        <div className="m-account-head">
          <Avatar user={user} className="m-account-avatar" />
          <div className="m-account-who">
            <span id="m-account-title" className="m-account-name">{user.display_name || user.email}</span>
            {user.display_name && <span className="m-account-email">{user.email}</span>}
          </div>
        </div>

        <button type="button" className="m-balance" onClick={() => go('/credits')}>
          <span className="m-balance-num">{user.credits}</span>
          <span className="m-balance-text">
            <span>{t('account.balance')}</span>
            <strong>{t('header.buyCredits')}</strong>
          </span>
          <span className="m-row-chevron">{Icon.chevron}</span>
        </button>

        <div className="m-group">
          <button type="button" className="m-row" onClick={() => act('settings')} data-testid="account-settings">
            <span>{t('account.councilSettings')}</span>
            <span className="m-row-chevron">{Icon.chevron}</span>
          </button>
          {isAdmin && (
            <button type="button" className="m-row" onClick={() => act('advanced')}>
              <span>{t('account.advanced')}</span>
              <span className="m-row-chevron">{Icon.chevron}</span>
            </button>
          )}
          {isAdmin && (
            <button type="button" className="m-row" onClick={() => go('/admin')}>
              <span>{t('nav.admin')}</span>
              <span className="m-row-chevron">{Icon.chevron}</span>
            </button>
          )}
          <div className="m-row m-row-static">
            <span>{t('account.language')}</span>
            <LanguageSwitcher />
          </div>
        </div>

        <div className="m-group">
          <Link className="m-row" to="/legal" onClick={() => setAccountOpen(false)}>
            <span>{t('footer.legal')}</span>
            <span className="m-row-chevron">{Icon.chevron}</span>
          </Link>
          <Link className="m-row" to="/legal#privacy" onClick={() => setAccountOpen(false)}>
            <span>{t('footer.privacy')}</span>
            <span className="m-row-chevron">{Icon.chevron}</span>
          </Link>
          <a className="m-row" href={`mailto:${CONTACT_EMAIL}`}>
            <span>{t('account.contact')}</span>
            <span className="m-row-value">{CONTACT_EMAIL}</span>
          </a>
        </div>

        <div className="m-group">
          <button type="button" className="m-row m-row-danger" onClick={handleLogout} data-testid="account-logout">
            {t('header.logout')}
          </button>
        </div>
      </Sheet>
    </>,
    document.body,
  );
}
