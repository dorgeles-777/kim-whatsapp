import {useEffect, useMemo, useState} from 'react';
import {api, tokenStore, type KimRequest, type Overview, type Status} from './lib/api';
import './style.css';

const STATUS_LABELS: Record<Status, string> = {
  PENDING: 'En attente',
  IN_REVIEW: 'En cours',
  APPROVED: 'Validée',
  REJECTED: 'Refusée',
  CONTACTED: 'Recontacté',
};

const TYPE_LABELS: Record<string, string> = {
  room: 'Salle',
  activity: 'Activité',
  partnership: 'Partenariat',
  contact: 'Contact',
};

function Login({onSuccess}: {onSuccess: () => void}) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const result = await api.login(username, password);
      tokenStore.set(result.token);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Connexion impossible');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-shell">
      <form className="login-card" onSubmit={submit}>
        <div className="brand-mark">K</div>
        <h1>KIM · Administration</h1>
        <p>Centre Sportif, Culturel et des TIC Ivoiro-Coréen</p>
        <label>
          Identifiant
          <input value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" required />
        </label>
        <label>
          Mot de passe
          <input
            type="password"
            value={password}
            onChange={e => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        {error && <p className="error">{error}</p>}
        <button className="primary" disabled={busy}>
          {busy ? 'Connexion…' : 'Se connecter'}
        </button>
      </form>
    </div>
  );
}

function Stat({label, value, accent}: {label: string; value: number; accent?: boolean}) {
  return (
    <div className={`stat${accent ? ' stat-accent' : ''}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

export default function App() {
  const [authenticated, setAuthenticated] = useState(Boolean(tokenStore.get()));
  const [overview, setOverview] = useState<Overview | null>(null);
  const [requests, setRequests] = useState<KimRequest[]>([]);
  const [filter, setFilter] = useState('');
  const [error, setError] = useState('');
  const [toast, setToast] = useState('');
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);

  async function refresh() {
    try {
      const [summary, list] = await Promise.all([api.overview(), api.requests()]);
      setOverview(summary);
      setRequests(list);
      setError('');
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Chargement impossible';
      if (message.includes('Session expirée')) setAuthenticated(false);
      setError(message);
    }
  }

  useEffect(() => {
    if (!authenticated) return;
    refresh();
    api.health().then(setHealth).catch(() => setHealth(null));
  }, [authenticated]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(''), 3000);
    return () => clearTimeout(timer);
  }, [toast]);

  const filtered = useMemo(
    () => (filter ? requests.filter(r => r.status === filter) : requests),
    [requests, filter],
  );

  async function updateStatus(id: string, status: Status) {
    try {
      await api.update(id, status);
      setToast('Statut mis à jour');
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Mise à jour impossible');
    }
  }

  if (!authenticated) return <Login onSuccess={() => setAuthenticated(true)} />;

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">K</div>
          <div>
            <strong>kim</strong>
            <small>Administration CSCTICAO</small>
          </div>
        </div>
        <div className="top-actions">
          {health && <span className="pill">{String(health.ai)} · {String(health.storage)}</span>}
          <button
            className="ghost"
            onClick={() => {
              tokenStore.clear();
              setAuthenticated(false);
            }}
          >
            Déconnexion
          </button>
        </div>
      </header>

      <main className="content">
        <h1>Centre de contrôle</h1>
        <p className="subtitle">KIM prépare et transmet. Chaque validation reste humaine.</p>

        {error && <p className="error">{error}</p>}

        <section className="stats">
          <Stat label="Demandes" value={overview?.total_requests ?? 0} />
          <Stat label="En attente" value={overview?.pending ?? 0} accent />
          <Stat label="Activités" value={overview?.activities ?? 0} />
          <Stat label="Salles" value={overview?.rooms ?? 0} />
          <Stat label="Conversations" value={overview?.conversations ?? 0} />
        </section>

        <section className="panel">
          <div className="panel-head">
            <h2>Demandes reçues</h2>
            <div className="filters">
              {['', 'PENDING', 'IN_REVIEW', 'APPROVED', 'REJECTED'].map(value => (
                <button
                  key={value || 'all'}
                  className={filter === value ? 'selected' : ''}
                  onClick={() => setFilter(value)}
                >
                  {value ? STATUS_LABELS[value as Status] : 'Toutes'}
                </button>
              ))}
            </div>
          </div>

          {!filtered.length && <p className="empty">Aucune demande pour ce filtre.</p>}

          {filtered.length > 0 && (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Référence</th>
                    <th>Type</th>
                    <th>Détails</th>
                    <th>Canal</th>
                    <th>Statut</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map(item => (
                    <tr key={item.id}>
                      <td>
                        <strong>{item.id}</strong>
                        <small>{new Date(item.created_at).toLocaleString('fr-FR')}</small>
                      </td>
                      <td><span className="chip">{TYPE_LABELS[item.type] ?? item.type}</span></td>
                      <td className="details">
                        {Object.entries(item.payload ?? {}).slice(0, 4).map(([key, value]) => (
                          <span key={key}><b>{key}</b> {String(value)}</span>
                        ))}
                      </td>
                      <td>{item.channel ?? 'web'}</td>
                      <td><span className={`badge ${item.status.toLowerCase()}`}>{STATUS_LABELS[item.status]}</span></td>
                      <td>
                        <div className="actions">
                          {item.status === 'PENDING' && (
                            <button onClick={() => updateStatus(item.id, 'IN_REVIEW')}>Prendre</button>
                          )}
                          {['PENDING', 'IN_REVIEW'].includes(item.status) && (
                            <>
                              <button className="ok" onClick={() => updateStatus(item.id, 'APPROVED')}>Valider</button>
                              <button className="ko" onClick={() => updateStatus(item.id, 'REJECTED')}>Refuser</button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
