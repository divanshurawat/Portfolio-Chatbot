# Divanshu Rawat — AI Recruiter Assistant

A full-stack, ChatGPT/Gemini-style AI recruiter chatbot that answers questions about my background, projects, and skills, and evaluates Job Description (JD) fit using copied text, PDFs, or images (JPEG/PNG).

## Features

- **Conversational Q&A with Streaming:** Real-time word-by-word responses powered by Google Gemini (`gemini-3.5-flash-lite`) via the `google-genai` Interactions API.
- **Multimodal JD Matcher (`/api/match-jd`):** Recruiters can paste a Job Description or upload a **PDF, JPEG, or PNG** screenshot; Gemini extracts the requirements and returns a structured fit evaluation (*Overall Fit Summary, Matching Strengths, Gaps / Learning Areas, and Next Steps*).
- **Grounded Profile Knowledge (`profile.md`):** Answers strictly from a structured Markdown profile covering experience, projects, tech stack, DSA achievements, C++ foundation, and availability[cite: 12].
- **On-Demand GitHub MCP Integration:** Connects to GitHub's official read-only remote MCP server (`https://api.githubcopilot.com/mcp/readonly`) over Streamable HTTP when recruiters ask about live repository details, code structure, or READMEs not covered in `profile.md`[cite: 12].
- **Multi-Layer Fallback Reliability:** If GitHub MCP is slow/unreachable or Gemini fails, the backend automatically falls back to direct Gemini streaming or a local profile-based response instead of crashing[cite: 12].
- **Direct Resume Download & Quick Links:** Header buttons for direct PDF resume download, GitHub, LinkedIn, Email, and quick-start prompt chips.

## How It Works

1. **Frontend (React + Vite + Tailwind CSS):** Maintains conversation state in memory, sends the recent chat history to `/api/chat` (or `FormData` with an optional PDF/image to `/api/match-jd`), and renders streamed Markdown responses using `react-markdown` and `remark-gfm`.
2. **Backend (FastAPI + Python):**
   - Loads `backend/profile.md` once at startup into the system instruction[cite: 12].
   - Trims conversation history to the last 8 messages to keep latency low[cite: 12, 13].
   - Routes standard profile questions directly to Gemini with true streaming (`stream=True`)[cite: 12].
   - Routes repository/code-specific questions through `github_mcp.py` (with a 5s connect timeout, cached tool schemas, and a 2-minute cooldown on failures)[cite: 12].
   - Delegates PDF/JPEG/PNG uploads to `jd_matcher.py`, which uploads files to the Gemini Files API, streams the match analysis, and cleans up temporary/remote files afterward[cite: 12, 13].

## Tech Stack

- **Frontend:** React, Vite, Tailwind CSS, `react-markdown`, `remark-gfm`, `lucide-react`
- **Backend:** Python, FastAPI, Uvicorn, Pydantic, `python-dotenv`, `python-multipart`, `httpx`[cite: 12]
- **AI & Tools:** Google Gemini API (`google-genai`), Official GitHub Remote MCP Server (`mcp` Python SDK)[cite: 12]
- **Deployment:** Vercel (Frontend) + Render (Backend)

## Project Structure

```text
MyInfoChatBot/
├── backend/
│   ├── main.py              # FastAPI app, routes, CORS, fallback handler
│   ├── jd_matcher.py        # Multimodal JD validation, Gemini Files API upload & matching
│   ├── github_mcp.py        # Read-only GitHub remote MCP client & tool-calling loop
│   ├── profile.md           # Structured candidate profile (source of truth)
│   ├── requirements.txt     # Python dependencies
│   └── .env                 # Environment variables (not committed)
└── frontend/
    ├── src/
    │   ├── App.jsx          # Main ChatGPT/Gemini-style UI & streaming client
    │   └── index.css        # Tailwind CSS & Markdown styling
    ├── package.json
    └── vite.config.js
```[cite: 12]

## Prerequisites

- **Python 3.10+**
- **Node.js 18+** & `npm`
- **Google Gemini API Key** (free tier via [Google AI Studio](https://aistudio.google.com/apikey))
- **GitHub Fine-Grained PAT** *(optional)* — read-only access to public repositories for live GitHub MCP lookups[cite: 12]

## Environment Variables

### Backend (`backend/.env`)
```env
GEMINI_API_KEY=your_gemini_api_key_here
GITHUB_PAT=github_pat_your_readonly_token_here   # Optional: required only for GitHub MCP
```[cite: 12]

### Frontend (`frontend/.env` or Vercel Env Vars)
```env
VITE_API_URL=[http://127.0.0.1:8000](http://127.0.0.1:8000)