import { useState, useEffect, useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import AppHeader from '../components/AppHeader';
import { adminApi, promptPerfectApi } from '../api';
import './Admin.css';

function useToast() {
  const [toast, setToast] = useState(null);
  const show = (message, type = 'info') => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 4000);
  };
  return [toast, show];
}

/* ===================== Models tab ===================== */
function ModelsTab({ showToast }) {
  const [data, setData] = useState({ council_models: [], chairman_model: '' });
  const [newModel, setNewModel] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => setData(await adminApi.getModels()), []);
  useEffect(() => { load(); }, [load]);

  const add = async () => {
    if (!newModel.trim()) return;
    setBusy(true);
    try {
      await adminApi.addModel(newModel.trim());
      setNewModel('');
      await load();
      showToast('Modèle ajouté et validé', 'success');
    } catch (err) {
      showToast(err.message || 'Modèle invalide', 'error');
    } finally { setBusy(false); }
  };

  const remove = async (m) => {
    if (!window.confirm(`Supprimer le modèle ${m} ?`)) return;
    try { await adminApi.deleteModel(m); await load(); showToast('Modèle supprimé', 'success'); }
    catch (err) { showToast(err.message, 'error'); }
  };

  const setChairman = async (m) => {
    try { await adminApi.setChairman(m); await load(); showToast('Chairman mis à jour', 'success'); }
    catch (err) { showToast(err.message, 'error'); }
  };

  return (
    <div className="tab-content" data-testid="admin-models-tab">
      <h2>Modèles du Council</h2>
      <div className="add-model-row">
        <input
          placeholder="ex. anthropic/claude-sonnet-4.5"
          value={newModel}
          onChange={(e) => setNewModel(e.target.value)}
          data-testid="add-model-input"
        />
        <button onClick={add} disabled={busy} data-testid="add-model-button">
          {busy ? 'Validation…' : 'Valider & ajouter'}
        </button>
      </div>
      <table className="admin-table">
        <thead><tr><th>Modèle</th><th>Chairman</th><th></th></tr></thead>
        <tbody>
          {data.council_models.map((m) => (
            <tr key={m} data-testid={`model-row-${m}`}>
              <td className="mono">{m}</td>
              <td>
                <input
                  type="radio"
                  name="chairman"
                  checked={data.chairman_model === m}
                  onChange={() => setChairman(m)}
                  data-testid={`chairman-radio-${m}`}
                />
              </td>
              <td>
                <button className="icon-btn danger" onClick={() => remove(m)} data-testid={`delete-model-${m}`}>🗑</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="hint">Les changements prennent effet immédiatement. Minimum 2 modèles requis.</p>
    </div>
  );
}

/* ===================== Users tab ===================== */
function UsersTab({ showToast }) {
  const [users, setUsers] = useState([]);
  const [search, setSearch] = useState('');

  const load = useCallback(async (q = '') => {
    const res = await adminApi.listUsers(q);
    setUsers(res.users || []);
  }, []);
  useEffect(() => { load(); }, [load]);

  const toggleActive = async (u) => {
    try { await adminApi.updateUser(u.id, { is_active: !u.is_active }); await load(search); }
    catch (err) { showToast(err.message, 'error'); }
  };
  const toggleRole = async (u) => {
    try { await adminApi.updateUser(u.id, { role: u.role === 'admin' ? 'user' : 'admin' }); await load(search); }
    catch (err) { showToast(err.message, 'error'); }
  };
  const adjust = async (u) => {
    const amountStr = window.prompt('Ajustement de crédits (nombre, négatif pour retirer) :', '');
    if (amountStr === null) return;
    const amount = parseInt(amountStr, 10);
    if (!amount) return;
    const reason = window.prompt('Motif :', 'Ajustement admin') || 'Ajustement admin';
    try { await adminApi.adjustCredits(u.id, amount, reason); await load(search); showToast('Crédits ajustés', 'success'); }
    catch (err) { showToast(err.message, 'error'); }
  };

  return (
    <div className="tab-content" data-testid="admin-users-tab">
      <h2>Utilisateurs</h2>
      <div className="search-row">
        <input
          placeholder="Rechercher par email…"
          value={search}
          onChange={(e) => { setSearch(e.target.value); load(e.target.value); }}
          data-testid="user-search-input"
        />
      </div>
      <table className="admin-table">
        <thead>
          <tr><th>Email</th><th>Nom</th><th>Rôle</th><th>Crédits</th><th>Requêtes</th><th>Dernière connexion</th><th>Statut</th><th>Actions</th></tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id} data-testid={`user-row-${u.email}`}>
              <td>{u.email}</td>
              <td>{u.display_name || '—'}</td>
              <td><span className={`role-badge role-${u.role}`}>{u.role}</span></td>
              <td>{u.credits}</td>
              <td>{u.request_count}</td>
              <td>{u.last_login_at ? new Date(u.last_login_at).toLocaleDateString('fr-CA') : '—'}</td>
              <td>{u.is_active ? <span className="status-ok">Actif</span> : <span className="status-off">Désactivé</span>}</td>
              <td className="actions-cell">
                <button className="mini-btn" onClick={() => adjust(u)} data-testid={`adjust-credits-${u.email}`}>± Crédits</button>
                <button className="mini-btn" onClick={() => toggleActive(u)} data-testid={`toggle-active-${u.email}`}>{u.is_active ? 'Désactiver' : 'Activer'}</button>
                <button className="mini-btn" onClick={() => toggleRole(u)} data-testid={`toggle-role-${u.email}`}>{u.role === 'admin' ? 'Rétrograder' : 'Promouvoir'}</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ===================== Pricing tab ===================== */
function PricingTab({ showToast }) {
  const [packs, setPacks] = useState([]);
  const [cost, setCost] = useState({ standard: 10, vision: 15 });
  const [freeCfg, setFreeCfg] = useState({ enabled: false, pack_id: 'decouverte', max_credits: 40 });

  const load = useCallback(async () => {
    const s = await adminApi.getSettings();
    setPacks(s.credit_packs || []);
    setCost(s.request_cost || { standard: 10, vision: 15 });
    setFreeCfg({ enabled: false, pack_id: 'decouverte', max_credits: 40, ...(s.free_discovery || {}) });
  }, []);
  useEffect(() => { load(); }, [load]);

  const updatePack = (idx, field, value) => {
    setPacks((prev) => prev.map((p, i) => i === idx ? { ...p, [field]: field === 'name' ? value : Number(value) } : p));
  };

  const savePacks = async () => {
    try { await adminApi.updateSetting('credit_packs', packs); showToast('Packs enregistrés', 'success'); }
    catch (err) { showToast(err.message, 'error'); }
  };
  const saveCost = async () => {
    try { await adminApi.updateSetting('request_cost', { standard: Number(cost.standard), vision: Number(cost.vision) }); showToast('Coûts enregistrés', 'success'); }
    catch (err) { showToast(err.message, 'error'); }
  };

  const saveFree = async () => {
    try {
      const saved = await adminApi.updateSetting('free_discovery', {
        enabled: !!freeCfg.enabled,
        pack_id: freeCfg.pack_id,
        max_credits: Math.max(0, parseInt(freeCfg.max_credits, 10) || 0),
      });
      if (saved && saved.value) setFreeCfg(saved.value);
      showToast('Pack gratuit enregistré', 'success');
    } catch (err) { showToast(err.message, 'error'); }
  };

  return (
    <div className="tab-content" data-testid="admin-pricing-tab">
      <h2>Tarification</h2>
      <h3>Packs de crédits</h3>
      <table className="admin-table">
        <thead><tr><th>ID</th><th>Nom</th><th>Prix (CAD)</th><th>Crédits</th></tr></thead>
        <tbody>
          {packs.map((p, i) => (
            <tr key={p.id}>
              <td className="mono">{p.id}</td>
              <td><input value={p.name} onChange={(e) => updatePack(i, 'name', e.target.value)} data-testid={`pack-name-${p.id}`} /></td>
              <td><input type="number" value={p.price_cad} onChange={(e) => updatePack(i, 'price_cad', e.target.value)} data-testid={`pack-price-${p.id}`} /></td>
              <td><input type="number" value={p.credits} onChange={(e) => updatePack(i, 'credits', e.target.value)} data-testid={`pack-credits-${p.id}`} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <button className="save-btn" onClick={savePacks} data-testid="save-packs-button">Enregistrer les packs</button>

      <h3 style={{ marginTop: 32 }}>Coût par requête</h3>
      <div className="cost-row">
        <label>Standard <input type="number" value={cost.standard} onChange={(e) => setCost({ ...cost, standard: e.target.value })} data-testid="cost-standard-input" /></label>
        <label>Vision (images) <input type="number" value={cost.vision} onChange={(e) => setCost({ ...cost, vision: e.target.value })} data-testid="cost-vision-input" /></label>
      </div>
      <button className="save-btn" onClick={saveCost} data-testid="save-cost-button">Enregistrer les coûts</button>

      <h3 style={{ marginTop: 32 }}>Pack découverte gratuit</h3>
      <p className="free-pack-help">
        Coché : le pack choisi s'obtient sans PayPal, jusqu'à ce que l'utilisateur ait reçu
        le plafond de crédits gratuits. Au-delà, le pack redevient payant via PayPal.
      </p>
      <div className="cost-row free-pack-row">
        <label className="free-pack-toggle">
          <input type="checkbox" checked={!!freeCfg.enabled}
            onChange={(e) => setFreeCfg({ ...freeCfg, enabled: e.target.checked })}
            data-testid="free-pack-enabled" />
          Activer le pack gratuit
        </label>
        <label>Pack
          <select value={freeCfg.pack_id} onChange={(e) => setFreeCfg({ ...freeCfg, pack_id: e.target.value })}
            data-testid="free-pack-id">
            {packs.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.id})</option>)}
            {!packs.some((p) => p.id === freeCfg.pack_id) && <option value={freeCfg.pack_id}>{freeCfg.pack_id}</option>}
          </select>
        </label>
        <label>Plafond de crédits gratuits par utilisateur
          <input type="number" min="0" value={freeCfg.max_credits}
            onChange={(e) => setFreeCfg({ ...freeCfg, max_credits: e.target.value })}
            data-testid="free-pack-max" />
        </label>
      </div>
      <button className="save-btn" onClick={saveFree} data-testid="save-free-pack-button">Enregistrer le pack gratuit</button>

      <ChariowAdminSection packs={packs} showToast={showToast} />
    </div>
  );
}

/* ===================== Chariow (v46) ===================== */
const CHARIOW_STATUS_LABELS = {
  initiated: 'Démarré', awaiting_payment: 'En attente', credited: 'Crédité', failed: 'Échoué',
  abandoned: 'Abandonné', amount_mismatch: 'Montant incorrect', error: 'Erreur',
};

function ChariowAdminSection({ packs, showToast }) {
  const [cfg, setCfg] = useState({ enabled: false, currency: 'XOF', default_country_code: 'BF', products: {} });
  const [checkouts, setCheckouts] = useState([]);
  const [env, setEnv] = useState(null);

  const load = useCallback(async () => {
    const s = await adminApi.getSettings();
    setCfg({ enabled: false, currency: 'XOF', default_country_code: 'BF', products: {}, ...(s.chariow || {}) });
    try {
      const res = await adminApi.chariowCheckouts();
      setCheckouts(res.checkouts || []);
      setEnv(res.env || null);
    } catch { /* listing is optional */ }
  }, []);
  useEffect(() => { load(); }, [load]);

  const setProduct = (packId, field, value) => {
    setCfg((prev) => ({
      ...prev,
      products: { ...prev.products, [packId]: { ...(prev.products[packId] || {}), [field]: value } },
    }));
  };

  const save = async () => {
    try {
      const products = {};
      Object.entries(cfg.products || {}).forEach(([id, p]) => {
        products[id] = { product_id: (p.product_id || '').trim(), price: Number(p.price) || 0 };
      });
      const saved = await adminApi.updateSetting('chariow', { ...cfg, products });
      if (saved && saved.value) setCfg(saved.value);
      showToast('Configuration Chariow enregistrée', 'success');
    } catch (err) { showToast(err.message, 'error'); }
  };

  const reconcile = async (ref) => {
    try {
      const res = await adminApi.chariowReconcile(ref);
      showToast(`Vérification : ${CHARIOW_STATUS_LABELS[res.status] || res.status}`, res.status === 'credited' ? 'success' : 'info');
      await load();
    } catch (err) { showToast(err.message, 'error'); }
  };

  return (
    <div data-testid="admin-chariow-section">
      <h3 style={{ marginTop: 32 }}>Paiement Chariow (Mobile Money / carte)</h3>
      <p className="free-pack-help">
        S'ajoute à PayPal. Chaque pack est relié à un produit « Licence » publié dans la boutique Chariow ;
        le prix doit être identique à celui de Chariow, sinon l'achat n'est pas crédité.
        Clés : variables d'environnement <code>CHARIOW_API_KEY</code> et <code>CHARIOW_PULSE_SECRET</code>.
      </p>
      {env && (
        <p className="free-pack-help" data-testid="chariow-env">
          Clé API : {env.api_key ? '✅ définie' : '❌ manquante'} · Secret Pulse : {env.pulse_secret ? '✅ défini' : '❌ manquant'}
          {' '}· APP_BASE_URL : {env.app_base_url || '(URL de la requête)'}
        </p>
      )}
      <div className="cost-row free-pack-row">
        <label className="free-pack-toggle">
          <input type="checkbox" checked={!!cfg.enabled} onChange={(e) => setCfg({ ...cfg, enabled: e.target.checked })}
            data-testid="chariow-enabled" />
          Activer Chariow
        </label>
        <label>Devise <input value={cfg.currency} maxLength={3} onChange={(e) => setCfg({ ...cfg, currency: e.target.value.toUpperCase() })} data-testid="chariow-currency" /></label>
        <label>Pays par défaut <input value={cfg.default_country_code} maxLength={2} onChange={(e) => setCfg({ ...cfg, default_country_code: e.target.value.toUpperCase() })} data-testid="chariow-country-default" /></label>
      </div>
      <table className="admin-table">
        <thead><tr><th>Pack</th><th>ID produit Chariow</th><th>Prix ({cfg.currency})</th></tr></thead>
        <tbody>
          {packs.map((p) => (
            <tr key={p.id}>
              <td>{p.name} <span className="mono">({p.id})</span></td>
              <td><input className="mono" placeholder="prd_… (vide = PayPal seulement)" value={cfg.products?.[p.id]?.product_id || ''}
                onChange={(e) => setProduct(p.id, 'product_id', e.target.value)} data-testid={`chariow-product-${p.id}`} /></td>
              <td><input type="number" min="0" value={cfg.products?.[p.id]?.price ?? ''}
                onChange={(e) => setProduct(p.id, 'price', e.target.value)} data-testid={`chariow-price-${p.id}`} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <button className="save-btn" onClick={save} data-testid="save-chariow-button">Enregistrer Chariow</button>

      <h3 style={{ marginTop: 32 }}>Paiements Chariow récents</h3>
      {checkouts.length === 0 ? <p className="free-pack-help">Aucun paiement Chariow pour le moment.</p> : (
        <div style={{ overflowX: 'auto' }}>
        <table className="admin-table" data-testid="chariow-checkouts" style={{ fontSize: 13 }}>
          <thead><tr><th>Date</th><th>Utilisateur</th><th>Pack</th><th>Vente</th><th>Statut</th><th>Détail</th><th></th></tr></thead>
          <tbody>
            {checkouts.map((c) => (
              <tr key={c.ref}>
                <td style={{ whiteSpace: 'nowrap' }}>{new Date(c.created_at).toLocaleString('fr-CA', { dateStyle: 'short', timeStyle: 'short' })}</td>
                <td>{c.email}</td>
                <td>{c.pack_id} · {c.expected_amount} {c.currency}{c.source === 'store' ? ' · boutique' : ''}</td>
                <td className="mono">{c.sale_id || '—'}</td>
                <td>{CHARIOW_STATUS_LABELS[c.status] || c.status}</td>
                <td title={c.detail || ''} style={{ maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{c.detail || ''}</td>
                <td>{c.sale_id && c.status !== 'credited' && (
                  <button className="save-btn" onClick={() => reconcile(c.ref)} data-testid={`chariow-reconcile-${c.ref}`}>Vérifier</button>
                )}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
    </div>
  );
}

/* ===================== Stats tab ===================== */
function StatsTab() {
  const [stats, setStats] = useState(null);
  useEffect(() => { adminApi.stats().then(setStats); }, []);
  if (!stats) return <div className="tab-content">Chargement…</div>;
  const cards = [
    { label: 'Revenus totaux', value: `${stats.total_revenue_cad} CAD` },
    { label: 'Crédits achetés', value: stats.credits_purchased },
    { label: 'Crédits consommés', value: stats.credits_consumed },
    { label: 'Utilisateurs actifs', value: stats.active_users },
    { label: 'Requêtes (7j)', value: stats.requests_7d },
    { label: 'Requêtes (30j)', value: stats.requests_30d },
  ];
  return (
    <div className="tab-content" data-testid="admin-stats-tab">
      <h2>Statistiques</h2>
      <div className="stats-grid">
        {cards.map((c) => (
          <div className="stat-card" key={c.label} data-testid={`stat-${c.label}`}>
            <div className="stat-value">{c.value}</div>
            <div className="stat-label">{c.label}</div>
          </div>
        ))}
      </div>
      <h3>50 dernières transactions</h3>
      <table className="admin-table">
        <thead><tr><th>Date</th><th>Utilisateur</th><th>Type</th><th>Montant</th><th>Solde</th></tr></thead>
        <tbody>
          {stats.recent_transactions.map((t) => (
            <tr key={t.id}>
              <td>{new Date(t.created_at).toLocaleString('fr-CA')}</td>
              <td>{t.email || '—'}</td>
              <td>{t.kind}</td>
              <td className={t.amount >= 0 ? 'amt-pos' : 'amt-neg'}>{t.amount >= 0 ? '+' : ''}{t.amount}</td>
              <td>{t.balance_after}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ===================== OpenRouter tab ===================== */
function fmtUsd(v) {
  if (v === null || v === undefined) return '—';
  const n = Number(v);
  if (Number.isNaN(n)) return '—';
  if (n === 0) return '$0.00';
  if (n < 0.01) return `$${n.toFixed(6)}`;
  return `$${n.toFixed(4)}`;
}

function OpenRouterTab({ showToast }) {
  const { t } = useTranslation();
  const [status, setStatus] = useState(null);
  const [cost, setCost] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (refresh = false) => {
    try {
      const [s, c] = await Promise.all([
        adminApi.openrouterKeyStatus(refresh),
        adminApi.openrouterCostSummary(),
      ]);
      setStatus(s);
      setCost(c);
    } catch (err) {
      showToast(err.message || t('admin.or.loadFailed'), 'error');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [showToast, t]);

  useEffect(() => { load(false); }, [load]);

  const onRefresh = () => { setRefreshing(true); load(true); };

  if (loading) return <div className="tab-content" data-testid="admin-openrouter-tab">{t('credits.loading')}</div>;

  const notConfigured = status && status.configured === false;
  const invalid = status && status.configured && status.valid === false;
  const valid = status && status.valid === true;

  const keyCards = valid ? [
    { label: t('admin.or.usage'), value: fmtUsd(status.usage), testid: 'or-usage' },
    { label: t('admin.or.limit'), value: status.limit === null || status.limit === undefined ? t('admin.or.unlimited') : fmtUsd(status.limit), testid: 'or-limit' },
    { label: t('admin.or.remaining'), value: status.limit_remaining === null || status.limit_remaining === undefined ? '—' : fmtUsd(status.limit_remaining), testid: 'or-remaining' },
    { label: t('admin.or.freeTier'), value: status.is_free_tier ? t('admin.or.yes') : t('admin.or.no'), testid: 'or-free-tier' },
  ] : [];

  const costCards = cost ? [
    { label: t('admin.or.totalCost'), value: fmtUsd(cost.total_cost), testid: 'cost-total' },
    { label: t('admin.or.lastRun'), value: cost.last_run ? fmtUsd(cost.last_run.total_cost) : '—', testid: 'cost-last-run' },
    { label: t('admin.or.runs'), value: cost.total_runs ?? 0, testid: 'cost-runs' },
  ] : [];

  return (
    <div className="tab-content" data-testid="admin-openrouter-tab">
      <div className="or-header">
        <h2>{t('admin.or.heading')}</h2>
        <button className="mini-btn" onClick={onRefresh} disabled={refreshing} data-testid="or-refresh-button">
          {refreshing ? t('admin.or.refreshing') : t('admin.or.refresh')}
        </button>
      </div>

      <h3>{t('admin.or.keyStatus')}</h3>
      {notConfigured && (
        <div className="or-empty" data-testid="or-not-configured">
          {t('admin.or.notConfigured')}
        </div>
      )}
      {invalid && (
        <div className="or-empty or-invalid" data-testid="or-invalid">
          {t('admin.or.invalid', { error: status.error || 'invalid_key' })}
        </div>
      )}
      {valid && (
        <>
          <div className="stats-grid">
            {keyCards.map((c) => (
              <div className="stat-card" key={c.testid} data-testid={`stat-${c.testid}`}>
                <div className="stat-value">{c.value}</div>
                <div className="stat-label">{c.label}</div>
              </div>
            ))}
          </div>
          {status.limit !== null && status.limit !== undefined && status.usage_percent !== null && status.usage_percent !== undefined && (
            <div className="or-usage-bar-wrap" data-testid="or-usage-bar">
              <div className="or-usage-bar-track">
                <div
                  className="or-usage-bar-fill"
                  style={{ width: `${Math.min(100, status.usage_percent)}%` }}
                />
              </div>
              <span className="or-usage-bar-label">{t('admin.or.used', { percent: status.usage_percent })}</span>
            </div>
          )}
        </>
      )}

      <h3 style={{ marginTop: 28 }}>{t('admin.or.appCosts')}</h3>
      <div className="stats-grid">
        {costCards.map((c) => (
          <div className="stat-card" key={c.testid} data-testid={`stat-${c.testid}`}>
            <div className="stat-value">{c.value}</div>
            <div className="stat-label">{c.label}</div>
          </div>
        ))}
      </div>

      <h3 style={{ marginTop: 24 }}>{t('admin.or.perModel')}</h3>
      {cost && cost.per_model && cost.per_model.length > 0 ? (
        <table className="admin-table" data-testid="or-cost-per-model">
          <thead><tr><th>{t('admin.or.colModel')}</th><th>{t('admin.or.colCost')}</th><th>{t('admin.or.colTokens')}</th></tr></thead>
          <tbody>
            {cost.per_model.map((m) => (
              <tr key={m.model} data-testid={`or-model-row-${m.model}`}>
                <td className="mono">{m.model}</td>
                <td>{fmtUsd(m.cost)}</td>
                <td>{m.tokens?.toLocaleString?.() ?? m.tokens}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="or-empty" data-testid="or-no-cost">
          {t('admin.or.noCost')}
        </div>
      )}
    </div>
  );
}

/* ===================== PromptParfait tab ===================== */
const PP_DEFAULTS = {
  enabled: true, model: 'openrouter/free', fallback_models: [], rate_limit_per_hour: 10,
  max_input_chars: 6000, timeout_seconds: 60, deny_data_collection: false, themes_override: null,
};

function PromptPerfectTab({ showToast }) {
  const [cfg, setCfg] = useState(PP_DEFAULTS);
  const [fallbacks, setFallbacks] = useState('');
  const [themesText, setThemesText] = useState('');
  const [usingDefaults, setUsingDefaults] = useState(true);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const [all, defs] = await Promise.all([adminApi.getSettings(), promptPerfectApi.defaultThemes()]);
      const c = { ...PP_DEFAULTS, ...(all.prompt_perfect || {}) };
      setCfg(c);
      setFallbacks((c.fallback_models || []).join(', '));
      setUsingDefaults(!c.themes_override);
      setThemesText(JSON.stringify(c.themes_override || defs.themes, null, 2));
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  // Load once: showToast changes identity on every toast, which would otherwise
  // reload the tab and wipe the admin's unsaved theme edits.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, []);

  const save = async (themesOverride) => {
    try {
      const saved = await adminApi.updateSetting('prompt_perfect', {
        ...cfg,
        fallback_models: fallbacks.split(',').map((x) => x.trim()).filter(Boolean),
        themes_override: themesOverride,
      });
      const v = saved.value;
      setCfg(v);
      setFallbacks((v.fallback_models || []).join(', '));
      setUsingDefaults(!v.themes_override);
      if (v.themes_override) setThemesText(JSON.stringify(v.themes_override, null, 2));
      showToast('PromptParfait enregistré', 'success');
      return true;
    } catch (err) { showToast(err.message, 'error'); return false; }
  };

  const saveSettings = () => save(cfg.themes_override || null);

  const saveThemes = () => {
    let parsed;
    try { parsed = JSON.parse(themesText); } catch { showToast('JSON des thèmes invalide', 'error'); return; }
    if (!Array.isArray(parsed) || parsed.length === 0) { showToast('La liste de thèmes doit être un tableau non vide', 'error'); return; }
    save(parsed);
  };

  const resetThemes = async () => {
    if (await save(null)) load();
  };

  if (loading) return <div className="tab-content">Chargement…</div>;

  return (
    <div className="tab-content" data-testid="admin-pp-tab">
      <h2>PromptParfait</h2>
      <p className="free-pack-help">
        Bouton ✨ dans la zone de saisie : un modèle OpenRouter réécrit la requête de l'utilisateur en prompt
        optimisé pour le conseil (réponses indépendantes → classement anonyme → synthèse du président).
        L'utilisateur corrige le résultat puis l'envoie au conseil normalement (crédits habituels).
        PromptParfait lui-même ne consomme pas de crédits.
      </p>

      <div className="cost-row free-pack-row">
        <label className="free-pack-toggle">
          <input type="checkbox" checked={!!cfg.enabled}
            onChange={(e) => setCfg({ ...cfg, enabled: e.target.checked })} data-testid="pp-admin-enabled" />
          Activer PromptParfait
        </label>
        <label>Modèle OpenRouter
          <input value={cfg.model} onChange={(e) => setCfg({ ...cfg, model: e.target.value })}
            style={{ width: 230 }} data-testid="pp-admin-model" />
        </label>
        <label>Modèles de secours (gratuits, séparés par des virgules)
          <input value={fallbacks} onChange={(e) => setFallbacks(e.target.value)}
            placeholder="ex. qwen/qwen3.8-27b:free" style={{ width: 300 }} data-testid="pp-admin-fallbacks" />
        </label>
      </div>
      <div className="cost-row free-pack-row">
        <label>Améliorations par utilisateur et par heure
          <input type="number" min="0" value={cfg.rate_limit_per_hour}
            onChange={(e) => setCfg({ ...cfg, rate_limit_per_hour: e.target.value })} data-testid="pp-admin-limit" />
        </label>
        <label>Longueur max. de la requête (caractères)
          <input type="number" min="200" value={cfg.max_input_chars}
            onChange={(e) => setCfg({ ...cfg, max_input_chars: e.target.value })} />
        </label>
        <label>Délai max. (secondes)
          <input type="number" min="10" value={cfg.timeout_seconds}
            onChange={(e) => setCfg({ ...cfg, timeout_seconds: e.target.value })} />
        </label>
        <label className="free-pack-toggle">
          <input type="checkbox" checked={!!cfg.deny_data_collection}
            onChange={(e) => setCfg({ ...cfg, deny_data_collection: e.target.checked })} data-testid="pp-admin-deny" />
          Refuser les fournisseurs qui conservent ou entraînent sur les données
        </label>
      </div>
      <p className="free-pack-help">
        Confidentialité : beaucoup de modèles gratuits conservent les requêtes ou s'en servent pour l'entraînement.
        La case ci-dessus les exclut (data_collection = deny), mais réduit le choix de modèles : si aucun ne
        correspond, l'utilisateur verra « aucun modèle disponible ». Sans la case, la fenêtre avertit
        l'utilisateur de ne pas y mettre de données confidentielles. Limite OpenRouter des modèles gratuits :
        20 requêtes/minute pour tout le compte (l'application en garde 15 par minute pour tous les utilisateurs).
      </p>
      <button className="save-btn" onClick={saveSettings} data-testid="pp-admin-save">Enregistrer les réglages</button>

      <h3 style={{ marginTop: 32 }}>Thèmes {usingDefaults ? '(liste par défaut)' : '(liste personnalisée)'}</h3>
      <p className="free-pack-help">
        Chaque thème : id, emoji, group (general, science, tech, business, finance, society, creative, life),
        label (fr, en) et guidance (consignes d'ingénierie de prompt, en anglais, invisibles pour l'utilisateur).
      </p>
      <textarea className="pp-admin-themes" value={themesText} onChange={(e) => setThemesText(e.target.value)}
        rows={18} spellCheck={false} data-testid="pp-admin-themes" />
      <div style={{ display: 'flex', gap: 12, marginTop: 12 }}>
        <button className="save-btn" onClick={saveThemes} data-testid="pp-admin-save-themes">Enregistrer les thèmes</button>
        <button className="save-btn pp-admin-reset" onClick={resetThemes} data-testid="pp-admin-reset-themes">
          Revenir aux thèmes par défaut
        </button>
      </div>
    </div>
  );
}

/* ===================== Shell ===================== */
export default function Admin() {
  const { t } = useTranslation();
  const [tab, setTab] = useState('models');
  const [toast, showToast] = useToast();
  const tabs = [
    { id: 'models', label: t('admin.tabs.models') },
    { id: 'users', label: t('admin.tabs.users') },
    { id: 'pricing', label: t('admin.tabs.pricing') },
    { id: 'openrouter', label: t('admin.tabs.openrouter') },
    { id: 'promptperfect', label: t('admin.tabs.promptPerfect') },
    { id: 'stats', label: t('admin.tabs.stats') },
  ];
  return (
    <div className="page-shell">
      <AppHeader />
      <main className="admin-main" data-testid="admin-page">
        <div className="admin-tabs">
          {tabs.map((tb) => (
            <button
              key={tb.id}
              className={`admin-tab ${tab === tb.id ? 'active' : ''}`}
              onClick={() => setTab(tb.id)}
              data-testid={`admin-tab-${tb.id}`}
            >{tb.label}</button>
          ))}
        </div>
        {tab === 'models' && <ModelsTab showToast={showToast} />}
        {tab === 'users' && <UsersTab showToast={showToast} />}
        {tab === 'pricing' && <PricingTab showToast={showToast} />}
        {tab === 'openrouter' && <OpenRouterTab showToast={showToast} />}
        {tab === 'promptperfect' && <PromptPerfectTab showToast={showToast} />}
        {tab === 'stats' && <StatsTab />}
      </main>
      {toast && <div className={`toast toast-${toast.type}`} data-testid="toast-notification">{toast.message}</div>}
    </div>
  );
}
