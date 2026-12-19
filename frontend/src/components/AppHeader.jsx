import { useState, useEffect, useRef } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../auth/AuthContext';
import LanguageSwitcher from './LanguageSwitcher';
import productLogo from '../assets/logo-product.jpg';
import './AppHeader.css';

/**
 * Top bar shared by every signed-in page.
 * - Desktop: unchanged (brand, nav, language, credits, buy, user chip).
 * - Mobile (≤ 768 px): optional ☰ button (when `onMenuClick` is given) that opens the
 *   conversation drawer, brand, credit balance, and an account button that opens a
 *   compact menu holding the nav links, language switch, buy credits and logout.
 */
export default function AppHeader({ onMenuClick, menuOpen = false }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { t } = useTranslation();
  const [accountOpen, setAccountOpen] = useState(false);
  const accountRef = useRef(null);

  // Close the account menu on outside tap or Escape.
  useEffect(() => {
    if (!accountOpen) return undefined;
    const onDown = (e) => {
      if (accountRef.current && !accountRef.current.contains(e.target)) setAccountOpen(false);
    };
    const onKey = (e) => { if (e.key === 'Escape') setAccountOpen(false); };
    document.addEventListener('pointerdown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [accountOpen]);

  if (!user) return null;

  const go = (path) => { setAccountOpen(false); navigate(path); };

  const handleLogout = async () => {
    setAccountOpen(false);
    await logout();
    navigate('/login');
  };

  const initials = (user.display_name || user.email || '?').slice(0, 1).toUpperCase();
  const avatar = user.avatar_url
    ? <img src={user.avatar_url} alt="" className="user-avatar" />
    : <span className="user-avatar user-avatar-fallback">{initials}</span>;

  return (
    <header className="app-header" data-testid="app-header">
      {onMenuClick && (
        <button
          type="button"
          className={`app-header-burger ${menuOpen ? 'open' : ''}`}
          onClick={onMenuClick}
          aria-label={t('header.openMenu')}
          aria-expanded={menuOpen}
          data-testid="mobile-menu-toggle"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <line x1="4" y1="7" x2="20" y2="7" />
            <line x1="4" y1="12" x2="20" y2="12" />
            <line x1="4" y1="17" x2="20" y2="17" />
          </svg>
        </button>
      )}

      <div className="app-header-left" onClick={() => navigate('/')} role="button" tabIndex={0}>
        <span className="app-header-logo-chip">
          <img src={productLogo} alt={t('header.logoAlt')} className="app-header-logo-img" />
        </span>
        <span className="app-header-title">{t('brand')}</span>
      </div>

      <nav className="app-header-nav">
        <button
          className={`hnav-link ${location.pathname === '/' ? 'active' : ''}`}
          onClick={() => navigate('/')}
          data-testid="nav-council"
        >{t('nav.council')}</button>
        {user.role === 'admin' && (
          <button
            className={`hnav-link ${location.pathname.startsWith('/admin') ? 'active' : ''}`}
            onClick={() => navigate('/admin')}
            data-testid="nav-admin"
          >{t('nav.admin')}</button>
        )}
      </nav>

      <div className="app-header-right">
        <LanguageSwitcher />
        <button
          type="button"
          className="credits-badge"
          data-testid="credits-balance"
          title={t('header.balanceTitle')}
          onClick={() => navigate('/credits')}
        >
          <span className="credits-value">{user.credits}</span>
          <span className="credits-label">{t('header.creditsLabel')}</span>
        </button>
        <button className="buy-credits-btn" onClick={() => navigate('/credits')} data-testid="buy-credits-button">
          {t('header.buyCredits')}
        </button>
        <div className="user-chip" data-testid="user-chip">
          {avatar}
          <span className="user-name">{user.display_name || user.email}</span>
          <button className="logout-btn" onClick={handleLogout} data-testid="logout-button" title={t('header.logoutTitle')}>⎋</button>
        </div>

        {/* Mobile account menu */}
        <div className="account-menu-wrap" ref={accountRef}>
          <button
            type="button"
            className="account-menu-btn"
            onClick={() => setAccountOpen((o) => !o)}
            aria-label={t('header.accountMenu')}
            aria-expanded={accountOpen}
            data-testid="account-menu-toggle"
          >
            {avatar}
          </button>
          {accountOpen && (
            <div className="account-menu" role="menu" data-testid="account-menu">
              <div className="account-menu-user">
                <span className="account-menu-name">{user.display_name || user.email}</span>
                {user.display_name && <span className="account-menu-email">{user.email}</span>}
              </div>
              <button
                className={`account-menu-item ${location.pathname === '/' ? 'active' : ''}`}
                onClick={() => go('/')}
                role="menuitem"
              >{t('nav.council')}</button>
              {user.role === 'admin' && (
                <button
                  className={`account-menu-item ${location.pathname.startsWith('/admin') ? 'active' : ''}`}
                  onClick={() => go('/admin')}
                  role="menuitem"
                >{t('nav.admin')}</button>
              )}
              <button
                className={`account-menu-item ${location.pathname.startsWith('/credits') ? 'active' : ''}`}
                onClick={() => go('/credits')}
                role="menuitem"
              >{t('header.buyCredits')}</button>
              <div className="account-menu-lang"><LanguageSwitcher /></div>
              <button className="account-menu-item danger" onClick={handleLogout} role="menuitem">
                {t('header.logout')}
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
