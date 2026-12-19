import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import Stage1 from '../Stage1';
import Stage2 from '../Stage2';
import Stage3 from '../Stage3';
import CouncilSeats from './CouncilSeats';
import { shortModelName } from './seats';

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
        <svg className="m-fold-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 9l6 6 6-6" />
        </svg>
      </button>
      {open && <div className="m-fold-body">{children}</div>}
    </div>
  );
}

/**
 * Mobile rendering of one council answer: who sat on the council, the
 * chairman's verdict first (it is what a phone reader came for), then the
 * individual answers and the peer review folded underneath.
 */
export default function MobileDeliberation({ msg, councilModels = [], chairmanModel = '' }) {
  const { t } = useTranslation();
  const models = msg.stage1?.length ? msg.stage1.map((r) => r.model) : councilModels;
  const chairman = msg.stage3?.model || chairmanModel;
  const loading = msg.loading || {};
  const deliberating = !!(loading.stage1 || loading.stage2 || loading.stage3);
  const phase = loading.stage1 ? t('chat.running1')
    : loading.stage2 ? t('chat.running2')
      : loading.stage3 ? t('chat.running3') : '';

  return (
    <div className="m-deliberation" data-testid="mobile-deliberation">
      <div className="m-council-head">
        <CouncilSeats models={models} chairman={chairman} active={deliberating} />
        <div className="m-council-text">
          <span className="m-council-title">
            {deliberating ? t('mobile.deliberating') : t('mobile.councilAnswered', { count: models.length })}
          </span>
          <span className="m-council-sub">
            {deliberating ? phase : chairman ? t('mobile.chairedBy', { model: shortModelName(chairman) }) : ''}
          </span>
        </div>
      </div>

      {msg.stage3 ? (
        <Stage3
          finalResponse={msg.stage3}
          stage1Responses={msg.stage1}
          stage2Rankings={msg.stage2}
          aggregateRankings={msg.metadata?.aggregate_rankings}
          labelToModel={msg.metadata?.label_to_model}
        />
      ) : deliberating && (
        <div className="m-verdict-pending" aria-live="polite">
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
            <Fold
              title={t('mobile.reviewTitle')}
              hint={t('mobile.reviewHint')}
              testId="fold-stage2"
            >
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
