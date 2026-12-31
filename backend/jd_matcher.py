import os
import tempfile
from pathlib import Path
from typing import Iterator

from fastapi import HTTPException, UploadFile
from google import genai

ALLOWED_MIME_TYPES = {"application/pdf", "image/jpeg", "image/png"}
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB

MATCH_PROMPT = (
    "Extract the full Job Description (from the provided text, PDF, or image), "
    "compare it strictly against the Candidate Profile, and respond with:\n"
    "1. **Verdict** (Strong Match / Moderate Match / Partial Match — be honest)\n"
    "2. **Overall Fit Summary** (2–3 sentences)\n"
    "3. **Matching Strengths** (bullet points linking JD requirements to specific roles/projects)\n"
    "4. **Gaps / Missing Requirements** (honest note on missing skills, framed constructively)\n"
    "5. **Next Steps** (include email, LinkedIn, and immediate availability)"
)


async def prepare_jd_stream(
    client: genai.Client,
    system_instruction: str,
    jd_text: str | None = None,
    file: UploadFile | None = None,
    model: str = "gemini-3.8-flash",
    ) -> Iterator[str]:
    """
    Validates text/file input, uploads any PDF/JPEG/PNG to Gemini Files API,
    and returns a generator that streams the JD match evaluation while cleaning
    up temporary and uploaded files afterward.
    """
    if not jd_text and not file:
        raise HTTPException(
            status_code=400,
            detail="Please provide either copied JD text or upload a PDF/JPEG/PNG file.",
        )

    uploaded_gemini_file = None
    temp_path = None
    prompt_parts = []

    try:
        if file:
            if file.content_type not in ALLOWED_MIME_TYPES:
                raise HTTPException(
                    status_code=400,
                    detail="Unsupported file type. Upload a PDF, JPEG, or PNG.",
                )

            data = await file.read()
            if len(data) > MAX_FILE_BYTES:
                raise HTTPException(status_code=400, detail="File exceeds 10 MB limit.")

            suffix = Path(file.filename or "jd").suffix or ".bin"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(data)
                temp_path = tmp.name

            # Upload to Gemini Files API and place the document/image first
            uploaded_gemini_file = client.files.upload(file=temp_path)
            part_type = "document" if file.content_type == "application/pdf" else "image"
            prompt_parts.append(
                {
                    "type": part_type,
                    "uri": uploaded_gemini_file.uri,
                    "mime_type": uploaded_gemini_file.mime_type,
                }
            )

        if jd_text and jd_text.strip():
            prompt_parts.append(
                {
                    "type": "text",
                    "text": f"Job Description Text:\n{jd_text.strip()[:6000]}",
                }
            )

        prompt_parts.append({"type": "text", "text": MATCH_PROMPT})

        def event_stream() -> Iterator[str]:
            try:
                stream = client.interactions.create(
                    model=model,
                    system_instruction=system_instruction,
                    input=prompt_parts,
                    generation_config={"temperature": 0.3, "max_output_tokens": 1800},
                    stream=True,
                )
                for event in stream:
                    if event.event_type == "step.delta" and event.delta.type == "text":
                        yield event.delta.text
            finally:
                if uploaded_gemini_file:
                    try:
                        client.files.delete(name=uploaded_gemini_file.name)
                    except Exception:
                        pass
                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

        return event_stream()

    except HTTPException:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
        raise
    except Exception as exc:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(status_code=500, detail=str(exc))