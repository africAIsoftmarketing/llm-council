import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import Stage1 from '../Stage1';
import Stage2 from '../Stage2';
import Stage3 from '../Stage3';
import CouncilSeats from './CouncilSeats';
import { shortModelName } from './seats';

const STEP_KEYS = ['answers', 'review', 'verdict'];

function stepStates(msg) {
  const loading = msg.loading || {};
  const state = (done, active) => (active ? 'active' : done ? 'done' : 'pending');
  return [
    state(!!msg.stage1, !!loading.stage1),
    state(!!msg.stage2, !!loading.stage2),
    state(!!msg.stage3, !!loading.stage3),
  ];
}

function Check() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 12.5l4.5 4.5L19 7.5" />
    </svg>
  );
}

function Fold({ title, hint, children, testId }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={`m-fold ${open ? 'is-open' : ''}`}>
      <button
        type="button"
        className="m-fold-toggle"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        data-testid={testId}
      >
        <span className="m-fold-text">
          <span className="m-fold-title">{title}</span>
          {hint && <span className="m-fold-hint">{hint}</span>}
        </span>
        <svg className="m-fold-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M6 9l6 6 6-6" />
        </svg>
      </button>
      {open && <div className="m-fold-body">{children}</div>}
    </div>
  );
}

/**
 * Mobile rendering of one council answer:
 * 1. a status card: who sits on the council and a three-step timeline;
 * 2. the verdict card (the moment the user waited for), actions at the bottom;
 * 3. the raw answers and the peer review, folded.
 */
export default function MobileDeliberation({ msg, councilModels = [], chairmanModel = '' }) {
  const { t } = useTranslation();
  const models = msg.stage1?.length ? msg.stage1.map((r) => r.model) : councilModels;
  const chairman = msg.stage3?.model || chairmanModel;
  const states = stepStates(msg);
  const deliberating = states.includes('active');
  const best = msg.metadata?.aggregate_rankings?.[0]?.model;

  return (
    <div className="m-deliberation" data-testid="mobile-deliberation">
      <div className={`m-status ${deliberating ? 'is-live' : 'is-done'}`}>
        <div className="m-status-head">
          <CouncilSeats models={models} chairman={chairman} active={deliberating} />
          <div className="m-status-text">
            <span className="m-status-title">
              {deliberating ? t('mobile.deliberating') : t('mobile.councilAnswered', { count: models.length })}
            </span>
            {best && !deliberating && (
              <span className="m-status-sub">{t('mobile.bestRanked', { model: shortModelName(best) })}</span>
            )}
          </div>
        </div>
        <ol className="m-timeline" aria-label={t('mobile.timelineAria')}>
          {STEP_KEYS.map((key, i) => (
            <li key={key} className={`m-tl-step is-${states[i]}`} data-state={states[i]}>
              <span className="m-tl-dot">{states[i] === 'done' ? <Check /> : null}</span>
              <span className="m-tl-label">{t(`mobile.steps.${key}`)}</span>
            </li>
          ))}
        </ol>
      </div>

      {msg.stage3 ? (
        <article className="m-verdict" data-testid="mobile-verdict">
          <header className="m-verdict-head">
            <span className="m-verdict-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 3l2.4 5.1 5.6.7-4.1 3.9 1 5.5L12 15.6 7.1 18.2l1-5.5L4 8.8l5.6-.7z" />
              </svg>
            </span>
            <span className="m-verdict-titles">
              <span className="m-verdict-title">{t('mobile.verdictTitle')}</span>
              {chairman && <span className="m-verdict-sub">{t('mobile.chairedBy', { model: shortModelName(chairman) })}</span>}
            </span>
          </header>
          <Stage3
            finalResponse={msg.stage3}
            stage1Responses={msg.stage1}
            stage2Rankings={msg.stage2}
            aggregateRankings={msg.metadata?.aggregate_rankings}
            labelToModel={msg.metadata?.label_to_model}
          />
        </article>
      ) : deliberating && (
        <div className="m-verdict m-verdict-pending" aria-live="polite">
          <span className="m-skel" />
          <span className="m-skel" />
          <span className="m-skel m-skel-short" />
          <p>{t('mobile.verdictPending')}</p>
        </div>
      )}

      {(msg.stage1 || msg.stage2) && (
        <div className="m-folds">
          {msg.stage1 && (
            <Fold
              title={t('mobile.answersTitle')}
              hint={t('mobile.answersHint', { count: msg.stage1.length })}
              testId="fold-stage1"
            >
              <Stage1 responses={msg.stage1} />
            </Fold>
          )}
          {msg.stage2 && (
            <Fold title={t('mobile.reviewTitle')} hint={t('mobile.reviewHint')} testId="fold-stage2">
              <Stage2
                rankings={msg.stage2}
                labelToModel={msg.metadata?.label_to_model}
                aggregateRankings={msg.metadata?.aggregate_rankings}
              />
            </Fold>
          )}
        </div>
      )}
    </div>
  );
}
