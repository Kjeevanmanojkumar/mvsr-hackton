from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .feedback_analysis import analyze_feedback
from .guideline_context import build_guideline_context, top_guideline_message
from .i18n import tr
from .models import ORGANS, OrganScore, ReportRequest
from .report_schema import validate_report_output

RISK_BANDS = (
    (25.0, "low"),
    (50.0, "moderate"),
    (85.0, "high"),
    (101.0, "critical"),
)

ACTIVITY_BUCKETS = {
    "sedentary": "low",
    "low": "low",
    "light": "low",
    "moderate": "moderate",
    "active": "high",
    "high": "high",
    "very active": "high",
}

UNHEALTHY_DIETS = {
    "processed",
    "junk",
    "junk_food",
    "fast food",
    "western",
    "high sugar",
    "high-fat",
}

BALANCED_DIETS = {
    "balanced",
    "mediterranean",
    "whole-food",
    "whole food",
    "vegetarian",
    "plant-forward",
}

ORGAN_FACTOR_WEIGHTS = {
    "heart": {"smoking": 6, "activity": 5, "bmi": 5, "diet": 4, "alcohol": 3, "sleep": 2},
    "lungs": {"smoking": 8, "activity": 2, "bmi": 2, "sleep": 2, "diet": 1, "alcohol": 1},
    "liver": {"alcohol": 8, "bmi": 5, "diet": 4, "activity": 2, "sleep": 1, "smoking": 1},
    "kidneys": {"bmi": 5, "smoking": 4, "activity": 3, "diet": 3, "sleep": 2, "alcohol": 2},
    "brain": {"sleep": 6, "alcohol": 5, "smoking": 4, "activity": 3, "diet": 2, "bmi": 2},
}


@dataclass(frozen=True)
class FactorState:
    name: str
    active: bool
    severity: int


def generate_health_report(payload: dict[str, Any]) -> dict[str, Any]:
    request = ReportRequest.from_dict(payload)
    factor_states = _factor_states(request)
    
    # CALCULATE DYNAMIC SCORES (This turns the 'Mock' into a 'Simulation')
    dynamic_scores: dict[str, OrganScore] = {}
    for organ in ORGANS:
        calculated_score = _calculate_dynamic_score(organ, factor_states, request.user_profile)
        # We blend with input uncertainty
        input_uncertainty = request.organ_scores[organ].uncertainty
        dynamic_scores[organ] = OrganScore(score=calculated_score, uncertainty=input_uncertainty)

    guideline_context = build_guideline_context(request, factor_states)
    feedback_result = analyze_feedback(request)
    overall_label = _overall_risk_label(dynamic_scores)

    organ_insights: dict[str, Any] = {}
    for organ in ORGANS:
        organ_score = dynamic_scores[organ]
        organ_label = _risk_label(organ_score.score)
        top_factor = _top_factor_for_organ(organ, factor_states)
        organ_insights[organ] = {
            "numerical_score": organ_score.score,
            "risk_label": _localized_risk(request.language, organ_label),
            "top_factor": _localized_factor(request.language, top_factor),
            "explanation": _organ_explanation(
                request=request,
                organ=organ,
                organ_score=organ_score,
                risk_label=organ_label,
                top_factor=top_factor,
                guideline_context=guideline_context,
                confidence_note=feedback_result.confidence_adjustments.get(organ, ""),
            ),
            "recommendation": _recommendation(request, top_factor),
        }

    report = {
        "summary": _summary(request, dynamic_scores, overall_label),
        "risk_level": _localized_risk(request.language, overall_label),
        "organ_insights": organ_insights,
        "causal_narrative": _causal_narrative(request, factor_states),
        "priority_actions": _priority_actions(request, factor_states, overall_label),
        "what_if_insight": _what_if_insight(request, dynamic_scores),
        "feedback_integration": feedback_result.narrative,
        "disclaimer": tr(request.language, "disclaimer"),
        "language_note": tr(request.language, "language_note"),
    }
    return validate_report_output(report)


def generate_health_report_json(payload: str | dict[str, Any]) -> str:
    data = json.loads(payload) if isinstance(payload, str) else payload
    return json.dumps(generate_health_report(data), ensure_ascii=False)


def _summary(request: ReportRequest, organ_scores: dict[str, OrganScore], overall_label: str) -> str:
    organ_name, organ_score = max(organ_scores.items(), key=lambda item: item[1].score)
    consult = _needs_consult(organ_scores)
    localized_label = tr(request.language, f"risk.{overall_label}")
    if request.language == "English":
        tail = (
            tr(request.language, "consult")
            if consult
            else "This is a good moment to focus on the strongest modifiable drivers before they build further momentum."
        )
        return (
            f"This simulation suggests an overall {localized_label} preventive risk pattern, with the highest modeled concern around the {organ_name} at "
            f"{organ_score.score:.0f}% with +/-{organ_score.uncertainty:.0f}% uncertainty. The output reflects the lifestyle inputs you provided and should be read as a guide to where preventive effort may matter most. {tail}"
        )
    if request.language == "Hindi":
        tail = (
            tr(request.language, "consult")
            if consult
            else "अभी सबसे प्रभावी बदले जा सकने वाले कारणों पर ध्यान देना सही समय हो सकता है।"
        )
        return (
            f"यह सिमुलेशन कुल मिलाकर {localized_label} स्तर का निवारक जोखिम पैटर्न दिखाता है, जिसमें सबसे अधिक चिंता {organ_name} के लिए "
            f"{organ_score.score:.0f}% स्कोर और +/-{organ_score.uncertainty:.0f}% uncertainty के साथ दिखती है। यह आउटपुट आपके दिए गए lifestyle inputs पर आधारित है और इसे इस संकेत की तरह पढ़ना चाहिए कि सबसे अधिक निवारक ध्यान कहां जरूरी हो सकता है। {tail}"
        )
    tail = (
        tr(request.language, "consult")
        if consult
        else "ఇప్పుడే ప్రభావవంతంగా మార్చగల కారణాలపై దృష్టి పెట్టడం మంచిది."
    )
    return (
        f"ఈ సిమ్యులేషన్ మొత్తం మీద {localized_label} స్థాయి నివారణాత్మక ప్రమాద నమూనాను సూచిస్తోంది, అందులో అత్యధిక ఆందోళన {organ_name} కోసం "
        f"{organ_score.score:.0f}% స్కోర్ మరియు +/-{organ_score.uncertainty:.0f}% uncertainty తో కనిపిస్తోంది. ఈ అవుట్‌పుట్ మీరు ఇచ్చిన lifestyle inputs ఆధారంగా రూపొందించబడింది మరియు ఎక్కువ నివారణ దృష్టి ఎక్కడ అవసరమో చూపించే మార్గదర్శకంగా చూడాలి. {tail}"
    )


def _organ_explanation(
    request: ReportRequest,
    organ: str,
    organ_score: OrganScore,
    risk_label: str,
    top_factor: str,
    guideline_context: object,
    confidence_note: str,
) -> str:
    range_low = _risk_label(max(0.0, organ_score.score - organ_score.uncertainty))
    range_high = _risk_label(min(100.0, organ_score.score + organ_score.uncertainty))
    guideline_text = _guideline_reason(request, organ, top_factor, guideline_context)
    confidence_text = _confidence_tail(request.language, confidence_note)
    consult_text = _organ_consult_tail(request.language, risk_label)
    if request.language == "English":
        return (
            f"Your {organ} risk score is {organ_score.score:.0f}% with +/-{organ_score.uncertainty:.0f}% uncertainty, so it could range from "
            f"{range_low} to {range_high} depending on factors not yet captured. {guideline_text}{confidence_text}{consult_text}"
        )
    if request.language == "Hindi":
        return (
            f"आपका {organ} risk score {organ_score.score:.0f}% है और uncertainty +/-{organ_score.uncertainty:.0f}% है, इसलिए यह अभी उपलब्ध न हुई जानकारी के आधार पर "
            f"{tr(request.language, 'risk.' + range_low)} से {tr(request.language, 'risk.' + range_high)} के बीच हो सकता है। {guideline_text}{confidence_text}{consult_text}"
        )
    return (
        f"మీ {organ} risk score {organ_score.score:.0f}% మరియు uncertainty +/-{organ_score.uncertainty:.0f}% ఉంది, కాబట్టి ఇంకా పట్టుకోని అంశాలపై ఆధారపడి ఇది "
        f"{tr(request.language, 'risk.' + range_low)} నుండి {tr(request.language, 'risk.' + range_high)} మధ్య ఉండవచ్చు. {guideline_text}{confidence_text}{consult_text}"
    )


def _guideline_reason(
    request: ReportRequest,
    organ: str,
    top_factor: str,
    guideline_context: object,
) -> str:
    top_message = top_guideline_message(guideline_context, organ)
    if top_message:
        return top_message + " "
    if request.language == "English":
        return f"Across the applied preventive frameworks, {top_factor.replace('_', ' ')} appears to be the strongest lifestyle contributor for this organ score. "
    if request.language == "Hindi":
        return f"लागू preventive frameworks को देखते हुए, {tr(request.language, 'factor.' + top_factor)} इस अंग स्कोर के लिए सबसे प्रमुख lifestyle contributor दिखता है। "
    return f"వర్తించిన preventive frameworks ను బట్టి చూస్తే, {tr(request.language, 'factor.' + top_factor)} ఈ అవయవ స్కోర్ కు ప్రధాన lifestyle contributor గా కనిపిస్తోంది. "


def _causal_narrative(request: ReportRequest, factor_states: dict[str, FactorState]) -> str:
    active = [name for name, state in factor_states.items() if state.active]
    if request.language == "English":
        sentences = []
        if "smoking" in active:
            sentences.append("Smoking raises overlapping strain on the heart, lungs, kidneys, and brain, so one habit can push several organ scores upward at the same time.")
        if "alcohol" in active:
            sentences.append("Alcohol intake can compound risk most directly in the liver and brain, and it may also worsen broader metabolic stress when other lifestyle factors are present.")
        if "bmi" in active or "activity" in active:
            sentences.append("Higher BMI and lower activity tend to work together by increasing long-term cardiovascular and metabolic load, which can spill over into kidney and liver risk.")
        if "sleep" in active:
            sentences.append("Short sleep reduces recovery time and can make the overall risk pattern less stable, especially when combined with inactivity or alcohol use.")
        if "diet" in active:
            sentences.append("Diet quality shapes how strongly these other factors play out over time, especially for weight-linked and metabolic pathways.")
        if not sentences:
            sentences.append("The current simulation does not show a single dominant lifestyle driver, which suggests the preventive focus can stay on maintaining healthy routines and tracking change over time.")
        return " ".join(sentences[:5])
    if request.language == "Hindi":
        sentences = []
        if "smoking" in active:
            sentences.append("धूम्रपान एक साथ हृदय, फेफड़ों, किडनी और मस्तिष्क पर असर डाल सकता है, इसलिए एक आदत कई अंग स्कोर को ऊपर ले जा सकती है।")
        if "alcohol" in active:
            sentences.append("अल्कोहल सेवन सीधे तौर पर लिवर और मस्तिष्क जोखिम को बढ़ा सकता है और अन्य lifestyle factors होने पर metabolic stress भी बढ़ा सकता है।")
        if "bmi" in active or "activity" in active:
            sentences.append("उच्च BMI और कम activity अक्सर साथ मिलकर cardiovascular और metabolic load बढ़ाते हैं, जिसका असर किडनी और लिवर जोखिम पर भी पड़ सकता है।")
        if "sleep" in active:
            sentences.append("कम नींद रिकवरी समय घटाती है और inactivity या alcohol use के साथ मिलकर जोखिम पैटर्न को और अस्थिर बना सकती है।")
        if "diet" in active:
            sentences.append("आहार की गुणवत्ता तय करती है कि बाकी lifestyle factors समय के साथ कितने मजबूत असर डालेंगे, खासकर weight और metabolism से जुड़े रास्तों में।")
        if not sentences:
            sentences.append("मौजूदा simulation में कोई एक बहुत प्रमुख lifestyle driver नहीं दिख रहा, इसलिए ध्यान स्वस्थ आदतों को बनाए रखने और समय के साथ बदलाव ट्रैक करने पर रखा जा सकता है।")
        return " ".join(sentences[:5])
    sentences = []
    if "smoking" in active:
        sentences.append("ధూమపానం ఒకేసారి గుండె, ఊపిరితిత్తులు, మూత్రపిండాలు మరియు మెదడు పై ఒత్తిడిని పెంచుతుంది, కాబట్టి ఒకే అలవాటు అనేక అవయవ స్కోర్లను పైకి నెట్టవచ్చు.")
    if "alcohol" in active:
        sentences.append("మద్యం సేవనం ముఖ్యంగా కాలేయం మరియు మెదడుపై ప్రమాదాన్ని పెంచుతుంది, అలాగే ఇతర జీవనశైలి అంశాలు ఉన్నప్పుడు విస్తృతమైన metabolic stress ను కూడా పెంచవచ్చు.")
    if "bmi" in active or "activity" in active:
        sentences.append("ఎక్కువ BMI మరియు తక్కువ activity కలిసివచ్చినప్పుడు దీర్ఘకాలిక cardiovascular మరియు metabolic load పెరిగి, అది మూత్రపిండాలు మరియు కాలేయ ప్రమాదాలకూ ప్రభావం చూపవచ్చు.")
    if "sleep" in active:
        sentences.append("తక్కువ నిద్ర రికవరీ సమయాన్ని తగ్గిస్తుంది మరియు inactivity లేదా alcohol use తో కలిసినప్పుడు మొత్తం ప్రమాద నమూనాను మరింత అస్థిరం చేయవచ్చు.")
    if "diet" in active:
        sentences.append("ఆహార నాణ్యత మిగతా జీవనశైలి అంశాలు కాలక్రమేణా ఎంత బలంగా ప్రభావం చూపుతాయో నిర్ణయిస్తుంది, ముఖ్యంగా బరువు మరియు metabolism కు సంబంధించిన మార్గాల్లో.")
    if not sentences:
        sentences.append("ప్రస్తుతం simulation లో ఒక్కటి మాత్రమే ప్రధాన lifestyle driver గా కనిపించడం లేదు, కాబట్టి ఆరోగ్యకరమైన అలవాట్లు కొనసాగించడం మరియు కాలంతో మార్పును ట్రాక్ చేయడం సరైన దారి అవుతుంది.")
    return " ".join(sentences[:5])


def _priority_actions(
    request: ReportRequest, factor_states: dict[str, FactorState], overall_label: str
) -> list[str]:
    ranked = []
    for factor, state in factor_states.items():
        if not state.active or factor == "general":
            continue
        weight = sum(ORGAN_FACTOR_WEIGHTS[organ].get(factor, 0) * state.severity for organ in ORGANS)
        ranked.append((factor, weight))
    ranked.sort(key=lambda item: item[1], reverse=True)

    actions: list[str] = []
    if overall_label in {"high", "critical"}:
        actions.append(tr(request.language, "priority.consult"))
    for factor, _ in ranked:
        action = _priority_message(request, factor)
        if action not in actions:
            actions.append(action)
        if len(actions) == 3:
            break
    while len(actions) < 3:
        for fallback_key in ["priority.general", "priority.routine", "priority.tracking"]:
            msg = tr(request.language, fallback_key)
            if msg not in actions:
                actions.append(msg)
            if len(actions) == 3:
                break
        # Safeguard to prevent infinite loop if translations are missing
        if len(actions) < 3:
            actions.append("Continue monitoring health trends.")
            if len(actions) == 3: break
    return actions[:3]


def _what_if_insight(request: ReportRequest, organ_scores: dict[str, OrganScore]) -> str:
    if request.what_if_delta is None:
        return ""
    delta = request.what_if_delta
    improvements = []
    worsenings = []
    for organ in ORGANS:
        old = organ_scores[organ].score
        new = delta.new_organ_scores[organ].score
        if old > new:
            improvements.append(f"{organ} ({old - new:.0f} points lower)")
        elif new > old:
            worsenings.append(f"{organ} ({new - old:.0f} points higher)")
    if request.language == "English":
        parts = [f"The simulated change in {delta.changed_variable} from {delta.old_value} to {delta.new_value} shows a before-and-after scenario rather than replacing your current results."]
        if improvements:
            parts.append("Estimated improvements appear in " + ", ".join(improvements) + ".")
        if worsenings:
            parts.append("At the same time, " + ", ".join(worsenings) + " would move in the wrong direction.")
        parts.append("This remains a simulation, so real-world results may differ if unmeasured factors change.")
        return " ".join(parts)
    if request.language == "Hindi":
        parts = [f"{delta.changed_variable} को {delta.old_value} से {delta.new_value} में बदलने का simulated effect आपके वर्तमान परिणामों को नहीं बदलता, बल्कि before-and-after तुलना दिखाता है।"]
        if improvements:
            parts.append("अनुमानित सुधार " + ", ".join(improvements) + " में दिखता है।")
        if worsenings:
            parts.append("साथ ही " + ", ".join(worsenings) + " गलत दिशा में जा सकता है।")
        parts.append("यह अभी भी एक simulation है, इसलिए वास्तविक परिणाम अलग हो सकते हैं।")
        return " ".join(parts)
    parts = [f"{delta.changed_variable} ను {delta.old_value} నుండి {delta.new_value} కి మార్చిన simulated effect మీ ప్రస్తుత ఫలితాలను మార్చదు, కానీ before-and-after తేడాను చూపిస్తుంది."]
    if improvements:
        parts.append("అంచనా మెరుగుదలలు " + ", ".join(improvements) + " లో కనిపిస్తున్నాయి.")
    if worsenings:
        parts.append("అదే సమయంలో " + ", ".join(worsenings) + " చెడు దిశలో కదలవచ్చు.")
    parts.append("ఇది ఇంకా simulation మాత్రమే, కాబట్టి నిజజీవిత ఫలితాలు భిన్నంగా ఉండవచ్చు.")
    return " ".join(parts)


def _factor_states(request: ReportRequest) -> dict[str, FactorState]:
    profile = request.user_profile
    activity_bucket = ACTIVITY_BUCKETS.get(profile.activity_level.strip().lower(), "moderate")
    diet_key = profile.diet_type.strip().lower()
    alcohol_status = _alcohol_status(profile.sex, profile.alcohol_units_per_week)
    return {
        "smoking": FactorState("smoking", profile.smoker, 3 if profile.smoker else 0),
        "alcohol": FactorState("alcohol", alcohol_status != "low", 3 if alcohol_status == "high" else (1 if alcohol_status == "moderate" else 0)),
        "bmi": FactorState("bmi", profile.bmi >= 25, 3 if profile.bmi >= 30 else (2 if profile.bmi >= 25 else 0)),
        "sleep": FactorState("sleep", profile.sleep_hours < 7, 3 if profile.sleep_hours < 6 else (1 if profile.sleep_hours < 7 else 0)),
        "activity": FactorState("activity", activity_bucket == "low", 3 if activity_bucket == "low" else 0),
        "diet": FactorState("diet", diet_key not in BALANCED_DIETS, 2 if diet_key in UNHEALTHY_DIETS else (1 if diet_key not in BALANCED_DIETS else 0)),
        "general": FactorState("general", True, 1),
    }


def _top_factor_for_organ(organ: str, factor_states: dict[str, FactorState]) -> str:
    scored = []
    for factor, weight in ORGAN_FACTOR_WEIGHTS[organ].items():
        state = factor_states[factor]
        if state.active:
            scored.append((factor, weight * state.severity))
    if not scored:
        return "general"
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[0][0]


def _recommendation(request: ReportRequest, top_factor: str) -> str:
    if top_factor == "alcohol":
        key = "recommend.alcohol_female" if _is_female(request.user_profile.sex) else "recommend.alcohol_male"
        return tr(request.language, key)
    return tr(request.language, f"recommend.{top_factor}")


def _priority_message(request: ReportRequest, factor: str) -> str:
    if factor == "alcohol":
        key = "priority.alcohol_female" if _is_female(request.user_profile.sex) else "priority.alcohol_male"
        return tr(request.language, key)
    return tr(request.language, f"priority.{factor}")


def _risk_label(score: float) -> str:
    for upper_bound, label in RISK_BANDS:
        if score < upper_bound:
            return label
    return "critical"


def _overall_risk_label(organ_scores: dict[str, OrganScore]) -> str:
    return _risk_label(max(item.score for item in organ_scores.values()))


def _localized_risk(language: str, label: str) -> str:
    return tr(language, f"risk.{label}")


def _localized_factor(language: str, factor: str) -> str:
    return tr(language, f"factor.{factor}")


def _is_female(sex: str) -> bool:
    return sex.strip().lower() in {"female", "f", "woman"}


def _alcohol_status(sex: str, units_per_week: float) -> str:
    weekly_limit = 7.0 if _is_female(sex) else 14.0
    if units_per_week > weekly_limit:
        return "high"
    if units_per_week > 0:
        return "moderate"
    return "low"


def _needs_consult(organ_scores: dict[str, OrganScore]) -> bool:
    return any(_risk_label(item.score) in {"high", "critical"} for item in organ_scores.values())


def _organ_consult_tail(language: str, risk_label: str) -> str:
    if risk_label not in {"high", "critical"}:
        return ""
    if language == "English":
        return " Please discuss this organ risk with a healthcare professional."
    if language == "Hindi":
        return " कृपया इस अंग के जोखिम पर किसी स्वास्थ्य विशेषज्ञ से चर्चा करें।"
    return " ఈ అవయవ ప్రమాదం గురించి ఆరోగ్య నిపుణుడితో మాట్లాడండి."


def _confidence_tail(language: str, confidence_note: str) -> str:
    if not confidence_note:
        return ""
    if language == "English":
        return f" Real-world observations {confidence_note}."
    return f" Real-world observations {confidence_note}."


def _calculate_dynamic_score(organ: str, factor_states: dict[str, FactorState], profile: UserProfile) -> float:
    """
    Calculates a predictive health risk score based on lifestyle factors.
    Uses specialized formulas for each organ system.
    """
    # 1. HEART: Specific user-provided formula
    if organ == "heart":
        score = (
            profile.age * 0.3 +
            profile.bmi * 1.5 +
            (20 if profile.smoker else 0) +
            (profile.alcohol_units_per_week * 0.5) -
            (profile.sleep_hours * 2.0)
        )
        # Shift baseline to ensure healthy individuals start low
        score = max(5.0, score - 15) 

    # 2. LUNGS: Smoking dominated
    elif organ == "lungs":
        score = 20.0
        if profile.smoker:
            score += 45.0
        score += (profile.bmi * 0.5) + (profile.age * 0.1)
        if profile.activity_level.lower() == "low":
            score += 10.0

    # 3. LIVER: Alcohol & BMI dominated
    elif organ == "liver":
        score = 15.0
        score += (profile.alcohol_units_per_week * 2.5)
        score += (profile.bmi * 1.0)
        if profile.smoker:
            score += 5.0

    # 4. KIDNEYS: BMI & Diet dominated
    elif organ == "kidneys":
        score = 15.0
        score += (profile.bmi * 1.5)
        if profile.smoker:
            score += 10.0
        diet_key = profile.diet_type.strip().lower()
        if diet_key in UNHEALTHY_DIETS:
            score += 15.0

    # 5. BRAIN: Sleep & Activity dominated
    elif organ == "brain":
        score = 25.0
        score -= (profile.sleep_hours * 2.5)  # More sleep reduces risk
        score += (profile.age * 0.4)
        if profile.activity_level.lower() == "low":
            score += 15.0
        if profile.alcohol_units_per_week > 14:
            score += 15.0
        score = score + 15 # baseline adjust

    # Final score clamp
    final_score = float(min(100.0, max(0.0, score)))
    print(f"DEBUG: engine.py - calculated {organ} as {final_score:.1f}")
    return final_score

