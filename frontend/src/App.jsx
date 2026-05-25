import { useState, useRef } from 'react'

// ── Utility helpers ──────────────────────────────────────────────────────────

const formatDate = (iso) => {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', {
    year: 'numeric', month: 'short', day: 'numeric',
  })
}

const getLangBadgeClass = (lang) => {
  const specials = ['Python', 'JavaScript', 'TypeScript', 'Rust', 'Go', 'Ruby', 'Java']
  if (specials.includes(lang)) return `badge badge-${lang}`
  return 'badge badge-lang'
}

// ── Sub-components ───────────────────────────────────────────────────────────

function Header() {
  return (
    <header className="header">
      <div className="container">
        <div className="header-badge"><span>🔭</span> AI-Powered Analysis</div>
        <h1>RepoScope</h1>
        <p>Instantly understand any GitHub repository — AI summaries, tech stack detection, complexity scoring & README quality evaluation.</p>
      </div>
    </header>
  )
}

function InputSection({ onAnalyze, loading }) {
  const [url, setUrl] = useState('')
  const [token, setToken] = useState('')
  const [showToken, setShowToken] = useState(false)

  const handleSubmit = (e) => {
    e.preventDefault()
    if (url.trim()) onAnalyze(url.trim(), token.trim())
  }

  return (
    <section className="input-section">
      <div className="container">
        <form className="input-card" onSubmit={handleSubmit}>
          <label className="input-label" htmlFor="repo-url-input">GitHub Repository URL</label>
          <div className="input-row">
            <input
              id="repo-url-input"
              className="url-input"
              type="text"
              placeholder="https://github.com/owner/repository"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              disabled={loading}
              autoComplete="off"
              spellCheck={false}
            />
            <button
              id="analyze-btn"
              className="btn-analyze"
              type="submit"
              disabled={loading || !url.trim()}
            >
              {loading ? <><span className="spinner" /> Analyzing…</> : <><span>🔍</span> Analyze</>}
            </button>
          </div>
          <div className="token-row">
            <span className="token-label">Optional GitHub Token</span>
            <input
              id="github-token-input"
              className="token-input"
              type={showToken ? 'text' : 'password'}
              placeholder="ghp_xxxx… (for private repos & higher rate limits)"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              disabled={loading}
              autoComplete="off"
            />
            <button
              type="button"
              className="btn-copy"
              onClick={() => setShowToken(!showToken)}
              style={{ padding: '6px 12px', fontSize: '0.75rem' }}
            >
              {showToken ? '🙈 Hide' : '👁 Show'}
            </button>
          </div>
        </form>
      </div>
    </section>
  )
}

function ErrorBanner({ error, onDismiss }) {
  if (!error) return null
  return (
    <div className="error-banner" role="alert">
      <span className="error-icon">⚠️</span>
      <div className="error-content">
        <div className="error-title">Analysis Failed</div>
        <div className="error-msg">{error}</div>
      </div>
      <button
        className="btn-copy"
        onClick={onDismiss}
        style={{ padding: '4px 10px', fontSize: '0.75rem' }}
      >✕</button>
    </div>
  )
}

function LoadingState() {
  return (
    <div className="loading-overlay">
      <div className="loading-icon" />
      <p className="loading-text">Analyzing repository…</p>
      <p className="loading-sub">Fetching data & running AI summarization — this may take 20–40s on first run.</p>
    </div>
  )
}

function SummaryCard({ data }) {
  return (
    <div className="card card-full">
      <div className="card-title"><span className="card-title-accent" /> Project Summary</div>
      <p className="summary-text">{data.summary}</p>
    </div>
  )
}

function TechStackCard({ tech }) {
  return (
    <div className="card">
      <div className="card-title"><span className="card-title-accent" /> Tech Stack</div>
      {tech.languages?.length > 0 && (
        <div className="badge-group">
          <div className="badge-group-label">Languages</div>
          <div className="badges">
            {tech.languages.map(l => (
              <span key={l} className={getLangBadgeClass(l)}>{l}</span>
            ))}
          </div>
        </div>
      )}
      {tech.frameworks?.length > 0 && (
        <div className="badge-group">
          <div className="badge-group-label">Frameworks</div>
          <div className="badges">
            {tech.frameworks.map(f => (
              <span key={f} className="badge badge-framework">⚡ {f}</span>
            ))}
          </div>
        </div>
      )}
      {tech.tools?.length > 0 && (
        <div className="badge-group">
          <div className="badge-group-label">Tools & Services</div>
          <div className="badges">
            {tech.tools.map(t => (
              <span key={t} className="badge badge-tool">🔧 {t}</span>
            ))}
          </div>
        </div>
      )}
      {!tech.languages?.length && !tech.frameworks?.length && !tech.tools?.length && (
        <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>No tech stack information detected.</p>
      )}
    </div>
  )
}

function ComplexityCard({ complexity }) {
  const pct = (complexity.score / 10) * 100
  return (
    <div className="card">
      <div className="card-title"><span className="card-title-accent" /> Complexity</div>
      <div className="complexity-score-row">
        <span className="complexity-score-num">{complexity.score}</span>
        <span className="complexity-score-max">/ 10</span>
        <span className={`complexity-level ${complexity.level.replace(' ', '.')}`}>{complexity.level}</span>
      </div>
      <div className="meter-bar-track">
        <div
          className="meter-bar-fill"
          style={{ width: `${pct}%` }}
          role="progressbar"
          aria-valuenow={complexity.score}
          aria-valuemin={0}
          aria-valuemax={10}
        />
      </div>
      <div className="complexity-stats">
        <div className="complexity-stat">
          <span className="complexity-stat-val">{complexity.file_count}</span>
          <span className="complexity-stat-label">Files</span>
        </div>
        <div className="complexity-stat">
          <span className="complexity-stat-val">{complexity.max_depth}</span>
          <span className="complexity-stat-label">Max Depth</span>
        </div>
        <div className="complexity-stat">
          <span className="complexity-stat-val">{complexity.config_count}</span>
          <span className="complexity-stat-label">Configs</span>
        </div>
      </div>
      <div style={{ marginTop: 12, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {complexity.has_ci && <span className="badge badge-tool">✅ CI Pipeline</span>}
        {complexity.has_deployment && complexity.deployment_platforms?.map(p => (
          <span key={p} className="badge badge-tool">🚀 {p}</span>
        ))}
        {complexity.has_tests && <span className="badge badge-tool">🧪 Tests</span>}
        {!complexity.has_ci && !complexity.has_deployment && (
          <span className="badge" style={{ background: 'var(--danger-bg)', borderColor: 'rgba(239,68,68,0.3)', color: '#f87171' }}>⚠️ No CI/Deploy</span>
        )}
        {!complexity.has_ci && complexity.has_deployment && (
          <span className="badge" style={{ background: 'var(--warning-bg)', borderColor: 'rgba(245,158,11,0.3)', color: 'var(--warning)' }}>ℹ️ No CI Workflows</span>
        )}
        {!complexity.has_tests && <span className="badge" style={{ background: 'var(--danger-bg)', borderColor: 'rgba(239,68,68,0.3)', color: '#f87171' }}>⚠️ No Tests</span>}
      </div>
    </div>
  )
}

const README_CHECK_LABELS = {
  has_title: 'H1 Title',
  has_description: 'Description',
  has_installation: 'Installation Guide',
  has_usage: 'Usage Examples',
  has_contributing: 'Contributing Guide',
  has_license: 'License Info',
  has_badges: 'Status Badges',
  has_code_blocks: 'Code Blocks',
  has_screenshots: 'Screenshots/Images',
  has_toc: 'Table of Contents',
  has_api_docs: 'API Docs',
  has_requirements: 'Prerequisites',
}

function ReadmeScoreCard({ readme }) {
  const pct = readme.score
  return (
    <div className="card">
      <div className="card-title"><span className="card-title-accent" /> README Quality</div>
      {!readme.has_readme ? (
        <p style={{ color: 'var(--danger)', fontSize: '0.9rem' }}>⚠️ No README found in this repository.</p>
      ) : (
        <>
          <div className="readme-score-header">
            <div
              className="readme-circle"
              style={{ '--pct': pct }}
              title={`Score: ${pct}/100`}
            >
              <div className="readme-circle-inner">
                <span className="readme-score-num">{pct}</span>
                <span className="readme-grade">{readme.grade}</span>
              </div>
            </div>
            <div className="readme-checks">
              {Object.entries(README_CHECK_LABELS).slice(0, 6).map(([key, label]) => (
                <div key={key} className={`readme-check ${readme.checks[key] ? 'pass' : 'fail'}`}>
                  <span className="check-icon">{readme.checks[key] ? '✓' : '✗'}</span>
                  {label}
                </div>
              ))}
            </div>
          </div>
          <div className="readme-checks" style={{ marginTop: 4 }}>
            {Object.entries(README_CHECK_LABELS).slice(6).map(([key, label]) => (
              <div key={key} className={`readme-check ${readme.checks[key] ? 'pass' : 'fail'}`}
                style={{ flexDirection: 'row' }}>
                <span className="check-icon">{readme.checks[key] ? '✓' : '✗'}</span>
                {label}
              </div>
            ))}
          </div>
          <p className="readme-wordcount">📝 {readme.word_count.toLocaleString()} words</p>
        </>
      )}
    </div>
  )
}

function SuggestionsCard({ suggestions }) {
  return (
    <div className="card">
      <div className="card-title"><span className="card-title-accent" /> Improvement Suggestions</div>
      {suggestions.length === 0 ? (
        <p style={{ color: 'var(--success)', fontSize: '0.9rem' }}>🎉 No major improvements needed — great repo!</p>
      ) : (
        <div className="suggestion-list">
          {suggestions.map((s, i) => (
            <div key={i} className="suggestion-item">{s}</div>
          ))}
        </div>
      )}
    </div>
  )
}

function ProConsCard({ pros_cons }) {
  const { pros = [], cons = [] } = pros_cons
  return (
    <div className="card card-full">
      <div className="card-title"><span className="card-title-accent" /> Should I Use This Repo?</div>
      <div className="pros-cons-grid">
        <div className="pros-col">
          <div className="pros-cons-heading">✅ Pros</div>
          {pros.length === 0
            ? <p className="pros-cons-item" style={{ color: 'var(--text-muted)' }}>No notable pros detected.</p>
            : pros.map((p, i) => <div key={i} className="pros-cons-item">{p}</div>)
          }
        </div>
        <div className="cons-col">
          <div className="pros-cons-heading">❌ Cons</div>
          {cons.length === 0
            ? <p className="pros-cons-item" style={{ color: 'var(--text-muted)' }}>No notable cons detected.</p>
            : cons.map((c, i) => <div key={i} className="pros-cons-item">{c}</div>)
          }
        </div>
      </div>
    </div>
  )
}

function ResultsPanel({ data }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = () => {
    navigator.clipboard.writeText(JSON.stringify(data, null, 2))
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <section style={{ paddingBottom: '48px', animation: 'fadeIn 0.4s ease' }}>
      <div className="container">
        {/* Repo Header */}
        <div className="results-header">
          <div>
            <div className="repo-title">
              <a href={data.repo_url} target="_blank" rel="noopener noreferrer">
                {data.repo_name}
              </a>
            </div>
            <div className="repo-meta">
              <span className="repo-meta-item">⭐ {data.stars?.toLocaleString()} stars</span>
              <span className="repo-meta-item">🍴 {data.forks?.toLocaleString()} forks</span>
              <span className="repo-meta-item">🐛 {data.open_issues} issues</span>
              {data.license && <span className="repo-meta-item">📄 {data.license}</span>}
              <span className="repo-meta-item">🕐 Updated {formatDate(data.updated_at)}</span>
              {data.archived && <span className="repo-meta-item" style={{ color: 'var(--warning)' }}>🗃️ Archived</span>}
            </div>
            {data.topics?.length > 0 && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
                {data.topics.slice(0, 8).map(t => (
                  <span key={t} className="topic-badge">{t}</span>
                ))}
              </div>
            )}
          </div>
          <button
            id="copy-results-btn"
            className={`btn-copy ${copied ? 'copied' : ''}`}
            onClick={handleCopy}
          >
            {copied ? '✓ Copied!' : '📋 Copy JSON'}
          </button>
        </div>

        {/* Cards Grid */}
        <div className="cards-grid">
          <SummaryCard data={data} />
          <TechStackCard tech={data.tech_stack} />
          <ComplexityCard complexity={data.complexity} />
          <ReadmeScoreCard readme={data.readme_score} />
          <SuggestionsCard suggestions={data.suggestions} />
          <ProConsCard pros_cons={data.pros_cons} />
        </div>
      </div>
    </section>
  )
}

function EmptyState() {
  const examples = [
    'https://github.com/tiangolo/fastapi',
    'https://github.com/facebook/react',
    'https://github.com/microsoft/vscode',
  ]
  return (
    <div className="container">
      <div className="empty-state">
        <div className="empty-icon">🔭</div>
        <div className="empty-title">Ready to analyze any GitHub repository</div>
        <div className="empty-sub">Try: {examples[Math.floor(Math.random() * examples.length)]}</div>
      </div>
    </div>
  )
}

// ── Main App ─────────────────────────────────────────────────────────────────

export default function App() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const handleAnalyze = async (repoUrl, token) => {
    setLoading(true)
    setError(null)
    setResult(null)

    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          repo_url: repoUrl,
          ...(token ? { github_token: token } : {}),
        }),
      })

      const json = await res.json()

      if (!res.ok) {
        throw new Error(json.detail || `Server error: ${res.status}`)
      }

      setResult(json)
    } catch (err) {
      setError(err.message || 'An unexpected error occurred. Make sure the backend is running.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app">
      <Header />
      <InputSection onAnalyze={handleAnalyze} loading={loading} />

      <div className="container">
        <ErrorBanner error={error} onDismiss={() => setError(null)} />
      </div>

      {loading && <div className="container"><LoadingState /></div>}
      {!loading && result && <ResultsPanel data={result} />}
      {!loading && !result && !error && <EmptyState />}

      <footer className="footer">
        <div className="container">
          Built with ❤️ using <a href="https://fastapi.tiangolo.com" target="_blank" rel="noopener noreferrer">FastAPI</a>,{' '}
          <a href="https://react.dev" target="_blank" rel="noopener noreferrer">React</a> &{' '}
          <a href="https://huggingface.co/facebook/bart-large-cnn" target="_blank" rel="noopener noreferrer">HuggingFace BART</a>
        </div>
      </footer>
    </div>
  )
}
