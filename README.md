# 🔭 RepoScope — AI-Powered GitHub Repository Analyzer

Instantly understand and evaluate any public GitHub repository using AI summarization (HuggingFace BART), automatic tech stack detection, complexity scoring, and README quality evaluation.

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI + Uvicorn |
| Frontend | React 18 + Vite |
| AI Model | facebook/bart-large-cnn (HuggingFace) |
| GitHub Data | GitHub REST API v3 |
| Styling | Vanilla CSS (dark theme + glassmorphism) |

## Project Structure

```
AI Model Serving Project/
├── backend/
│   ├── app.py             # FastAPI application
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx        # React components
│   │   ├── main.jsx       # Entry point
│   │   └── App.css        # Design system
│   ├── index.html
│   └── vite.config.js     # Dev proxy → backend
└── README.md
```

## Setup & Running

### Backend

```bash
cd backend

# Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate     # Windows
# source venv/bin/activate  # macOS/Linux

pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

> **Note:** The first analysis request will download the BART model (~1.8 GB). Subsequent requests are fast.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) in your browser.

## API Reference

### `POST /analyze`

```json
{
  "repo_url": "https://github.com/owner/repo",
  "github_token": "ghp_xxxx"   // optional, increases rate limits
}
```

**Response:**
```json
{
  "repo_name": "owner/repo",
  "summary": "AI-generated summary...",
  "tech_stack": { "languages": [], "frameworks": [], "tools": [] },
  "complexity": { "score": 7.2, "level": "High", "file_count": 120 },
  "readme_score": { "score": 78, "grade": "B", "checks": {} },
  "suggestions": ["..."],
  "pros_cons": { "pros": [], "cons": [] }
}
```

### `GET /health`
Health check endpoint.

## Features

- 🤖 **AI Summarization** — BART-powered concise project summaries
- 🛠️ **Tech Stack Detection** — Languages, frameworks, and tools from manifests and file tree
- 📊 **Complexity Meter** — 0–10 score based on file count, folder depth, CI/CD, and tests
- 📋 **README Quality Score** — 12-point heuristic check with letter grade
- 💡 **Improvement Suggestions** — Actionable recommendations
- ✅ **Should I Use This?** — Pros/cons based on stars, maintenance, and code quality signals
- 📋 **Copy Results** — Export full JSON to clipboard

## GitHub Token (Optional)

Without a token, GitHub allows ~60 API requests/hour. With a token, this increases to 5,000/hour. Create one at [github.com/settings/tokens](https://github.com/settings/tokens) (no permissions needed for public repos).

## License

MIT
