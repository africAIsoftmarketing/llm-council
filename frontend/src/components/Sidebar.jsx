import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import useIsMobile from '../hooks/useIsMobile';
import './Sidebar.css';

// Mobile "Historique" groups: today, the last 7 days, older.
function groupByAge(conversations) {
  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);
  const weekAgo = startOfToday.getTime() - 6 * 86400000;
  const groups = { today: [], week: [], older: [] };
  conversations.forEach((c) => {
    const ts = c.created_at ? new Date(c.created_at).getTime() : 0;
    if (ts >= startOfToday.getTime()) groups.today.push(c);
    else if (ts >= weekAgo) groups.week.push(c);
    else groups.older.push(c);
  });
  return ['today', 'week', 'older'].map((k) => [k, groups[k]]).filter(([, list]) => list.length);
}

export default function Sidebar({
  open = false,
  conversations,
  currentConversationId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  currentView,
  onViewChange,
  isConfigured,
  isAdmin,
  onOpenAdvanced,
  advancedMode,
}) {
  const [deleteConfirm, setDeleteConfirm] = useState(null);
  const [query, setQuery] = useState('');
  const { t, i18n } = useTranslation();
  const isMobile = useIsMobile();

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter((c) => (c.title || '').toLowerCase().includes(q));
  }, [conversations, query]);

  const formatWhen = (iso) => {
    if (!iso) return '';
    const d = new Date(iso);
    const sameDay = new Date().toDateString() === d.toDateString();
    return sameDay
      ? d.toLocaleTimeString(i18n.language, { hour: '2-digit', minute: '2-digit' })
      : d.toLocaleDateString(i18n.language, { day: 'numeric', month: 'short' });
  };

  const handleDeleteClick = (e, convId) => {
    e.stopPropagation();
    if (deleteConfirm === convId) {
      onDeleteConversation(convId);
      setDeleteConfirm(null);
    } else {
      setDeleteConfirm(convId);
      setTimeout(() => setDeleteConfirm(null), 3000);
    }
  };

  const getModeLabel = (mode) => {
    switch (mode) {
      case 'openrouter': return 'OpenRouter';
      case 'lmstudio': return 'LM Studio';
      case 'hybrid': return 'Hybrid';
      default: return 'OpenRouter';
    }
  };

  const getModeColor = (mode) => {
    switch (mode) {
      case 'openrouter': return '#4a90e2';
      case 'lmstudio': return '#7c3aed';
      case 'hybrid': return '#f39c12';
      default: return '#4a90e2';
    }
  };

  return (
    <div className={`sidebar ${open ? 'open' : ''}`} data-testid="sidebar">
      {/* Mobile: large-title "Historique" screen with search. */}
      <div className="m-history-head">
        <div className="m-history-titlerow">
          <h2 className="m-history-title">{t('tabs.history')}</h2>
          <button
            type="button"
            className="m-history-new"
            onClick={onNewConversation}
            aria-label={t('tabs.new')}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M12 5v14M5 12h14" /></svg>
          </button>
        </div>
        <label className="m-search">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="11" cy="11" r="6.5" /><path d="M20 20l-4.2-4.2" /></svg>
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t('sidebar.search')}
            aria-label={t('sidebar.search')}
            data-testid="history-search"
          />
        </label>
      </div>

      <div className="sidebar-header">
        <h1>{t('brand')}</h1>
        <div className="header-status-row">
          <div className="config-status">
            <span className={`status-dot ${isConfigured ? 'configured' : 'not-configured'}`}></span>
            <span>{isConfigured ? t('sidebar.ready') : t('sidebar.notConfigured')}</span>
          </div>
          {advancedMode && (
            <button 
              className="mode-badge"
              style={{ background: getModeColor(advancedMode) }}
              onClick={onOpenAdvanced}
              title={t('sidebar.modeTitle')}
              data-testid="mode-badge"
            >
              {getModeLabel(advancedMode)}
            </button>
          )}
        </div>
      </div>

      <button 
        className="new-conversation-btn" 
        onClick={onNewConversation}
        data-testid="btn-new-conversation"
      >
        {t('sidebar.newConversation')}
      </button>

      <div className="sidebar-nav">
        <button
          className={`nav-btn ${currentView === 'chat' ? 'active' : ''}`}
          onClick={() => onViewChange('chat')}
          data-testid="nav-chat"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
          </svg>
          {t('sidebar.chat')}
        </button>
        <button
          className={`nav-btn ${currentView === 'settings' ? 'active' : ''}`}
          onClick={() => onViewChange('settings')}
          data-testid="nav-settings"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="3"></circle>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
          </svg>
          {t('sidebar.settings')}
        </button>
        {isAdmin && (
          <button
            className="nav-btn advanced-btn"
            onClick={onOpenAdvanced}
            data-testid="nav-advanced"
            title={t('sidebar.advancedTitle')}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <line x1="4" y1="21" x2="4" y2="14"></line>
              <line x1="4" y1="10" x2="4" y2="3"></line>
              <line x1="12" y1="21" x2="12" y2="12"></line>
              <line x1="12" y1="8" x2="12" y2="3"></line>
              <line x1="20" y1="21" x2="20" y2="16"></line>
              <line x1="20" y1="12" x2="20" y2="3"></line>
              <line x1="1" y1="14" x2="7" y2="14"></line>
              <line x1="9" y1="8" x2="15" y2="8"></line>
              <line x1="17" y1="16" x2="23" y2="16"></line>
            </svg>
          </button>
        )}
      </div>

      <div className="conversation-list">
        <div className="list-header">{t('sidebar.conversations')}</div>
        {conversations.length === 0 ? (
          <div className="no-conversations">{t('sidebar.noConversations')}</div>
        ) : isMobile ? (
          filtered.length === 0 ? (
            <div className="no-conversations">{t('sidebar.noMatch', { query })}</div>
          ) : (
            groupByAge(filtered).map(([key, list]) => (
              <section className="m-history-group" key={key}>
                <h3 className="m-history-group-title">{t(`sidebar.group.${key}`)}</h3>
                <div className="m-history-card">
                  {list.map(renderItem)}
                </div>
              </section>
            ))
          )
        ) : (
          conversations.map(renderItem)
        )}
      </div>
    </div>
  );

  function renderItem(conv) {
    return (
      <div
        key={conv.id}
        className={`conversation-item ${
          conv.id === currentConversationId && currentView === 'chat' ? 'active' : ''
        }`}
        onClick={() => onSelectConversation(conv.id)}
        data-testid={`conversation-${conv.id}`}
      >
        <div className="conversation-content">
          <div className="conversation-title">
            {conv.title || t('sidebar.newConversationTitle')}
          </div>
          <div className="conversation-meta">
            {t('sidebar.messages', { count: conv.message_count })}
          </div>
          <div className="m-conversation-when">{formatWhen(conv.created_at)}</div>
        </div>
        <button
          className={`delete-btn ${deleteConfirm === conv.id ? 'confirm' : ''}`}
          onClick={(e) => handleDeleteClick(e, conv.id)}
          title={deleteConfirm === conv.id ? t('sidebar.deleteConfirmTitle') : t('sidebar.deleteTitle')}
          aria-label={deleteConfirm === conv.id ? t('sidebar.deleteConfirmTitle') : t('sidebar.deleteTitle')}
          data-testid={`delete-${conv.id}`}
        >
          {deleteConfirm === conv.id ? '✓' : '×'}
        </button>
      </div>
    );
  }
}
