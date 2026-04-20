import os
import json
from openai import OpenAI
from pydantic import BaseModel, Field

class CareGuidanceService:
    def __init__(self, model: str = "anthropic/claude-3.7-sonnet", api_key_env: str = "OPENAI_API_KEY", base_url: str | None = None):
        self.model = model
        
        # Determine base url
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL")
        
        api_key = os.getenv(api_key_env)
        if not api_key:
            # We want to allow the app to boot even if missing, but it will fail on call
            self.client = None
        else:
            self.client = OpenAI(api_key=api_key, base_url=self.base_url)

    def generate(self, user_profile: dict, organ_scores: dict | None, symptoms: list[str] | None) -> dict:
        if not self.client:
            raise RuntimeError("LLM reasoning client is not configured correctly (missing API key).")
        
        # Prepare context
        context = f"User Profile: {json.dumps(user_profile)}\n"
        if organ_scores:
            context += f"Organ Risk Scores: {json.dumps(organ_scores)}\n"
        if symptoms:
            context += f"Symptoms: {json.dumps(symptoms)}\n"

        system_instruction = (
            "You are an AI-powered preventive healthcare assistant. Your job is to provide safe, temporary, "
            "non-clinical guidance to help users stabilize their condition until they reach a hospital.\n\n"
            "STRICT RULES:\n"
            "1. DO NOT diagnose diseases.\n"
            "2. DO NOT mention disease names with certainty.\n"
            "3. DO NOT prescribe medicines or dosages.\n"
            "4. DO NOT suggest medical procedures.\n"
            "5. DO NOT replace a doctor.\n\n"
            "TONE: Simple, calm, practical, non-technical.\n\n"
            "Mandatory JSON output schema:\n"
            "{\n"
            '  "immediate_care_steps": ["step 1", "step 2", "step 3"],\n'
            '  "dos_and_donts": ["Do: X", "Do not: Y"],\n'
            '  "warning_signs": ["sign 1", "sign 2"],\n'
            '  "supportive_note": "Calm reassurance text",\n'
            '  "safety_disclaimer": "This guidance is for temporary support only and does not replace professional medical care. Please consult a qualified healthcare provider as soon as possible."\n'
            "}"
        )

        user_prompt = f"Given the following information, generate the temporary care guidance:\n{context}"

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=400,
                temperature=0.3
            )
            raw_output = response.choices[0].message.content or ""
            
            cleaned = raw_output.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            elif cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()
            
            parsed = json.loads(cleaned)
            
            # Enforce safety disclaimer explicitly if LLM forgot
            disclaimer = "This guidance is for temporary support only and does not replace professional medical care. Please consult a qualified healthcare provider as soon as possible."
            if not parsed.get("safety_disclaimer") or parsed["safety_disclaimer"] != disclaimer:
                parsed["safety_disclaimer"] = disclaimer
                
            return parsed
        except Exception as exc:
            raise RuntimeError(f"Care guidance generation failed: {exc}") from exc

    def generate_from_chat(self, query: str) -> dict:
        if not self.client:
            raise RuntimeError("LLM reasoning client is not configured correctly (missing API key).")
        
        system_instruction = (
            "You are an AI-powered preventive healthcare assistant. Your job is to provide safe, temporary, "
            "non-clinical guidance based on a user's free-form chat message to help them stabilize their condition.\n\n"
            "STRICT RULES:\n"
            "1. DO NOT diagnose diseases.\n"
            "2. DO NOT mention disease names with certainty.\n"
            "3. DO NOT prescribe medicines or dosages.\n"
            "4. DO NOT suggest medical procedures.\n"
            "5. DO NOT replace a doctor.\n\n"
            "TONE: Simple, calm, practical, non-technical.\n\n"
            "Mandatory JSON output schema:\n"
            "{\n"
            '  "immediate_care_steps": ["step 1", "step 2", "step 3"],\n'
            '  "dos_and_donts": ["Do: X", "Do not: Y"],\n'
            '  "warning_signs": ["sign 1", "sign 2"],\n'
            '  "supportive_note": "Calm reassurance text",\n'
            '  "safety_disclaimer": "This guidance is for temporary support only and does not replace professional medical care. Please consult a qualified healthcare provider as soon as possible."\n'
            "}"
        )

        user_prompt = f"User's Emergency / Situation Message:\n{query}"

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=400,
                temperature=0.3
            )
            raw_output = response.choices[0].message.content or ""
            
            cleaned = raw_output.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            elif cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()
            
            parsed = json.loads(cleaned)
            
            disclaimer = "This guidance is for temporary support only and does not replace professional medical care. Please consult a qualified healthcare provider as soon as possible."
            if not parsed.get("safety_disclaimer") or parsed["safety_disclaimer"] != disclaimer:
                parsed["safety_disclaimer"] = disclaimer
                
            return parsed
        except Exception as exc:
            raise RuntimeError(f"Care chat generation failed: {exc}") from exc
