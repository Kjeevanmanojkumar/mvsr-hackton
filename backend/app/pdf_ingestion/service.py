from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from ..knowledge_store.store import KnowledgeStore
from ..reasoning_engine.llm_writer import LLMWriterConfig
from openai import OpenAI
import json
import os


class PDFIngestionService:
    def __init__(self, knowledge_store: KnowledgeStore, config: LLMWriterConfig | None = None) -> None:
        self.knowledge_store = knowledge_store
        self.config = config or LLMWriterConfig()
        self._client = None

    @property
    def client(self) -> OpenAI | None:
        if self._client is not None:
            return self._client
        api_key = os.getenv(self.config.api_key_env)
        if api_key:
            self._client = OpenAI(
                api_key=api_key,
                base_url=self.config.base_url if self.config.base_url else None
            )
        return self._client

    def ingest_pdf(self, pdf_path: str, title: str | None = None) -> dict[str, object]:
        path = Path(pdf_path)
        reader = PdfReader(str(path))
        pages: list[str] = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
        content = "\n\n".join(pages).strip()
        resolved_title = title or path.stem
        document_id = self.knowledge_store.ingest_text_document(
            source_type="pdf",
            title=resolved_title,
            source_ref=str(path.resolve()),
            content=content,
            metadata={"pages": len(reader.pages)},
        )

        extracted_data = {}
        if self.client:
            extracted_data = self._extract_clinical_values(content)

        return {
            "document_id": document_id,
            "title": resolved_title,
            "pages": len(reader.pages),
            "characters": len(content),
            "extracted_data": extracted_data,
            "content": content,
        }

    def analyze_pdf(self, content: str, language: str) -> dict[str, object]:
        """Use LLM to generate a structured health analysis from document content."""
        if not self.client:
            return {
                "summary": "AI Analysis unavailable (API Key missing).",
                "key_findings": ["Could not parse report without LLM configuration."],
                "organ_impacts": {},
                "recommendations": [],
                "language": language
            }

        system_prompt = (
            f"You are a senior clinical health analyst. Analyze the provided medical report and generate a personalized health analysis in {language}.\n\n"
            "The response MUST be a valid JSON object with these exact keys:\n"
            "1. 'summary': A high-level 2-3 sentence overview.\n"
            "2. 'key_findings': An array of strings describing significant anomalies or normal results.\n"
            "3. 'organ_impacts': An object mapping 'heart', 'liver', 'lungs', 'kidneys', 'brain' to impact descriptions.\n"
            "4. 'recommendations': An array of actionable lifestyle or medical next steps.\n"
            "5. 'language': The language used ({language}).\n"
            "6. 'primary_specialist_needed': Based on the highest risk organ, state the single specialist needed explicitly (e.g., 'cardiologist', 'pulmonologist', 'nephrologist', 'gastroenterologist', 'neurologist', or 'general physician').\n"
            "7. 'risk_level': 'critical', 'high', 'moderate', 'low', or 'healthy'.\n\n"
            "CRITICAL: All descriptive text MUST be written in the requested language. Return ONLY the JSON object."
        )

        try:
            response = self.client.chat.completions.create(
                model=self.config.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Analyze this medical report:\n\n{content[:6000]}"},
                ],
                max_tokens=2000,
                response_format={"type": "json_object"},
            )
            raw = response.choices[0].message.content
            if not raw or not raw.strip():
                raise ValueError("AI returned an empty response")
            return json.loads(raw)
        except json.JSONDecodeError as e:
            print(f"PDF Analysis JSON Parse Error: {e}")
            return {
                "summary": "The AI returned an unexpected format. Please try again.",
                "key_findings": ["AI response could not be parsed. Try re-uploading the report."],
                "organ_impacts": {},
                "recommendations": ["Ensure your medical report contains readable text (not a scanned image)."],
                "language": language
            }
        except Exception as e:
            print(f"PDF Analysis Error: {e}")
            return {
                "summary": "AI analysis service is currently unavailable.",
                "key_findings": ["Please check that your AI API key is configured correctly.", str(e)],
                "organ_impacts": {},
                "recommendations": ["Contact support if this issue persists."],
                "language": language
            }

    def _extract_clinical_values(self, text: str) -> dict[str, object]:
        system_prompt = (
            "You are a medical lab report parser. Extract specific health values from the provided text into JSON format. "
            "Fields to look for: age, bmi, heart_rate, hba1c, fasting_glucose, creatinine, egfr, alt, ast, blood_pressure, smoker (boolean), alcohol_units_per_week. "
            "Return JSON only. If a value is not found, do not include the key."
        )
        try:
            response = self.client.chat.completions.create(
                model=self.config.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Extract values from this text:\n\n{text[:4000]}"},
                ],
                max_tokens=1000,
                response_format={"type": "json_object"},
            )
            return json.loads(response.choices[0].message.content)
        except Exception:
            return {}
