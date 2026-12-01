import { useEffect, useState } from 'react'
import {
  Activity,
  ArrowUpRight,
  Copy,
  KeyRound,
  LayoutDashboard,
  LoaderCircle,
  Network,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react'
import './App.css'

const navigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'keys', label: 'API keys', icon: KeyRound },
  { id: 'models', label: 'Models', icon: Network },
  { id: 'usage', label: 'Usage', icon: Activity },
]

async function request(path, options) {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options?.headers },
  })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(payload.error?.message || payload.detail || `Request failed (${response.status})`)
  }
  return payload
}

function formatDate(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

function formatNumber(value) {
  return new Intl.NumberFormat().format(value ?? 0)
}

function App() {
  const [page, setPage] = useState('overview')
  const [stats, setStats] = useState(null)
  const [keys, setKeys] = useState([])
  const [models, setModels] = useState([])
  const [usage, setUsage] = useState([])
  const [keyName, setKeyName] = useState('')
  const [newKey, setNewKey] = useState('')
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  async function loadData() {
    setBusy(true)
    setError('')
    try {
      const [nextStats, nextKeys, nextModels, nextUsage] = await Promise.all([
        request('/dashboard/stats'),
        request('/apikeys'),
        request('/models'),
        request('/usage'),
      ])
      setStats(nextStats)
      setKeys(nextKeys)
      setModels(nextModels)
      setUsage(nextUsage)
    } catch (loadError) {
      setError(loadError.message)
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    let active = true
    Promise.all([
      request('/dashboard/stats'),
      request('/apikeys'),
      request('/models'),
      request('/usage'),
    ])
      .then(([nextStats, nextKeys, nextModels, nextUsage]) => {
        if (!active) return
        setStats(nextStats)
        setKeys(nextKeys)
        setModels(nextModels)
        setUsage(nextUsage)
      })
      .catch((loadError) => {
        if (active) setError(loadError.message)
      })
      .finally(() => {
        if (active) setBusy(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function createKey(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    try {
      const created = await request('/apikeys', {
        method: 'POST',
        body: JSON.stringify({ name: keyName.trim() }),
      })
      setNewKey(created.api_key)
      setKeyName('')
      setNotice('API key created. Copy it now; it will not be shown again.')
      await loadData()
    } catch (createError) {
      setError(createError.message)
    }
  }

  async function deactivateKey(key) {
    if (!window.confirm(`Deactivate "${key.name}"? This key will stop working immediately.`)) return
    setError('')
    try {
      await request(`/apikeys/${key.id}/deactivate`, { method: 'PATCH' })
      setNotice(`"${key.name}" has been deactivated.`)
      await loadData()
    } catch (deactivateError) {
      setError(deactivateError.message)
    }
  }

  async function copyKey() {
    try {
      await navigator.clipboard.writeText(newKey)
      setNotice('API key copied to clipboard.')
    } catch {
      setError('Could not access the clipboard. Select and copy the key manually.')
    }
  }

  const activePage = navigation.find((item) => item.id === page)

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" onClick={(event) => { event.preventDefault(); setPage('overview') }}>
          <span className="brand-mark"><Sparkles size={20} /></span>
          <span>gateway<span className="brand-muted">.ai</span></span>
        </a>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="navigation" aria-label="Main navigation">
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              className={`nav-item ${page === id ? 'selected' : ''}`}
              key={id}
              onClick={() => setPage(id)}
              type="button"
            >
              <Icon size={18} strokeWidth={1.8} />
              <span>{label}</span>
              {id === 'keys' && keys.length > 0 && <span className="nav-count">{keys.length}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="secure-note">
            <ShieldCheck size={18} />
            <div><strong>Secure by design</strong><span>Keys are stored as SHA-256 hashes.</span></div>
          </div>
          <span className="version-label">MINI AI GATEWAY · MVP</span>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> {activePage?.label}</div>
          <div className="topbar-actions">
            <span className="status-indicator"><i /> Gateway active</span>
            <button className="icon-button" type="button" onClick={() => void loadData()} aria-label="Refresh data">
              <RefreshCw size={17} className={busy ? 'spinning' : ''} />
            </button>
          </div>
        </header>

        <div className="page-content">
          <div className="page-heading">
            <div>
              <p className="eyebrow">AI GATEWAY</p>
              <h1>{page === 'overview' ? 'Overview' : activePage?.label}</h1>
              <p className="page-description">
                {page === 'overview' && 'Monitor your gateway activity and API usage.'}
                {page === 'keys' && 'Create and manage the keys used to access your gateway.'}
                {page === 'models' && 'Explore the public models and their upstream providers.'}
                {page === 'usage' && 'Review request outcomes, token usage, and response times.'}
              </p>
            </div>
            {page === 'keys' && (
              <button className="button button-primary" type="button" onClick={() => document.getElementById('key-name')?.focus()}>
                <Plus size={17} /> Create API key
              </button>
            )}
          </div>

          {error && <div className="alert alert-error" role="alert">{error}<button onClick={() => setError('')} aria-label="Dismiss error"><X size={16} /></button></div>}
          {notice && <div className="alert alert-success" role="status">{notice}<button onClick={() => setNotice('')} aria-label="Dismiss message"><X size={16} /></button></div>}

          {busy && !stats ? (
            <div className="loading-state"><LoaderCircle className="spinning" size={24} /> Connecting to the gateway…</div>
          ) : (
            <>
              {page === 'overview' && (
                <Overview stats={stats} models={models} usage={usage} onNavigate={setPage} />
              )}
              {page === 'keys' && (
                <KeysPage
                  keys={keys}
                  keyName={keyName}
                  setKeyName={setKeyName}
                  createKey={createKey}
                  newKey={newKey}
                  setNewKey={setNewKey}
                  copyKey={copyKey}
                  deactivateKey={deactivateKey}
                />
              )}
              {page === 'models' && <ModelsPage models={models} />}
              {page === 'usage' && <UsagePage usage={usage} />}
            </>
          )}
        </div>
      </main>
    </div>
  )
}

function Overview({ stats, models, usage, onNavigate }) {
  const mostUsed = stats?.frequently_used_models?.slice(0, 5) ?? []
  const maxCount = Math.max(...mostUsed.map((item) => item.count), 1)

  return (
    <>
      <section className="stats-grid" aria-label="Gateway statistics">
        <StatCard label="Total requests" value={formatNumber(stats?.total_requests)} detail="All recorded requests" icon={Activity} />
        <StatCard label="Tokens used" value={formatNumber(stats?.total_tokens_used)} detail="Reported by providers" icon={Sparkles} />
        <StatCard label="Active API keys" value={formatNumber(stats?.active_api_keys_count)} detail="Ready to authenticate" icon={KeyRound} />
        <StatCard label="Available models" value={formatNumber(models.filter((model) => model.is_active).length)} detail="Configured in the gateway" icon={Network} />
      </section>

      <div className="overview-grid">
        <section className="panel model-usage-panel">
          <div className="panel-heading">
            <div><h2>Most used models</h2><p>Requests by public model</p></div>
            <button className="text-button" type="button" onClick={() => onNavigate('models')}>All models <ArrowUpRight size={15} /></button>
          </div>
          {mostUsed.length ? (
            <div className="model-bars">
              {mostUsed.map((item) => (
                <div className="model-bar-row" key={item.model}>
                  <div className="model-bar-label"><span>{item.model}</span><strong>{formatNumber(item.count)}</strong></div>
                  <div className="bar-track"><span style={{ width: `${(item.count / maxCount) * 100}%` }} /></div>
                </div>
              ))}
            </div>
          ) : <EmptyState title="No model usage yet" detail="Requests will appear here after your first successful call." />}
        </section>
        <section className="panel quickstart-panel">
          <div className="panel-heading">
            <div><h2>Make your first request</h2><p>Use your API key with the OpenAI-compatible endpoint.</p></div>
            <span className="quickstart-icon"><Network size={18} /></span>
          </div>
          <pre><code>POST /v1/chat/completions{'\n'}Authorization: Bearer sk-cr-…</code></pre>
          <button className="text-button" type="button" onClick={() => onNavigate('keys')}>Manage API keys <ArrowUpRight size={15} /></button>
        </section>
      </div>

      <section className="panel recent-panel">
        <div className="panel-heading">
          <div><h2>Recent requests</h2><p>Your latest gateway activity</p></div>
          <button className="text-button" type="button" onClick={() => onNavigate('usage')}>View usage <ArrowUpRight size={15} /></button>
        </div>
        {usage.length ? <UsageTable usage={usage.slice(0, 5)} /> : <EmptyState title="No requests yet" detail="Your request history will show up here." />}
      </section>
    </>
  )
}

function StatCard({ label, value, detail, icon: Icon }) {
  return (
    <article className="stat-card">
      <div className="stat-card-top"><span>{label}</span><span className="stat-icon"><Icon size={17} /></span></div>
      <strong className="stat-value">{value}</strong>
      <span className="stat-detail">{detail}</span>
    </article>
  )
}

function KeysPage({ keys, keyName, setKeyName, createKey, newKey, setNewKey, copyKey, deactivateKey }) {
  return (
    <>
      <section className="panel create-key-panel">
        <div className="panel-heading">
          <div><h2>Create a new key</h2><p>Give your key a name so you can recognize it later.</p></div>
          <span className="quickstart-icon"><KeyRound size={18} /></span>
        </div>
        <form className="create-key-form" onSubmit={createKey}>
          <label htmlFor="key-name">Key name</label>
          <div className="form-controls">
            <input id="key-name" autoComplete="off" maxLength={120} onChange={(event) => setKeyName(event.target.value)} placeholder="e.g. Local development" required value={keyName} />
            <button className="button button-primary" disabled={!keyName.trim()} type="submit"><Plus size={16} /> Generate key</button>
          </div>
        </form>
        {newKey && (
          <div className="new-key-box">
            <div><strong>Your new API key</strong><span>Copy it now. The full value is only shown once.</span></div>
            <div className="key-copy-row"><code>{newKey}</code><button className="button button-secondary" onClick={() => void copyKey()} type="button"><Copy size={15} /> Copy</button><button className="icon-button" aria-label="Hide API key" onClick={() => setNewKey('')} type="button"><X size={16} /></button></div>
          </div>
        )}
      </section>
      <section className="panel table-panel">
        <div className="panel-heading"><div><h2>Your API keys</h2><p>{keys.length} key{keys.length === 1 ? '' : 's'} created</p></div></div>
        {keys.length ? (
          <div className="table-scroll"><table><thead><tr><th>Name</th><th>Key</th><th>Created</th><th>Status</th><th /></tr></thead>
            <tbody>{keys.map((key) => (
              <tr key={key.id}>
                <td className="primary-cell">{key.name}</td>
                <td><code className="key-prefix">{key.key_prefix}••••••••</code></td>
                <td>{formatDate(key.created_at)}</td>
                <td><StatusBadge active={key.is_active} /></td>
                <td className="action-cell">{key.is_active && <button className="button button-danger" onClick={() => void deactivateKey(key)} type="button">Deactivate</button>}</td>
              </tr>
            ))}</tbody></table></div>
        ) : <EmptyState title="No API keys yet" detail="Create a key to authenticate your first API request." />}
      </section>
    </>
  )
}

function ModelsPage({ models }) {
  return (
    <section className="panel table-panel">
      <div className="panel-heading"><div><h2>Available models</h2><p>Public model names are resolved to provider models dynamically.</p></div></div>
      {models.length ? (
        <div className="table-scroll"><table><thead><tr><th>Public model</th><th>Provider</th><th>Provider model</th><th>Status</th></tr></thead>
          <tbody>{models.map((model) => (
            <tr key={model.id}><td className="primary-cell">{model.public_name}</td><td>{model.provider_name}</td><td><code>{model.provider_model_name}</code></td><td><StatusBadge active={model.is_active} /></td></tr>
          ))}</tbody></table></div>
      ) : <EmptyState title="No models configured" detail="Check the backend provider model settings and restart the service." />}
    </section>
  )
}

function UsagePage({ usage }) {
  return (
    <section className="panel table-panel">
      <div className="panel-heading"><div><h2>Request history</h2><p>{usage.length} recorded request{usage.length === 1 ? '' : 's'} · token counts are reported by providers</p></div></div>
      {usage.length ? <UsageTable usage={usage} /> : <EmptyState title="No usage recorded" detail="Requests made with a valid key will appear here." />}
    </section>
  )
}

function UsageTable({ usage }) {
  return (
    <div className="table-scroll"><table><thead><tr><th>Model</th><th>Provider</th><th>Input</th><th>Output</th><th>Total</th><th>Status</th><th>Response</th><th>Date</th></tr></thead>
      <tbody>{usage.map((item) => (
        <tr key={item.id}>
          <td className="primary-cell">{item.requested_model}</td><td>{item.provider}</td>
          <td>{item.input_tokens == null ? '—' : formatNumber(item.input_tokens)}</td>
          <td>{item.output_tokens == null ? '—' : formatNumber(item.output_tokens)}</td>
          <td>{item.total_tokens == null ? '—' : formatNumber(item.total_tokens)}</td>
          <td><span className={`status-badge ${item.request_status === 'SUCCESS' ? 'active' : 'inactive'}`}>{item.request_status}</span></td>
          <td>{formatNumber(Math.round(item.response_time_ms))} ms</td><td>{formatDate(item.created_at)}</td>
        </tr>
      ))}</tbody></table></div>
  )
}

function StatusBadge({ active }) {
  return <span className={`status-badge ${active ? 'active' : 'inactive'}`}><i />{active ? 'Active' : 'Inactive'}</span>
}

function EmptyState({ title, detail }) {
  return <div className="empty-state"><span className="empty-icon"><Activity size={19} /></span><strong>{title}</strong><p>{detail}</p></div>
}

export default App
