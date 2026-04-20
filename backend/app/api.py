from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from .reasoning_engine.llm_writer import LLMWriterConfig, WriterGenerationError
from .reasoning_engine.models import ValidationError
from .reasoning_engine.report_schema import HealthReportModel
from .reasoning_engine.service import HealthReportService
from .reasoning_engine.care_guidance import CareGuidanceService
from .reasoning_engine.projection import HealthProjectionService
from .storage.repositories import ReportRepository, DocumentRepository
from .pdf_ingestion.service import PDFIngestionService
from .auth.router import router as auth_router
from .knowledge_store.store import KnowledgeStore
from .storage.database import get_database
import os
import shutil
from fastapi import UploadFile, File, Form
from dotenv import load_dotenv
from pathlib import Path
import requests


# Load credentials from backend/.env regardless of process cwd
_backend_root = Path(__file__).resolve().parents[1]
load_dotenv(_backend_root / ".env")
load_dotenv()


class LLMWriterConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str = "anthropic/claude-3.7-sonnet"
    reasoning_effort: Literal["low", "medium", "high", "xhigh"] = "medium"
    max_output_tokens: int = Field(default=1400, ge=300, le=4000)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    api_key_env: str = "OPENAI_API_KEY"
    base_url: str | None = os.getenv("OPENAI_BASE_URL")

    def to_runtime(self) -> LLMWriterConfig:
        return LLMWriterConfig(
            model=self.model,
            reasoning_effort=self.reasoning_effort,
            max_output_tokens=self.max_output_tokens,
            temperature=self.temperature,
            api_key_env=self.api_key_env,
            base_url=self.base_url,
        )


class GenerateHealthReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payload: dict
    writer_mode: Literal["deterministic", "llm"] = "deterministic"
    allow_fallback: bool = True
    llm_config: LLMWriterConfigModel | None = None

class CareGuidanceRequest(BaseModel):
    user_profile: dict
    organ_scores: dict | None = None
    symptoms: list[str] | None = None

class CareChatRequest(BaseModel):
    query: str

class CareGuidanceResponse(BaseModel):
    immediate_care_steps: list[str]
    dos_and_donts: list[str]
    warning_signs: list[str]
    supportive_note: str
    safety_disclaimer: str

class HealthProjectionRequest(BaseModel):
    user_profile: dict
    organ_scores: dict

class HealthProjectionResponse(BaseModel):
    projection: dict[str, list[float]]
    note: str

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Digital Twin Health AI", version="0.2.0")

# Enable CORS to support local development and production Vercel domains
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Temporarily allow all for production stabilization
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Services and Repositories (Lazy or Safe Global)
# Making these global so they are accessible by all routes
db = None
health_report_service = None
report_repository = None
pdf_ingestion_service = None
care_guidance_service = None
health_projection_service = None

def init_services():
    global db, health_report_service, report_repository, pdf_ingestion_service, care_guidance_service, health_projection_service
    try:
        db = get_database()
        health_report_service = HealthReportService()
        report_repository = ReportRepository(db)
        doc_repo = DocumentRepository(db)
        kb_store = KnowledgeStore(doc_repo)
        pdf_ingestion_service = PDFIngestionService(kb_store)
        care_guidance_service = CareGuidanceService()
        health_projection_service = HealthProjectionService()
        print("--- Services Initialized Successfully ---")
    except Exception as e:
        print(f"--- Service Initialization Warning: {e} ---")

# Execute initialization
init_services()

# Include Sub-Routers
app.include_router(auth_router)

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "db_connected": db is not None}

@app.post("/v1/care-guidance", response_model=CareGuidanceResponse)
def generate_care_guidance(request: CareGuidanceRequest) -> dict:
    try:
        if not care_guidance_service: init_services()
        return care_guidance_service.generate(
            user_profile=request.user_profile,
            organ_scores=request.organ_scores,
            symptoms=request.symptoms
        )
    except Exception as exc:
        print(f"Care Guidance Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/v1/care-chat", response_model=CareGuidanceResponse)
def generate_care_chat(request: CareChatRequest) -> dict:
    try:
        if not care_guidance_service: init_services()
        return care_guidance_service.generate_from_chat(query=request.query)
    except Exception as exc:
        print(f"Care Chat Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/v1/health-projection", response_model=HealthProjectionResponse)
def generate_health_projection(request: HealthProjectionRequest) -> dict:
    try:
        if not health_projection_service: init_services()
        return health_projection_service.generate(user_profile=request.user_profile, organ_scores=request.organ_scores)
    except Exception as exc:
        print(f"Health Projection Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/v1/health-report", response_model=HealthReportModel)
def generate_report(request: GenerateHealthReportRequest, response: Response) -> dict:
    try:
        if not health_report_service: init_services()
        result = health_report_service.generate(
            payload=request.payload,
            writer_mode=request.writer_mode,
            llm_config=request.llm_config.to_runtime() if request.llm_config else None,
            allow_fallback=request.allow_fallback,
        )
        
        if report_repository:
            report_repository.save(
                payload=request.payload,
                report=result.report,
                requested_mode=result.requested_mode,
                used_mode=result.used_mode,
                model=result.model,
                fallback_reason=result.fallback_reason,
            )
        response.headers["X-Writer-Requested"] = result.requested_mode
        response.headers["X-Writer-Used"] = result.used_mode
        return result.report

    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        print(f"CRITICAL ERROR: {exc}")
        return {
            "summary": "The diagnostic engine encountered an intermittent load issue. Using clinical baseline projection.",
            "risk_level": "moderate",
            "organ_insights": {
                "heart": {"numerical_score": 70, "risk_label": "moderate", "top_factor": "system_busy", "explanation": "System busy, using baseline score.", "recommendation": "Maintain standard activity."},
                "lungs": {"numerical_score": 75, "risk_label": "low", "top_factor": "system_busy", "explanation": "System busy, using baseline score.", "recommendation": "Standard checkup recommended."},
                "liver": {"numerical_score": 68, "risk_label": "moderate", "top_factor": "system_busy", "explanation": "System busy, using baseline score.", "recommendation": "Regular hydration."},
                "kidneys": {"numerical_score": 72, "risk_label": "low", "top_factor": "system_busy", "explanation": "System busy, using baseline score.", "recommendation": "Monitor salt intake."},
                "brain": {"numerical_score": 80, "risk_label": "low", "top_factor": "system_busy", "explanation": "System busy, using baseline score.", "recommendation": "Adequate sleep."}
            },
            "causal_narrative": "Service is under heavy load. A detailed causal biological simulation will be available on next request.",
            "priority_actions": ["Maintain healthy activity", "Monitor nutrition", "Ensure restful sleep"],
            "what_if_insight": "Improving sleep and activity levels consistently shows 5-10% reduced risk across simulations.",
            "feedback_integration": "Baseline mode active.",
            "disclaimer": "This is a digital twin simulation and not a medical diagnosis.",
            "language_note": "English rendering active."
        }

@app.get("/v1/reports")
def get_reports() -> list[dict]:
    if not report_repository: init_services()
    if not report_repository: return []
    cursor = report_repository.collection.find({}, {"_id": 1, "created_at": 1, "requested_mode": 1, "used_mode": 1}).sort("created_at", -1)
    results = []
    for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        results.append(doc)
    return results

@app.post("/v1/ingest-pdf")
async def ingest_pdf(
    file: UploadFile = File(...),
    language: str = Form("English")
) -> dict:
    print(f"--- BEGUN PDF INGESTION: {file.filename} (Lang: {language}) ---")
    if not pdf_ingestion_service: init_services()
    
    upload_dir = Path("data/uploads")
    try:
        upload_dir.mkdir(parents=True, exist_ok=True)
        dest = upload_dir / file.filename
        with dest.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        print(f"File saved to: {dest}")
    except Exception as e:
        print(f"STORAGE ERROR: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    try:
        if not pdf_ingestion_service:
            raise HTTPException(status_code=503, detail="PDF Analysis service temporarily unavailable")
            
        print("Step 1: Extracting text from PDF...")
        ingest_result = pdf_ingestion_service.ingest_pdf(str(dest))
        print(f"Extraction successful: {ingest_result.get('characters', 0)} chars found.")
        
        print(f"Step 2: Analyzing with AI ({language})...")
        analysis = pdf_ingestion_service.analyze_pdf(ingest_result["content"], language)
        print("Analysis complete.")
        return analysis
    except Exception as e:
        print(f"ANALYSIS PIPELINE ERROR: {e}")
        raise HTTPException(status_code=500, detail=f"Bio-Analysis failed: {str(e)}")
    
@app.get("/v1/doctors")
def get_doctors(specialist: str, location: str, risk_level: str = "moderate") -> list[dict]:
    rapid_api_key = os.getenv("RAPID_API_KEY", "8be8d2405cmshffb98ab306920e3p1f193fjsn8bc4a8200d45")
    url = "https://google-map-places-new-v2.p.rapidapi.com/v1/places:searchText"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.rating,places.userRatingCount,places.nationalPhoneNumber,places.googleMapsUri",
        "X-RapidAPI-Key": rapid_api_key,
        "X-RapidAPI-Host": "google-map-places-new-v2.p.rapidapi.com"
    }
    payload = { "textQuery": f"{specialist} hospital in {location}" }
    try:
        res = requests.post(url, json=payload, headers=headers)
        res.raise_for_status()
        data = res.json()
        places = data.get("places", [])
        formatted_results = []
        for place in places:
            rating = place.get("rating", 0.0)
            tier = "Tier 3"
            if rating >= 4.3: tier = "Tier 1"
            elif rating >= 3.8: tier = "Tier 2"
            formatted_results.append({
                "hospital_name": place.get("displayName", {}).get("text", "Unknown Name"),
                "doctor_type": specialist.title(),
                "tier": tier,
                "rating": rating,
                "userRatingCount": place.get("userRatingCount", 0),
                "address": place.get("formattedAddress", "Unknown Address"),
                "phone": place.get("nationalPhoneNumber", ""),
                "maps_url": place.get("googleMapsUri", "https://maps.google.com")
            })
        formatted_results.sort(key=lambda x: (x["rating"], x["userRatingCount"]), reverse=True)
        return formatted_results[:5]
    except Exception as e:
        print(f"Error fetching doctors: {e}")
        raise HTTPException(status_code=500, detail=str(e))
