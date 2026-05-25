"""
AI-Powered GitHub Repository Analyzer — FastAPI Backend
"""
import os
import re
import math
import json
import asyncio
from typing import Optional
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from transformers import pipeline

# ──────────────────────────────────────────────────────────────────────────────
# App Initialization
# ──────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="GitHub Repository Analyzer",
    description="AI-powered analysis of GitHub repositories",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────────────────────────────────────
# HuggingFace Summarizer (lazy loaded on first request)
# ──────────────────────────────────────────────────────────────────────────────
_summarizer = None


def get_summarizer():
    global _summarizer
    if _summarizer is None:
        print("Loading summarization model (first request may be slow)…")
        _summarizer = pipeline(
            "summarization",
            model="facebook/bart-large-cnn",
            tokenizer="facebook/bart-large-cnn",
        )
    return _summarizer


# ──────────────────────────────────────────────────────────────────────────────
# Request / Response Models
# ──────────────────────────────────────────────────────────────────────────────


class AnalyzeRequest(BaseModel):
    repo_url: str
    github_token: Optional[str] = None


# ──────────────────────────────────────────────────────────────────────────────
# GitHub Fetcher
# ──────────────────────────────────────────────────────────────────────────────

GITHUB_API = "https://api.github.com"


def parse_repo_url(url: str) -> tuple[str, str]:
    """Extract owner and repo name from a GitHub URL."""
    url = url.strip().rstrip("/")
    # Support: https://github.com/owner/repo  or  github.com/owner/repo
    match = re.search(r"github\.com[/:]([^/]+)/([^/\s\.]+)", url)
    if not match:
        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub URL. Expected: https://github.com/owner/repo",
        )
    owner, repo = match.group(1), match.group(2)
    # Strip .git suffix if present
    repo = repo.removesuffix(".git")
    return owner, repo


async def github_get(client: httpx.AsyncClient, path: str, token: Optional[str]) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    resp = await client.get(f"{GITHUB_API}{path}", headers=headers)

    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail="Repository not found or is private.")
    if resp.status_code == 403:
        raise HTTPException(
            status_code=429,
            detail="GitHub API rate limit exceeded. Provide a GitHub token to increase limits.",
        )
    if not resp.is_success:
        raise HTTPException(
            status_code=resp.status_code,
            detail=f"GitHub API error: {resp.text[:300]}",
        )
    return resp.json()


async def fetch_file_content(
    client: httpx.AsyncClient, owner: str, repo: str, path: str, token: Optional[str]
) -> Optional[str]:
    """Fetch a single file's decoded content from GitHub, returns None if not found."""
    try:
        data = await github_get(client, f"/repos/{owner}/{repo}/contents/{path}", token)
        if isinstance(data, dict) and data.get("encoding") == "base64":
            import base64
            return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
    except HTTPException:
        return None
    return None


async def fetch_repo_data(owner: str, repo: str, token: Optional[str]) -> dict:
    """Fetch all required data from GitHub API concurrently."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Fetch repo meta, git tree, and file candidates concurrently
        meta_task = asyncio.create_task(
            github_get(client, f"/repos/{owner}/{repo}", token)
        )
        tree_task = asyncio.create_task(
            github_get(
                client,
                f"/repos/{owner}/{repo}/git/trees/HEAD?recursive=1",
                token,
            )
        )
        readme_task = asyncio.create_task(
            fetch_file_content(client, owner, repo, "README.md", token)
        )

        meta = await meta_task
        tree_data = await tree_task
        readme = await readme_task

        # Try README variants if not found
        if not readme:
            for variant in ["readme.md", "Readme.md", "README.MD", "README.rst", "README"]:
                readme = await fetch_file_content(client, owner, repo, variant, token)
                if readme:
                    break

        tree = tree_data.get("tree", [])

        # Fetch package manifests
        pkg_json = await fetch_file_content(client, owner, repo, "package.json", token)
        req_txt = await fetch_file_content(client, owner, repo, "requirements.txt", token)
        pyproject = await fetch_file_content(client, owner, repo, "pyproject.toml", token)
        gemfile = await fetch_file_content(client, owner, repo, "Gemfile", token)
        go_mod = await fetch_file_content(client, owner, repo, "go.mod", token)
        cargo = await fetch_file_content(client, owner, repo, "Cargo.toml", token)
        pom = await fetch_file_content(client, owner, repo, "pom.xml", token)

        # Fetch languages from GitHub languages API
        try:
            languages_raw = await github_get(client, f"/repos/{owner}/{repo}/languages", token)
        except Exception:
            languages_raw = {}

        return {
            "meta": meta,
            "tree": tree,
            "readme": readme,
            "pkg_json": pkg_json,
            "req_txt": req_txt,
            "pyproject": pyproject,
            "gemfile": gemfile,
            "go_mod": go_mod,
            "cargo": cargo,
            "pom": pom,
            "languages_raw": languages_raw,
        }


# ──────────────────────────────────────────────────────────────────────────────
# Tech Stack Detector
# ──────────────────────────────────────────────────────────────────────────────

FRAMEWORK_SIGNALS = {
    # JavaScript/TypeScript
    "react": "React",
    "vue": "Vue.js",
    "angular": "Angular",
    "svelte": "Svelte",
    "next": "Next.js",
    "nuxt": "Nuxt.js",
    "express": "Express.js",
    "fastify": "Fastify",
    "nestjs": "NestJS",
    "gatsby": "Gatsby",
    "remix": "Remix",
    "electron": "Electron",
    # Python
    "fastapi": "FastAPI",
    "flask": "Flask",
    "django": "Django",
    "tornado": "Tornado",
    "starlette": "Starlette",
    "sqlalchemy": "SQLAlchemy",
    "pydantic": "Pydantic",
    "celery": "Celery",
    "pytest": "Pytest",
    "tensorflow": "TensorFlow",
    "torch": "PyTorch",
    "transformers": "HuggingFace Transformers",
    "sklearn": "scikit-learn",
    "pandas": "Pandas",
    "numpy": "NumPy",
    # Ruby
    "rails": "Ruby on Rails",
    "sinatra": "Sinatra",
    # Go
    "gin": "Gin",
    "echo": "Echo",
    "fiber": "Fiber",
    # Java/Kotlin
    "spring": "Spring",
    "hibernate": "Hibernate",
    # Rust
    "actix": "Actix",
    "tokio": "Tokio",
    # PHP
    "laravel": "Laravel",
    "symfony": "Symfony",
}

TOOL_SIGNALS = {
    "docker": "Docker",
    "dockerfile": "Docker",
    ".dockerignore": "Docker",
    "docker-compose": "Docker Compose",
    # CI Pipelines
    ".github/workflows": "GitHub Actions",
    ".travis.yml": "Travis CI",
    "jenkinsfile": "Jenkins",
    ".circleci": "CircleCI",
    ".gitlab-ci.yml": "GitLab CI",
    "azure-pipelines.yml": "Azure Pipelines",
    "bitbucket-pipelines.yml": "Bitbucket Pipelines",
    # Deployment Platforms (file-based detection)
    "vercel.json": "Vercel",
    ".vercelignore": "Vercel",
    "netlify.toml": "Netlify",
    "_redirects": "Netlify",
    "render.yaml": "Render",
    "railway.json": "Railway",
    "railway.toml": "Railway",
    "fly.toml": "Fly.io",
    ".fly": "Fly.io",
    "app.yaml": "Google App Engine",
    "heroku.yml": "Heroku",
    "procfile": "Heroku",
    # Infrastructure
    "terraform": "Terraform",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "makefile": "Make",
    # Frontend Build Tools
    "webpack.config": "Webpack",
    "vite.config": "Vite",
    "rollup.config": "Rollup",
    "babel.config": "Babel",
    ".eslintrc": "ESLint",
    ".prettierrc": "Prettier",
    "jest.config": "Jest",
    "vitest.config": "Vitest",
    # Databases / Services
    "nginx": "Nginx",
    "redis": "Redis",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "prisma": "Prisma",
}

LANGUAGE_MAP = {
    "JavaScript": "JavaScript",
    "TypeScript": "TypeScript",
    "Python": "Python",
    "Java": "Java",
    "C++": "C++",
    "C": "C",
    "C#": "C#",
    "Go": "Go",
    "Rust": "Rust",
    "Ruby": "Ruby",
    "PHP": "PHP",
    "Swift": "Swift",
    "Kotlin": "Kotlin",
    "Scala": "Scala",
    "Shell": "Shell",
    "HTML": "HTML",
    "CSS": "CSS",
    "Vue": "Vue",
    "Svelte": "Svelte",
    "Dart": "Dart",
    "Elixir": "Elixir",
    "Haskell": "Haskell",
    "R": "R",
    "MATLAB": "MATLAB",
    "Jupyter Notebook": "Jupyter Notebook",
}


def detect_tech_stack(data: dict) -> dict:
    tree = data["tree"]
    pkg_json_raw = data["pkg_json"] or ""
    req_txt = data["req_txt"] or ""
    pyproject = data["pyproject"] or ""
    gemfile = data["gemfile"] or ""
    go_mod = data["go_mod"] or ""
    cargo = data["cargo"] or ""
    pom = data["pom"] or ""
    languages_raw = data["languages_raw"]

    # Languages from GitHub API (sorted by byte count)
    total_bytes = sum(languages_raw.values()) or 1
    languages = [
        lang
        for lang, bytes_count in sorted(languages_raw.items(), key=lambda x: -x[1])
        if (bytes_count / total_bytes) > 0.01  # > 1% of codebase
    ]

    # Combine all manifest content for framework detection
    all_manifests = "\n".join([
        pkg_json_raw.lower(),
        req_txt.lower(),
        pyproject.lower(),
        gemfile.lower(),
        go_mod.lower(),
        cargo.lower(),
        pom.lower(),
    ])

    frameworks = []
    for signal, name in FRAMEWORK_SIGNALS.items():
        if signal in all_manifests and name not in frameworks:
            frameworks.append(name)

    # Tools from file tree paths
    tree_paths_lower = [item["path"].lower() for item in tree if item.get("type") == "blob"]
    tools = []
    for signal, name in TOOL_SIGNALS.items():
        if any(signal in p for p in tree_paths_lower) and name not in tools:
            tools.append(name)

    return {
        "languages": languages[:10],
        "frameworks": frameworks[:10],
        "tools": tools[:10],
    }


# ──────────────────────────────────────────────────────────────────────────────
# Complexity Estimator
# ──────────────────────────────────────────────────────────────────────────────

# CI pipeline config file patterns (require workflow YAML files in repo)
CI_SIGNALS = [
    ".github/workflows",
    ".travis.yml",
    ".circleci",
    "jenkinsfile",
    ".gitlab-ci",
    "azure-pipelines.yml",
    "bitbucket-pipelines.yml",
]

# Platform deployment config files (Vercel, Netlify, etc. — no workflow YAML needed)
DEPLOYMENT_SIGNALS = [
    "vercel.json",
    ".vercelignore",
    "netlify.toml",
    "_redirects",        # Netlify redirect rules
    "render.yaml",
    "railway.json",
    "railway.toml",
    "fly.toml",
    ".fly",
    "app.yaml",          # GCP App Engine
    "heroku.yml",
    "procfile",          # Heroku
    ".platform.app.yaml", # Platform.sh
]

# Deployment platform names mapped from signal → display name
DEPLOYMENT_NAMES = {
    "vercel.json": "Vercel",
    ".vercelignore": "Vercel",
    "netlify.toml": "Netlify",
    "_redirects": "Netlify",
    "render.yaml": "Render",
    "railway.json": "Railway",
    "railway.toml": "Railway",
    "fly.toml": "Fly.io",
    ".fly": "Fly.io",
    "app.yaml": "Google App Engine",
    "heroku.yml": "Heroku",
    "procfile": "Heroku",
    ".platform.app.yaml": "Platform.sh",
}

TEST_SIGNALS = ["test", "spec", "__tests__", "tests"]
CONFIG_SIGNALS = [
    "dockerfile", ".env", "nginx.conf", "docker-compose",
    "webpack", "vite.config", "tsconfig", ".eslintrc",
]


def estimate_complexity(tree: list) -> dict:
    blobs = [item for item in tree if item.get("type") == "blob"]
    file_count = len(blobs)

    # Max folder depth
    depths = [len(item["path"].split("/")) for item in blobs]
    max_depth = max(depths) if depths else 1

    paths_lower = [item["path"].lower() for item in blobs]

    # CI: GitHub Actions / Travis / CircleCI workflow files in the repo
    has_ci = any(any(sig in p for sig in CI_SIGNALS) for p in paths_lower)

    # Deployment platform: Vercel/Netlify/Render/Railway/Fly.io config files
    detected_platforms = []
    for sig, name in DEPLOYMENT_NAMES.items():
        if any(sig in p for p in paths_lower) and name not in detected_platforms:
            detected_platforms.append(name)
    has_deployment = len(detected_platforms) > 0

    has_tests = any(any(seg in p for seg in TEST_SIGNALS) for p in paths_lower)
    has_configs = sum(1 for p in paths_lower if any(sig in p for sig in CONFIG_SIGNALS))

    # Score components (0–10)
    # Count deployment platforms as CI equivalent for complexity scoring
    has_any_automation = has_ci or has_deployment
    file_score = min(file_count / 50, 1.0) * 4          # up to 4 pts
    depth_score = min((max_depth - 1) / 6, 1.0) * 2     # up to 2 pts
    ci_score = 1.5 if has_any_automation else 0           # 1.5 pts
    test_score = 1.5 if has_tests else 0                  # 1.5 pts
    config_score = min(has_configs / 3, 1.0) * 1.0      # up to 1 pt

    raw_score = file_score + depth_score + ci_score + test_score + config_score
    score = round(min(raw_score, 10), 1)

    if score <= 3:
        level = "Low"
    elif score <= 6:
        level = "Medium"
    elif score <= 8:
        level = "High"
    else:
        level = "Very High"

    return {
        "score": score,
        "level": level,
        "file_count": file_count,
        "max_depth": max_depth,
        "has_ci": has_ci,
        "has_deployment": has_deployment,
        "deployment_platforms": detected_platforms,
        "has_tests": has_tests,
        "config_count": has_configs,
    }


# ──────────────────────────────────────────────────────────────────────────────
# README Evaluator
# ──────────────────────────────────────────────────────────────────────────────

README_SECTIONS = {
    "has_title": (r"^#\s+.+", "Has a main title (H1)"),
    "has_description": (r"(description|overview|about|what is)", "Has a description/overview"),
    "has_installation": (r"(install|setup|getting started|quick start)", "Has installation/setup guide"),
    "has_usage": (r"(usage|how to use|example|demo)", "Has usage examples"),
    "has_contributing": (r"(contribut|pull request|pr)", "Has contributing guide"),
    "has_license": (r"(license|mit|apache|gpl)", "Has license information"),
    "has_badges": (r"!\[.*?\]\(https?://.*?(badge|shield|travis|codecov|npm)", "Has status badges"),
    "has_code_blocks": (r"```", "Has code blocks"),
    "has_screenshots": (r"!\[.*?\]\(.*?\.(png|jpg|gif|svg|webp)", "Has images/screenshots"),
    "has_toc": (r"table of contents|#table-of-contents", "Has table of contents"),
    "has_api_docs": (r"api|endpoint|route|function reference", "Has API documentation"),
    "has_requirements": (r"require|prerequisite|dependency|depend", "Has requirements/prerequisites"),
}

SECTION_WEIGHTS = {
    "has_title": 10,
    "has_description": 15,
    "has_installation": 15,
    "has_usage": 15,
    "has_contributing": 8,
    "has_license": 7,
    "has_badges": 5,
    "has_code_blocks": 10,
    "has_screenshots": 5,
    "has_toc": 3,
    "has_api_docs": 5,
    "has_requirements": 7,
}

# Sanity check weights sum to 105 → normalize to 100


def evaluate_readme(readme: Optional[str]) -> dict:
    if not readme:
        return {
            "score": 0,
            "grade": "F",
            "has_readme": False,
            "checks": {k: False for k in README_SECTIONS},
            "word_count": 0,
        }

    content_lower = readme.lower()
    checks = {}
    raw_score = 0
    total_weight = sum(SECTION_WEIGHTS.values())

    for key, (pattern, _label) in README_SECTIONS.items():
        found = bool(re.search(pattern, content_lower, re.MULTILINE | re.IGNORECASE))
        checks[key] = found
        if found:
            raw_score += SECTION_WEIGHTS[key]

    # Length bonus (up to 10 extra points)
    word_count = len(readme.split())
    length_bonus = min(word_count / 300, 1.0) * 10
    normalized = (raw_score / total_weight) * 90 + length_bonus
    score = round(min(normalized, 100))

    if score >= 85:
        grade = "A"
    elif score >= 70:
        grade = "B"
    elif score >= 55:
        grade = "C"
    elif score >= 40:
        grade = "D"
    else:
        grade = "F"

    return {
        "score": score,
        "grade": grade,
        "has_readme": True,
        "checks": checks,
        "word_count": word_count,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Suggestions Generator
# ──────────────────────────────────────────────────────────────────────────────

SECTION_LABELS = {
    "has_title": "Add a clear H1 title to your README",
    "has_description": "Add a project description or overview section",
    "has_installation": "Include an Installation / Getting Started section",
    "has_usage": "Add usage examples with code snippets",
    "has_contributing": "Add a Contributing guide to encourage contributions",
    "has_license": "Specify a license (MIT, Apache, etc.)",
    "has_badges": "Add CI/coverage/version badges for credibility",
    "has_code_blocks": "Include code blocks to illustrate usage",
    "has_screenshots": "Add screenshots or GIFs to showcase the project",
    "has_toc": "Add a Table of Contents for easier navigation (for long READMEs)",
    "has_api_docs": "Document key API endpoints or public functions",
    "has_requirements": "List prerequisites and system requirements",
}


def generate_suggestions(readme_result: dict, complexity: dict, tech_stack: dict) -> list[str]:
    suggestions = []

    # README gaps
    checks = readme_result.get("checks", {})
    for key, message in SECTION_LABELS.items():
        if not checks.get(key, True):
            suggestions.append(message)

    # Complexity-based suggestions
    if complexity["file_count"] > 80 and not checks.get("has_toc"):
        suggestions.append("Large codebase — consider adding architecture docs or a project map")

    # Only suggest CI setup if there are no GitHub Actions/Travis/CircleCI workflow files.
    # Vercel / Netlify / HuggingFace Spaces auto-deploy WITHOUT needing workflow files —
    # so we only flag truly missing CI, not platform-based deployments.
    if not complexity["has_ci"] and not complexity["has_deployment"]:
        suggestions.append("Set up CI/CD pipelines (GitHub Actions, etc.) for automated testing")
    elif not complexity["has_ci"] and complexity["has_deployment"]:
        suggestions.append(
            "Consider adding GitHub Actions workflows for automated testing "
            "(deployment via platform is already configured)"
        )

    if not complexity["has_tests"]:
        suggestions.append("Add a test suite to improve code reliability and trust")

    # Tech stack suggestions
    if "Docker" not in tech_stack.get("tools", []) and complexity["file_count"] > 30:
        suggestions.append("Consider adding a Dockerfile for easy environment setup")

    return suggestions[:8]  # cap at 8


# ──────────────────────────────────────────────────────────────────────────────
# Pros / Cons Generator
# ──────────────────────────────────────────────────────────────────────────────


def generate_pros_cons(meta: dict, complexity: dict, readme_result: dict, tech_stack: dict) -> dict:
    pros = []
    cons = []

    stars = meta.get("stargazers_count", 0)
    forks = meta.get("forks_count", 0)
    open_issues = meta.get("open_issues_count", 0)
    updated_at = meta.get("updated_at", "")
    archived = meta.get("archived", False)
    has_wiki = meta.get("has_wiki", False)
    has_pages = meta.get("has_pages", False)

    # Popularity
    if stars > 1000:
        pros.append(f"⭐ Popular project with {stars:,} GitHub stars")
    elif stars > 100:
        pros.append(f"⭐ Growing community with {stars:,} stars")
    else:
        cons.append("⭐ Limited community adoption (few stars)")

    if forks > 100:
        pros.append(f"🍴 Actively forked ({forks:,} forks — widely used as a base)")

    # Maintenance
    if archived:
        cons.append("🗃️ Repository is archived — no longer actively maintained")
    elif updated_at:
        from datetime import datetime, timezone
        try:
            updated = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
            days_ago = (datetime.now(timezone.utc) - updated).days
            if days_ago < 30:
                pros.append("🔄 Actively maintained (updated recently)")
            elif days_ago < 180:
                pros.append("📅 Recently maintained (updated within 6 months)")
            else:
                cons.append(f"⏳ Last updated {days_ago // 30} months ago — may be stale")
        except Exception:
            pass

    # Issues
    if 0 < open_issues < 20:
        pros.append("🐛 Low open issue count — responsive maintenance")
    elif open_issues > 200:
        cons.append(f"🐛 High open issue count ({open_issues}) — may have unresolved bugs")

    # Documentation
    if readme_result["score"] >= 70:
        pros.append("📖 Well-documented with a comprehensive README")
    elif readme_result["score"] < 40:
        cons.append("📖 Poor documentation — hard to understand quickly")

    if has_wiki:
        pros.append("📚 Has a GitHub Wiki for extended documentation")

    if has_pages:
        pros.append("🌐 Has a GitHub Pages site (documentation/demo)")

    # Complexity
    if complexity["level"] in ("Low", "Medium"):
        pros.append(f"🧩 {complexity['level']} complexity — relatively easy to understand and contribute")
    elif complexity["level"] == "Very High":
        cons.append("🧩 Very high complexity — steep learning curve")

    if complexity["has_ci"] and complexity["has_deployment"]:
        platforms = ", ".join(complexity["deployment_platforms"])
        pros.append(f"✅ Full automation: CI pipeline + deployed on {platforms}")
    elif complexity["has_ci"]:
        pros.append("✅ CI/CD pipeline in place — automated quality checks")
    elif complexity["has_deployment"]:
        platforms = ", ".join(complexity["deployment_platforms"])
        pros.append(f"🚀 Deployed via {platforms} (auto-deploy on push)")
        # Note: no CI test pipeline, but deployment IS configured
    else:
        cons.append("⚠️ No CI/CD or deployment configuration detected")

    if complexity["has_tests"]:
        pros.append("🧪 Test suite present — higher code reliability")
    else:
        cons.append("🧪 No tests detected — reliability uncertain")

    # Tech stack
    if len(tech_stack.get("frameworks", [])) > 0:
        pros.append(f"🛠️ Uses established frameworks: {', '.join(tech_stack['frameworks'][:3])}")

    return {"pros": pros[:6], "cons": cons[:5]}


# ──────────────────────────────────────────────────────────────────────────────
# AI Summarizer
# ──────────────────────────────────────────────────────────────────────────────


def ai_summarize(readme: Optional[str], meta: dict) -> str:
    """Generate a concise project summary using HuggingFace BART or fallback heuristic."""
    fallback = meta.get("description") or "No description provided by the repository owner."

    if not readme:
        return fallback

    # Strip markdown noise before sending to BART
    clean = re.sub(r"!\[.*?\]\(.*?\)", "", readme)       # images
    clean = re.sub(r"\[.*?\]\(.*?\)", r"\\1", clean)      # links → text
    clean = re.sub(r"```[\s\S]*?```", "", clean)          # code blocks
    clean = re.sub(r"#{1,6}\s*", "", clean)               # headings
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()

    # BART works best on 512–1024 tokens; truncate to ~3000 chars
    clean = clean[:3000]

    if len(clean.split()) < 30:
        return fallback

    try:
        summarizer = get_summarizer()
        result = summarizer(
            clean,
            max_length=120,
            min_length=40,
            do_sample=False,
        )
        return result[0]["summary_text"]
    except Exception as e:
        print(f"Summarization error: {e}")
        return fallback


# ──────────────────────────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────────────────────────


@app.get("/health")
async def health():
    return {"status": "ok", "message": "GitHub Repository Analyzer is running"}


@app.post("/analyze")
async def analyze_repo(request: AnalyzeRequest):
    owner, repo_name = parse_repo_url(request.repo_url)

    # Fetch all data from GitHub
    data = await fetch_repo_data(owner, repo_name, request.github_token)

    meta = data["meta"]
    tree = data["tree"]
    readme = data["readme"]

    # Run all analysis
    tech_stack = detect_tech_stack(data)
    complexity = estimate_complexity(tree)
    readme_result = evaluate_readme(readme)
    suggestions = generate_suggestions(readme_result, complexity, tech_stack)
    pros_cons = generate_pros_cons(meta, complexity, readme_result, tech_stack)

    # AI Summary (run in threadpool to avoid blocking)
    loop = asyncio.get_event_loop()
    summary = await loop.run_in_executor(None, ai_summarize, readme, meta)

    return {
        "repo_name": f"{owner}/{repo_name}",
        "repo_url": meta.get("html_url", request.repo_url),
        "description": meta.get("description") or "No description provided.",
        "stars": meta.get("stargazers_count", 0),
        "forks": meta.get("forks_count", 0),
        "open_issues": meta.get("open_issues_count", 0),
        "language": meta.get("language"),
        "topics": meta.get("topics", []),
        "license": meta.get("license", {}).get("name") if meta.get("license") else None,
        "archived": meta.get("archived", False),
        "created_at": meta.get("created_at"),
        "updated_at": meta.get("updated_at"),
        "summary": summary,
        "tech_stack": tech_stack,
        "complexity": complexity,
        "readme_score": readme_result,
        "suggestions": suggestions,
        "pros_cons": pros_cons,
    }
