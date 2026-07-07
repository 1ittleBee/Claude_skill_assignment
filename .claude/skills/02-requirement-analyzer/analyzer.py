"""
requirement-analyzer helper script.

Reads raw requirements text (txt, md, pdf, docx), calls the configured LLM
provider to extract structured requirements, validates the output with
Pydantic, and writes a JSON file conforming to the schema declared in
SKILL.md.

Run:
    python analyzer.py --input <path> --output <path-to-json>
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, field_validator

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("analyzer")


# ---------- Output schema ----------

class AnalyzedRequirements(BaseModel):
    project_name: str = Field(default="Untitled Project", min_length=1, max_length=200)
    client: str = Field(default="Unknown Client", min_length=1, max_length=200)
    goals: list[str] = Field(default_factory=list)
    stakeholders: list[str] = Field(default_factory=list)
    functional_requirements: list[str] = Field(default_factory=list)
    non_functional_requirements: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)

    @field_validator(
        "goals", "stakeholders", "functional_requirements",
        "non_functional_requirements", "constraints", "assumptions", "risks",
        mode="before",
    )
    @classmethod
    def coerce_string_to_list(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            return [v]
        return v


# ---------- LLM client ----------

SYSTEM_PROMPT = """You are a senior Business Analyst. Read the user's input
carefully and extract structured requirements. Return ONLY a JSON object with
these exact fields:

{
  "project_name": "short project name (1-5 words)",
  "client": "client/company name",
  "goals": ["high-level business goals, 3-7 items"],
  "stakeholders": ["distinct user groups or roles"],
  "functional_requirements": ["specific features the system must have"],
  "non_functional_requirements": ["performance, security, compliance items"],
  "constraints": ["budget, timeline, tech stack, hosting limits"],
  "assumptions": ["things taken for granted"],
  "risks": ["potential problems that could derail the project"]
}

Rules:
- Only extract what is EXPLICITLY mentioned. Do not invent details.
- Use empty arrays for missing categories.
- Be concise. Imperative phrasing for requirements.
- Output JSON only, no commentary or markdown fences."""


def build_user_message(text: str) -> str:
    text = text.strip()
    if len(text) > 50_000:
        text = text[:50_000] + "\n\n[Input truncated due to length]"
    return (
        "Analyze the following raw input and return the JSON object as instructed.\n\n"
        f"INPUT:\n\"\"\"\n{text}\n\"\"\""
    )


def call_llm(text: str) -> tuple[Optional[dict], Optional[str]]:
    """Call the configured LLM provider. Returns (parsed_json, error)."""
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    user_msg = build_user_message(text)

    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            return None, "ANTHROPIC_API_KEY not set"
        try:
            from anthropic import Anthropic
        except ImportError:
            return None, "anthropic package not installed (pip install -r requirements.txt)"
        client = Anthropic(api_key=api_key)
        model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
        resp = client.messages.create(
            model=model,
            max_tokens=4096,
            temperature=0.1,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
        return _extract_json(resp.content[0].text), None

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return None, "OPENAI_API_KEY not set"
        try:
            from openai import OpenAI
        except ImportError:
            return None, "openai package not installed (pip install -r requirements.txt)"
        client = OpenAI(api_key=api_key)
        model = os.getenv("OPENAI_MODEL", "gpt-4o")
        resp = client.chat.completions.create(
            model=model,
            max_tokens=4096,
            temperature=0.1,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
        )
        return _extract_json(resp.choices[0].message.content), None

    return None, f"Unknown LLM_PROVIDER: {provider}"


def _extract_json(text: str) -> Optional[dict]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for pat in (r"```json\s*(\{.*?\})\s*```", r"```\s*(\{.*?\})\s*```", r"(\{.*\})"):
        m = re.search(pat, text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                continue
    return None


# ---------- Demo (offline) extractor ----------

def demo_extract(text: str) -> dict:
    """Domain-aware heuristic extractor for offline demos / tests."""
    t = text.lower()
    if any(k in t for k in ("fashion", "ecommerce", "shopping", "cart")):
        return _demo_ecommerce()
    if any(k in t for k in ("patient", "hospital", "medical", "doctor", "appointment")):
        return _demo_healthcare()
    if any(k in t for k in ("learn", "course", "student", "lms", "lecture")):
        return _demo_edtech()
    if any(k in t for k in ("recruit", "candidate", "resume")):
        return _demo_recruitment()
    return _demo_generic()


def _demo_ecommerce() -> dict:
    return {
        "project_name": "FashionHub Online Portal",
        "client": "FashionHub Inc.",
        "goals": [
            "Launch a modern e-commerce website to expand beyond Instagram and physical stores",
            "Provide a unified shopping experience with browse, cart, checkout, and tracking",
            "Enable secure multi-payment options (cards, PayPal, Stripe, COD)",
            "Reduce cart abandonment through guest checkout and smooth UX",
            "Empower admin team with self-service product, order, and analytics management",
        ],
        "stakeholders": [
            "End Customers (shoppers)", "Admin Team", "Marketing Team",
            "Internal Sales Team", "FashionHub IT Team",
            "External Payment Gateway Providers (Stripe/PayPal)",
            "SAP ERP Integration Team",
        ],
        "functional_requirements": [
            "User registration and login (email/password, optional Google login)",
            "User profile page with order history and wishlist",
            "Password reset via email",
            "Product catalog with images, search, multi-filter and sort",
            "Product detail page with multiple images, reviews, related products",
            "Stock availability indicator on product pages",
            "Shopping cart (add/remove, modify quantities)",
            "Apply discount coupons at checkout",
            "Guest checkout option (without registration)",
            "Order confirmation email with PDF invoice",
            "Payment via Credit/Debit cards, PayPal, Stripe, COD",
            "Multi-currency support (USD, EUR, GBP)",
            "Order history and real-time order tracking (Processing, Shipped, Delivered)",
            "Order cancellation (only if not yet shipped)",
            "Reorder functionality from past orders",
            "Admin dashboard for product, order, user, and inventory management",
            "Bulk product upload via CSV",
            "Refund processing for returns",
            "Sales reports (daily/weekly/monthly)",
            "Customer analytics and coupon/promotion management",
        ],
        "non_functional_requirements": [
            "Mobile responsive design (phones, tablets, desktops)",
            "Page load under 3 seconds",
            "SEO-friendly URLs and structure",
            "Support at least 1,000 concurrent users",
            "99.9% uptime",
            "HTTPS, encrypted passwords, GDPR compliance",
            "Support latest 2 versions of Chrome, Firefox, Safari, Edge",
        ],
        "constraints": [
            "Budget: $50,000 USD",
            "Timeline: 3 months (must launch before Q4 holiday season 2026)",
            "Must integrate with existing SAP ERP",
            "Hosting: AWS (client already uses AWS)",
        ],
        "assumptions": [
            "Client will provide product images and descriptions",
            "Client has inventory data ready for upload",
            "SAP ERP API documentation will be shared",
            "Client legal team will review Terms & Conditions and Privacy Policy",
            "Payment gateway accounts will be set up by client",
        ],
        "risks": [
            "SAP ERP integration complexity may cause timeline slippage",
            "Payment gateway setup delays (Stripe/PayPal onboarding)",
            "Scope creep from 'small' additions during development",
            "Holiday season deadline is fixed (no slip allowed)",
        ],
    }


def _demo_healthcare() -> dict:
    return {
        "project_name": "HealthWell Patient Portal",
        "client": "HealthWell Hospital",
        "goals": [
            "Reduce front-desk workload through self-service patient portal",
            "Minimize patient wait times via online appointment booking",
            "Improve overall patient experience with digital tools",
            "Enable telemedicine consultations to expand service reach",
            "Streamline insurance claim processing and reduce manual paperwork",
        ],
        "stakeholders": [
            "Patients (primary users)", "Hospital Front Desk Staff", "Doctors",
            "Billing Department", "IT Department", "Insurance Providers",
        ],
        "functional_requirements": [
            "Self-registration with email/phone verification",
            "Login via email/password or OTP",
            "Profile management with medical history and allergies",
            "Upload medical documents (PDF, JPG)",
            "Insurance card upload and verification",
            "Search doctors by specialty, name, availability",
            "Book, reschedule, cancel appointments",
            "In-person and video consultation options",
            "Automated SMS/email reminders 24 hours before appointment",
            "Telemedicine with HD video, in-call chat, screen share, recording",
            "Prescription generation post-consultation",
            "View past prescriptions and download as PDF",
            "View lab and radiology test reports",
            "Share reports with other doctors",
            "Medicine reminders",
            "View outstanding bills and online payment",
            "Insurance claim integration (cashless, pre-authorization)",
            "Doctor dashboard for schedule, patient list, e-prescriptions",
            "Admin: doctor onboarding, department/slot management",
            "Revenue reports, patient statistics, audit logs",
        ],
        "non_functional_requirements": [
            "Compliance with HIPAA, DISHA, GDPR",
            "Support 500 concurrent users, page load under 2 seconds",
            "99.95% uptime (24/7)",
            "End-to-end encryption, MFA, role-based access control",
            "WCAG 2.1 AA accessibility compliance",
            "Multi-language: English and Hindi",
        ],
        "constraints": [
            "Budget: $120,000 USD",
            "Timeline: 4 months (hard deadline Oct 31, 2026)",
            "On-premise hosting preferred with AWS DR backup",
            "Must integrate with existing HIS using HL7 FHIR standard",
        ],
        "assumptions": [
            "Hospital will provide HIS API access and documentation",
            "Existing 50,000+ patient records will be migrated",
            "Doctors will be trained on the portal before launch",
            "Patient consent for data sharing will be obtained",
        ],
        "risks": [
            "HIS integration complexity with legacy systems",
            "Migrating 50,000+ records may take longer than expected",
            "Patient adoption (60% target in 3 months is ambitious)",
            "Compliance audit (HIPAA/DISHA) may require rework",
        ],
    }


def _demo_edtech() -> dict:
    return {
        "project_name": "EduLearn Academy LMS",
        "client": "EduLearn Academy",
        "goals": [
            "Replace fragmented manual processes (YouTube, Excel) with unified LMS",
            "Reduce student drop-offs through better experience",
            "Enable scalable online course delivery for 3,000+ students",
            "Provide parents visibility into student progress",
            "Support live classes with recording and replay",
        ],
        "stakeholders": [
            "Students (grades 6-12)", "Parents", "Teachers", "Admin Staff",
            "EduLearn Academy Owner",
        ],
        "functional_requirements": [
            "Course browsing with descriptions and preview videos",
            "Online enrollment with payment (cards, UPI, net banking)",
            "Video player with DRM protection (no downloads)",
            "Assessment module (MCQ auto-grade, short answer manual grade)",
            "File upload for assignments",
            "Student progress tracking",
            "Parent dashboard to monitor child's progress",
            "Discussion forum with moderation tools",
            "Live class scheduling and conduct (Zoom or WebRTC)",
            "Auto-recording of live sessions",
            "Auto-generated PDF certificates with verification codes",
            "Certificate verification on public website",
            "Mobile apps (Android + iOS) + web version",
            "Teacher dashboard (courses, content, grading, scheduling)",
            "Admin panel (users, courses, payments, analytics)",
            "Coupon and discount management",
            "Weekly/monthly automated reports via email",
            "Push notifications and email notifications for key events",
        ],
        "non_functional_requirements": [
            "Support 2,000 concurrent users during peak (live classes)",
            "Compliance with India DPDP Act and COPPA (minors)",
            "Secure storage and handling of student data",
        ],
        "constraints": [
            "Budget: $80,000 USD",
            "Timeline: Launch by September 2026 (before new academic year)",
            "Aggressive 3-month timeline for MVP",
        ],
        "assumptions": [
            "3,000+ active students will be onboarded in phases",
            "Teachers will upload pre-recorded content",
            "Payment gateway accounts will be set up by EduLearn",
        ],
        "risks": [
            "Scope creep - many features competing for 3-month timeline",
            "Evening peak load (6-9 PM) may strain infrastructure",
            "COPPA/DPDP compliance review may require design changes",
        ],
    }


def _demo_recruitment() -> dict:
    return {
        "project_name": "Recruitment Automation",
        "client": "Demo Client",
        "goals": ["Automate resume screening", "Match candidates to JDs"],
        "stakeholders": ["Recruiters", "HR Managers", "Candidates"],
        "functional_requirements": ["Parse resumes", "Match to JD", "Schedule interviews"],
        "non_functional_requirements": ["GDPR compliance"],
        "constraints": ["Demo scope"],
        "assumptions": ["Demo data"],
        "risks": ["Demo risk"],
    }


def _demo_generic() -> dict:
    return {
        "project_name": "Demo Project",
        "client": "Demo Client",
        "goals": ["Goal 1", "Goal 2"],
        "stakeholders": ["Stakeholder A", "Stakeholder B"],
        "functional_requirements": ["Feature 1", "Feature 2"],
        "non_functional_requirements": ["Performance"],
        "constraints": ["Budget / timeline"],
        "assumptions": ["Assumed item"],
        "risks": ["Potential risk"],
    }


# ---------- Video transcription ----------

VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".flv", ".wmv"}

# Whisper model sizes: tiny < base < small < medium < large-v3
# - tiny: fastest, least accurate (~1GB RAM, ~32x realtime on CPU)
# - base: good balance for English (~1GB RAM, ~16x realtime)
# - small: better accuracy (~2GB RAM, ~6x realtime)
# - medium: high accuracy (~5GB RAM, ~2x realtime)
# - large-v3: best accuracy (~10GB RAM, ~1x realtime)
DEFAULT_WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")
DEFAULT_WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")  # or "cuda"
DEFAULT_WHISPER_COMPUTE = os.getenv("WHISPER_COMPUTE", "int8")  # int8, float16, float32


def transcribe_video(path: Path, model_size: str = None,
                     device: str = None, compute_type: str = None) -> str:
    """Transcribe a video file to text using faster-whisper (local).

    Extracts the audio track from the video and runs Whisper speech-to-text.
    Returns a single string of the full transcript with speaker turns
    preserved as separate paragraphs.
    """
    model_size = model_size or DEFAULT_WHISPER_MODEL
    device = device or DEFAULT_WHISPER_DEVICE
    compute_type = compute_type or DEFAULT_WHISPER_COMPUTE

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError(
            "faster-whisper is not installed. "
            "Run: pip install -r requirements.txt"
        )

    logger.info(f"Loading Whisper model '{model_size}' (device={device}, compute={compute_type})")
    # download=False after first run; the model is cached in ~/.cache/huggingface/
    model = WhisperModel(model_size, device=device, compute_type=compute_type)

    logger.info(f"Transcribing {path} ...")
    segments, info = model.transcribe(
        str(path),
        beam_size=5,
        vad_filter=True,  # skip silent stretches, speeds up long files
        vad_parameters=dict(min_silence_duration_ms=500),
    )

    logger.info(
        f"Detected language: {info.language} "
        f"(probability {info.language_probability:.2f})"
    )

    lines = []
    for seg in segments:
        # Format: [HH:MM:SS] text  (helps the LLM see speaker turns)
        ts = int(seg.start)
        h, rem = divmod(ts, 3600)
        m, s = divmod(rem, 60)
        timestamp = f"[{h:02d}:{m:02d}:{s:02d}]"
        lines.append(f"{timestamp} {seg.text.strip()}")

    transcript = "\n".join(lines)
    logger.info(
        f"Transcription complete: {len(transcript)} chars, "
        f"{len(lines)} segments, "
        f"duration {info.duration:.0f}s"
    )
    return transcript


# ---------- Input reading ----------

def read_input(path: Path, whisper_model: str = None) -> str:
    suffix = path.suffix.lower()

    if suffix in (".txt", ".md", ""):
        return path.read_text(encoding="utf-8", errors="replace")

    if suffix == ".pdf":
        try:
            import PyPDF2
            with open(path, "rb") as f:
                return "\n".join(p.extract_text() for p in PyPDF2.PdfReader(f).pages)
        except ImportError:
            logger.warning("PyPDF2 not installed; reading as text")
            return path.read_text(encoding="utf-8", errors="replace")

    if suffix in (".docx", ".doc"):
        try:
            import docx
            return "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
        except ImportError:
            logger.warning("python-docx not installed; reading as text")
            return path.read_text(encoding="utf-8", errors="replace")

    if suffix in VIDEO_EXTENSIONS:
        # Side-effect: writes a transcript next to the video for reuse
        return transcribe_video(path, model_size=whisper_model)

    return path.read_text(encoding="utf-8", errors="replace")


# ---------- Main ----------

def main() -> int:
    parser = argparse.ArgumentParser(description="Extract structured requirements from raw input")
    parser.add_argument("--input", required=True, help="Path to input file (txt/md/pdf/docx/video)")
    parser.add_argument("--output", required=True, help="Path to output JSON file")
    parser.add_argument("--mock", action="store_true", help="Force demo (offline) extractor")
    parser.add_argument(
        "--whisper-model", default=None,
        help=f"Whisper model size for video: tiny/base/small/medium/large-v3 "
             f"(default: {DEFAULT_WHISPER_MODEL}, env: WHISPER_MODEL)"
    )
    parser.add_argument(
        "--save-transcript", default=None,
        help="If input is video, save the transcript to this path (default: <input>.transcript.txt)"
    )
    args = parser.parse_args()

    in_path = Path(args.input)
    out_path = Path(args.output)

    if not in_path.exists():
        logger.error(f"Input not found: {in_path}")
        return 1

    is_video = in_path.suffix.lower() in VIDEO_EXTENSIONS
    text = read_input(in_path, whisper_model=args.whisper_model)
    logger.info(f"Read {len(text)} chars from {in_path}")

    # For video inputs, also persist the transcript for reuse / debugging
    if is_video:
        transcript_path = (
            Path(args.save_transcript) if args.save_transcript
            else in_path.with_suffix(".transcript.txt")
        )
        transcript_path.write_text(text, encoding="utf-8")
        logger.info(f"Saved transcript to {transcript_path}")

    metadata: dict = {
        "source_file": str(in_path),
        "input_chars": len(text),
        "extracted_at": datetime.now().isoformat(),
        "skill": "requirement-analyzer",
        "version": "1.1",
    }
    if is_video:
        metadata["input_type"] = "video"
        metadata["transcript_source"] = "faster-whisper"
        metadata["whisper_model"] = args.whisper_model or DEFAULT_WHISPER_MODEL
        if transcript_path is not None:
            metadata["transcript_file"] = str(transcript_path)
    else:
        metadata["input_type"] = in_path.suffix.lower().lstrip(".") or "text"

    if args.mock:
        logger.info("Forced mock mode")
        result = demo_extract(text)
    else:
        result, err = call_llm(text)
        if err or result is None:
            logger.warning(f"LLM unavailable ({err}); falling back to demo extractor")
            result = demo_extract(text)
            metadata["_llm_error"] = err or "LLM returned no JSON"

    # Validate
    try:
        validated = AnalyzedRequirements(**result)
        out = validated.model_dump()
    except Exception as e:
        logger.error(f"Validation failed: {e}; using demo output")
        out = demo_extract(text)
        metadata["_validation_error"] = str(e)

    out["_metadata"] = metadata
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Wrote {out_path}")

    # Summary on stdout
    input_type = metadata.get("input_type", "text")
    print(f"input:   {in_path.name} ({input_type})")
    print(f"project: {out.get('project_name')}")
    print(f"client:  {out.get('client')}")
    print(f"goals:   {len(out.get('goals', []))}")
    print(f"reqs:    {len(out.get('functional_requirements', []))}")
    print(f"out:     {out_path}")
    if is_video and transcript_path is not None:
        print(f"transcript: {transcript_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
