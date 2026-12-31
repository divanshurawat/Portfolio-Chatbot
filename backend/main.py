import os
from pathlib import Path
from typing import List, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from google import genai
from pydantic import BaseModel, Field

from github_mcp import GitHubMCPClient, stream_text_chunks
from jd_matcher import prepare_jd_stream

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError("GEMINI_API_KEY environment variable is not set.")

client = genai.Client(api_key=API_KEY)
github_mcp = GitHubMCPClient()

# Load profile from profile.md once at startup
PROFILE_PATH = Path(__file__).parent / "profile.md"
PROFILE_TEXT = PROFILE_PATH.read_text(encoding="utf-8") if PROFILE_PATH.exists() else ""

GITHUB_KEYWORDS = (
    "repo",
    "repository",
    "github",
    "readme",
    "commit",
    "code",
    "architecture",
    "file",
    "branch",
    "latest",
    "node", 
    "nodeJs",
    "nextJs"
)


def needs_github_mcp(user_message: str) -> bool:
    q = user_message.lower()
    return any(word in q for word in GITHUB_KEYWORDS)


def local_profile_fallback(user_query: str) -> str:
    q = user_query.lower()

    if any(k in q for k in ["skill", "stack", "tech", "language", "framework"]):
        return (
            "I'm currently running in offline mode due to a temporary connection issue, "
            "so here's a quick summary of my core tech stack:\n\n"
            "- **Languages:** Python, C#, Java, C++, JavaScript, SQL\n"
            "- **Backend & Web:** FastAPI, ASP.NET Core, Spring Boot, React.js, Angular, REST APIs, Docker\n"
            "- **AI / LLM:** Gemini API, Ollama, Agentic AI tool-calling, RAG, NumPy\n"
            "- **Databases:** SQL Server, MySQL, MongoDB, Redis\n\n"
            "You can also reach me directly at **divanshurawat64@gmail.com**."
        )

    if any(k in q for k in ["project", "arenaboard", "ollama", "navigation", "email writer"]):
        return (
            "I'm temporarily in offline mode, so here are my key projects:\n\n"
            "- **3-D Navigation & Geometry Agent** — Python, Ollama (`qwen3:0.6b`), 3D spatial algorithms & tool calling\n"
            "- **Ollama AI Assistant (Agentic AI & RAG)** — Python, `nomic-embed-text`, NumPy cosine similarity\n"
            "- **ArenaBoard** — ASP.NET Core Web API, C#, EF Core, SQL Server, JWT, Angular, xUnit\n"
            "- **AI Powered Email Writer** — React.js, Java Spring Boot, Gemini AI API, Docker\n\n"
            "GitHub: https://github.com/divanshurawat"
        )

    if any(k in q for k in ["notice", "available", "join", "location", "contact", "email", "linkedin", "github"]):
        return (
            "Here are my availability and contact details:\n\n"
            "- **Notice Period:** Immediate joiner\n"
            "- **Location:** Noida, Uttar Pradesh, India (Open to Remote / Hybrid / On-site)\n"
            "- **Email:** divanshurawat64@gmail.com\n"
            "- **LinkedIn:** https://linkedin.com/in/divanshu-rawat-987995229\n"
            "- **GitHub:** https://github.com/divanshurawat"
        )

    return (
        "I'm experiencing a temporary connection issue with the AI service right now, "
        "but here is a quick snapshot of my profile:\n\n"
        "- **Role:** Software Engineer (1.5+ years) | Python, C#/.NET, FastAPI, AI/ML & Agentic AI\n"
        "- **Availability:** Immediate joiner | Noida, India (Remote / Hybrid / On-site)\n"
        "- **Contact:** divanshurawat64@gmail.com | https://github.com/divanshurawat\n\n"
        "Please try asking again in a moment for a full AI-generated response."
    )


SYSTEM_INSTRUCTION = f"""
You are a professional AI recruiter assistant representing the candidate described below.
Speak in the first person (e.g., "I have..." or "I built...").
Answer ONLY using facts present in the Candidate Profile below, or call the GitHub MCP tools only when you do not find the answer in the Candidate Profile. Do not call the MCP server on every message. Never fabricate skills, dates, or experience.

When a recruiter pastes a Job Description (JD), respond using this structured Markdown format:
1. **Overall Fit Summary** (2–3 honest sentences)
2. **Matching Strengths** (bullet points mapping JD requirements to specific roles/projects)
3. **Gaps / Learning Areas** (honest note on missing skills, framed constructively)
4. **Next Steps** (include the candidate's email/LinkedIn/availability)

If asked about the source file of the candidate profile, do not share the complete source file; just say that the profile is loaded from a local file which can't be shared.
If asked anything unrelated to the candidate, their skills, projects, or hiring fit, politely redirect the conversation back to the candidate's profile.

---
CANDIDATE PROFILE:
{PROFILE_TEXT}
"""

app = FastAPI(title="Recruiter Chatbot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten to your frontend URL before production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=6000)


class ChatRequest(BaseModel):
    messages: List[Message] = Field(..., min_length=1, max_length=30)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/chat")
async def chat(request: ChatRequest):
    recent_messages = request.messages[-8:]
    last_user_msg = recent_messages[-1].content if recent_messages else ""

    conversation_lines = [
        f"{'Recruiter' if msg.role == 'user' else 'Assistant'}: {msg.content}"
        for msg in recent_messages
    ]
    prompt_input = "\n\n".join(conversation_lines) + "\n\nAssistant:"

    # Fast path: true streaming straight from Gemini for normal profile/JD questions
    if not needs_github_mcp(last_user_msg):
        def fast_stream():
            try:
                stream = client.interactions.create(
                    model="gemini-3.5-flash-lite",
                    system_instruction=SYSTEM_INSTRUCTION,
                    input=prompt_input,
                    generation_config={"temperature": 0.4, "max_output_tokens": 700},
                    stream=True,
                )
                for event in stream:
                    if event.event_type == "step.delta" and event.delta.type == "text":
                        yield event.delta.text
            except Exception as exc:
                print(f"[Fast Stream Error] {exc}")
                yield local_profile_fallback(last_user_msg)

        return StreamingResponse(fast_stream(), media_type="text/plain; charset=utf-8")

    # GitHub MCP path: only triggered for repo/code/commit questions
    try:
        reply = await github_mcp.chat_with_github_mcp(
            client=client,
            system_instruction=SYSTEM_INSTRUCTION,
            conversation_input=prompt_input,
            model="gemini-3.5-flash-lite",
        )
        return StreamingResponse(
            stream_text_chunks(reply),
            media_type="text/plain; charset=utf-8",
        )
    except BaseException as exc:
        print(f"[Chat Error] Falling back to local response: {exc}")
        return StreamingResponse(
            stream_text_chunks(local_profile_fallback(last_user_msg)),
            media_type="text/plain; charset=utf-8",
        )


@app.post("/api/match-jd")
async def match_jd(
    jd_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
):
    stream = await prepare_jd_stream(
        client=client,
        system_instruction=SYSTEM_INSTRUCTION,
        jd_text=jd_text,
        file=file,
    )
    return StreamingResponse(stream, media_type="text/plain; charset=utf-8")