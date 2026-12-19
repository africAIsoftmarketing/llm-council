import { useTranslation } from 'react-i18next';
import { useAuth } from '../../auth/AuthContext';
import CouncilSeats from './CouncilSeats';
import { shortModelName } from './seats';
import productLogo from '../../assets/logo-product.jpg';

// Tappable starting points: selection over typing (they fill the question field).
const SUGGESTIONS = ['stock', 'compare', 'strategy', 'document'];
const SUGGESTION_EMOJI = { stock: '📈', compare: '⚖️', strategy: '🧭', document: '📄' };

// The council's work, as a short visual sequence (the long version stays on desktop).
const STEPS = ['answers', 'review', 'verdict'];

/**
 * Mobile home / empty conversation.
 * `onPick(text)` puts a suggestion in the question field; `onStart()` is used
 * when there is no conversation yet (opens one, then focuses the field).
 */
export default function MobileWelcome({ councilModels = [], chairmanModel = '', onPick, onStart, docsHint }) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const firstName = (user?.display_name || '').trim().split(/\s+/)[0];
  const models = Array.from(new Set(councilModels.filter(Boolean)));

  return (
    <div className="m-home" data-testid="mobile-welcome">
      <div className="m-hero">
        <div className="m-hero-mark" aria-hidden="true">
          <span className="m-hero-glow" />
          <img src={productLogo} alt="" />
        </div>
        <p className="m-hero-hello">
          {firstName ? t('mhome.hello', { name: firstName }) : t('mhome.helloAnon')}
        </p>
        <h2 className="m-hero-title">{t('mhome.title')}</h2>
        <p className="m-hero-sub">{t('mhome.tagline')}</p>
      </div>

      {models.length > 0 && (
        <div className="m-council-card" data-testid="mobile-council-card">
          <CouncilSeats models={models} chairman={chairmanModel} />
          <div className="m-council-card-text">
            <span className="m-council-card-title">{t('mhome.councilReady', { count: models.length })}</span>
            {chairmanModel && (
              <span className="m-council-card-sub">{t('mhome.chairman', { model: shortModelName(chairmanModel) })}</span>
            )}
          </div>
        </div>
      )}

      {onStart && (
        <button type="button" className="m-fake-composer" onClick={() => onStart()} data-testid="mobile-start">
          <span>{t('mhome.ask')}</span>
          <span className="m-fake-send" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 19V5M5.5 11.5L12 5l6.5 6.5" /></svg>
          </span>
        </button>
      )}

      {docsHint && <p className="m-docs-hint">{docsHint}</p>}

      <section className="m-home-section">
        <h3 className="m-section-title">{t('mhome.tryTitle')}</h3>
        <div className="m-suggestions">
          {SUGGESTIONS.map((key) => (
            <button
              key={key}
              type="button"
              className={`m-suggestion m-suggestion-${key}`}
              onClick={() => (onStart ? onStart(t(`mhome.s.${key}.prompt`)) : onPick?.(t(`mhome.s.${key}.prompt`)))}
              data-testid={`suggestion-${key}`}
            >
              <span className="m-suggestion-emoji" aria-hidden="true">{SUGGESTION_EMOJI[key]}</span>
              <span className="m-suggestion-label">{t(`mhome.s.${key}.label`)}</span>
            </button>
          ))}
        </div>
      </section>

      <section className="m-home-section">
        <h3 className="m-section-title">{t('mhome.howTitle')}</h3>
        <ol className="m-steps">
          {STEPS.map((key, i) => (
            <li key={key} className="m-step">
              <span className="m-step-dot">{i + 1}</span>
              <span className="m-step-text">
                <span className="m-step-title">{t(`mhome.steps.${key}.title`)}</span>
                <span className="m-step-desc">{t(`mhome.steps.${key}.desc`)}</span>
              </span>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
