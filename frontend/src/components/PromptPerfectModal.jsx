import { useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { promptPerfectApi } from '../api';
import './PromptPerfectModal.css';

/**
 * PromptParfait / PromptPerfect.
 * 1) the user picks a theme (+ optional details),
 * 2) a free OpenRouter model rewrites the request for the 3-stage council,
 * 3) the user edits the result, then either puts it back in the input box or
 *    sends it to the council through the normal pipeline (cost preview, credits).
 */
export default function PromptPerfectModal({ initialPrompt, onClose, onUse, onSend }) {
  const { t, i18n } = useTranslation();
  const lang = (i18n.language || 'fr').startsWith('en') ? 'en' : 'fr';

  const [config, setConfig] = useState(null);
  const [step, setStep] = useState('choose'); // choose | loading | result | error
  const [theme, setTheme] = useState('auto');
  const [details, setDetails] = useState('');
  const [filter, setFilter] = useState('');
  const [result, setResult] = useState(null);
  const [edited, setEdited] = useState('');
  const [error, setError] = useState(null);
  const abortRef = useRef(null);
  const resultRef = useRef(null);

  useEffect(() => {
    let alive = true;
    promptPerfectApi.config()
      .then((c) => { if (alive) setConfig(c); })
      .catch((err) => { if (alive) { setError(err); setStep('error'); } });
    return () => { alive = false; if (abortRef.current) abortRef.current.abort(); };
  }, []);

  // Escape closes, except while the user holds an edited result.
  useEffect(() => {
    const onKey = (e) => {
      if (e.key !== 'Escape') return;
      if (step === 'loading') cancel();
      else if (step !== 'result') onClose();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  });

  useEffect(() => {
    if (step === 'result' && resultRef.current) resultRef.current.focus();
  }, [step]);

  const themes = useMemo(() => config?.themes || [], [config]);
  const groups = config?.groups || {};
  const labelOf = (th) => th.label?.[lang] || th.label?.fr || th.id;

  const visibleGroups = useMemo(() => {
    const q = filter.trim().toLowerCase();
    const list = q
      ? themes.filter((th) => `${labelOf(th)} ${th.label?.fr} ${th.label?.en} ${th.id}`.toLowerCase().includes(q))
      : themes;
    const order = Object.keys(groups);
    const by = {};
    list.forEach((th) => { (by[th.group] = by[th.group] || []).push(th); });
    return Object.keys(by)
      .sort((a, b) => (order.indexOf(a) + 99 * (order.indexOf(a) < 0)) - (order.indexOf(b) + 99 * (order.indexOf(b) < 0)))
      .map((g) => ({ id: g, label: groups[g]?.[lang] || g, items: by[g] }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [themes, groups, filter, lang]);

  const selectedTheme = themes.find((th) => th.id === theme);
  const remaining = config?.remaining ?? 0;
  const tooLong = config && initialPrompt.length > config.max_input_chars;

  const improve = async () => {
    const controller = new AbortController();
    abortRef.current = controller;
    setStep('loading');
    setError(null);
    try {
      const res = await promptPerfectApi.improve(
        { prompt: initialPrompt, theme, details, ui_lang: lang },
        controller.signal,
      );
      setResult(res);
      setEdited(res.improved_prompt);
      setConfig((c) => (c ? { ...c, remaining: res.remaining } : c));
      setStep('result');
    } catch (err) {
      if (err.name === 'AbortError') { setStep('choose'); return; }
      setError(err);
      setStep('error');
    } finally {
      abortRef.current = null;
    }
  };

  const cancel = () => { if (abortRef.current) abortRef.current.abort(); };

  const errorMessage = (err) => {
    const d = err?.detail;
    const code = (d && typeof d === 'object' && d.code) || (typeof d === 'string' ? d : '') || '';
    if (code === 'pp_user_limit') {
      return t('promptPerfect.errors.pp_user_limit', { minutes: Math.max(1, Math.ceil((d.retry_after || 60) / 60)) });
    }
    if (code === 'pp_too_long') return t('promptPerfect.errors.pp_too_long', { max: d.max });
    const key = `promptPerfect.errors.${code}`;
    const msg = t(key);
    return msg === key ? t('promptPerfect.errors.generic') : msg;
  };

  const overlayClick = (e) => {
    if (e.target === e.currentTarget && step === 'choose') onClose();
  };

  return (
    <div className="credits-modal-overlay pp-overlay" onMouseDown={overlayClick} data-testid="pp-modal">
      <div className="credits-modal pp-modal" role="dialog" aria-modal="true" aria-labelledby="pp-title">
        <div className="pp-head">
          <h3 id="pp-title"><span aria-hidden="true">✨</span> {t('promptPerfect.title')}</h3>
          <button type="button" className="pp-close" onClick={onClose} aria-label={t('promptPerfect.close')}
            data-testid="pp-close">×</button>
        </div>

        {step === 'choose' && (
          <>
            <p className="pp-intro">{t('promptPerfect.intro')}</p>
            <div className="pp-original" title={initialPrompt}>{initialPrompt}</div>

            {!config ? (
              <div className="pp-loading-inline">{t('promptPerfect.loadingThemes')}</div>
            ) : (
              <>
                <div className="pp-theme-bar">
                  <label className="pp-section-label" htmlFor="pp-filter">{t('promptPerfect.chooseTheme')}</label>
                  <input id="pp-filter" type="search" className="pp-filter" value={filter}
                    onChange={(e) => setFilter(e.target.value)} placeholder={t('promptPerfect.searchTheme')}
                    data-testid="pp-filter" />
                </div>
                <div className="pp-themes" role="radiogroup" aria-label={t('promptPerfect.chooseTheme')}>
                  {visibleGroups.map((g) => (
                    <div className="pp-group" key={g.id}>
                      <div className="pp-group-label">{g.label}</div>
                      <div className="pp-chips">
                        {g.items.map((th) => (
                          <button type="button" key={th.id} role="radio" aria-checked={theme === th.id}
                            className={`pp-chip ${theme === th.id ? 'selected' : ''}`}
                            onClick={() => setTheme(th.id)} data-testid={`pp-theme-${th.id}`}>
                            <span className="pp-chip-emoji" aria-hidden="true">{th.emoji}</span>{labelOf(th)}
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                  {visibleGroups.length === 0 && <div className="pp-empty">{t('promptPerfect.noTheme')}</div>}
                </div>

                <label className="pp-section-label" htmlFor="pp-details">
                  {theme === 'other' ? t('promptPerfect.detailsRequired') : t('promptPerfect.details')}
                </label>
                <input id="pp-details" className="pp-details" value={details} maxLength={600}
                  onChange={(e) => setDetails(e.target.value)} placeholder={t('promptPerfect.detailsPlaceholder')}
                  data-testid="pp-details" />

                <div className="pp-meta">
                  <span data-testid="pp-remaining">
                    {t('promptPerfect.remaining', { count: remaining, max: config.rate_limit_per_hour })}
                  </span>
                  {config.free_model && !config.deny_data_collection && (
                    <span className="pp-privacy">🔒 {t('promptPerfect.privacy')}</span>
                  )}
                </div>
                {tooLong && (
                  <div className="pp-error-inline">{t('promptPerfect.errors.pp_too_long', { max: config.max_input_chars })}</div>
                )}

                <div className="credits-modal-actions">
                  <button type="button" className="cm-secondary" onClick={onClose}>{t('promptPerfect.cancel')}</button>
                  <button type="button" className="cm-primary" onClick={improve}
                    disabled={remaining <= 0 || tooLong || (theme === 'other' && !details.trim())}
                    data-testid="pp-improve">
                    ✨ {t('promptPerfect.improve', { theme: selectedTheme ? labelOf(selectedTheme) : '' })}
                  </button>
                </div>
              </>
            )}
          </>
        )}

        {step === 'loading' && (
          <div className="pp-wait" data-testid="pp-loading">
            <div className="pp-spinner" aria-hidden="true" />
            <div className="pp-wait-title">{t('promptPerfect.working')}</div>
            <div className="pp-wait-sub">{t('promptPerfect.workingSub')}</div>
            <button type="button" className="cm-secondary" onClick={cancel} data-testid="pp-cancel-request">
              {t('promptPerfect.cancel')}
            </button>
          </div>
        )}

        {step === 'result' && result && (
          <>
            <label className="pp-section-label" htmlFor="pp-result">{t('promptPerfect.resultLabel')}</label>
            <textarea id="pp-result" ref={resultRef} className="pp-result" value={edited}
              onChange={(e) => setEdited(e.target.value)} rows={14} data-testid="pp-result" />
            <div className="pp-meta">
              <span>{t('promptPerfect.chars', { count: edited.length })}</span>
              <span>{t('promptPerfect.model', { model: result.model })}</span>
              <span data-testid="pp-remaining">
                {t('promptPerfect.remaining', { count: config?.remaining ?? 0, max: config?.rate_limit_per_hour ?? 0 })}
              </span>
            </div>
            <details className="pp-compare">
              <summary>{t('promptPerfect.showOriginal')}</summary>
              <div className="pp-original pp-original-full">{initialPrompt}</div>
            </details>
            <p className="pp-hint">{t('promptPerfect.councilHint')}</p>
            <div className="credits-modal-actions pp-result-actions">
              <button type="button" className="cm-secondary" onClick={() => setStep('choose')} data-testid="pp-back">
                ← {t('promptPerfect.changeTheme')}
              </button>
              <button type="button" className="cm-secondary" onClick={improve}
                disabled={(config?.remaining ?? 0) <= 0} data-testid="pp-regenerate">
                ↻ {t('promptPerfect.regenerate')}
              </button>
              <button type="button" className="cm-secondary" onClick={() => onUse(edited)}
                disabled={!edited.trim()} data-testid="pp-use">
                {t('promptPerfect.useInInput')}
              </button>
              <button type="button" className="cm-primary" onClick={() => onSend(edited)}
                disabled={!edited.trim()} data-testid="pp-send">
                {t('promptPerfect.sendToCouncil')} →
              </button>
            </div>
          </>
        )}

        {step === 'error' && (
          <>
            <div className="pp-error" role="alert" data-testid="pp-error">{errorMessage(error)}</div>
            <div className="credits-modal-actions">
              <button type="button" className="cm-secondary" onClick={onClose}>{t('promptPerfect.close')}</button>
              {config && (
                <button type="button" className="cm-primary" onClick={() => setStep('choose')} data-testid="pp-retry">
                  {t('promptPerfect.retry')}
                </button>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
