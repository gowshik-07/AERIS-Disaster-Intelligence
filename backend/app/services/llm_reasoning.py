"""Optional backend-only LLM reasoning helper with strict grounding and deterministic fallback."""

from typing import Any, Dict, Tuple

import httpx

from app.config import get_settings
from app.utils.logging import logger


def generate_grounded_reasoning(
    structured_facts: Dict[str, Any],
    enable_llm: bool = False,
) -> Tuple[str, str]:
    """Generate a concise operational explanation grounded strictly in structured_facts.

    Returns (text, execution_mode) where execution_mode is 'LLM_REASONING' or 'DETERMINISTIC'.
    """
    settings = get_settings()
    provider = settings.llm_provider.lower().strip()

    deterministic_text = _build_deterministic_summary(structured_facts)

    if not enable_llm or provider == "none":
        return deterministic_text, "DETERMINISTIC"

    prompt = (
        "You are an emergency-response decision-support assistant. Summarise ONLY the verified or "
        "measured facts in the JSON below in 3-5 concise sentences. Never invent detections, coordinates, "
        "survivor counts, or 10m accuracy claims. Mention uncertainty and human-review requirements.\n\n"
        f"FACTS:\n{structured_facts}"
    )

    try:
        if provider == "gemini" and settings.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
            )
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                if text:
                    return text, "LLM_REASONING"

        elif provider == "openai" and settings.openai_api_key:
            url = "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
            payload = {
                "model": settings.openai_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": 300,
            }
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                text = (
                    data.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    .strip()
                )
                if text:
                    return text, "LLM_REASONING"
    except httpx.HTTPStatusError as exc:
        logger.warning("LLM provider %s returned HTTP %s; falling back to deterministic reasoning.", provider, exc.response.status_code)
    except Exception as exc:
        logger.warning("LLM provider %s unavailable (%s); falling back to deterministic reasoning.", provider, exc)

    return deterministic_text, "DETERMINISTIC"


def _build_deterministic_summary(facts: Dict[str, Any]) -> str:
    scenario = facts.get("scenario_name", "Incident")
    zones = facts.get("top_zones", [])
    top_str = ", ".join(f"{z['name']} ({z['level']} {z['score']})" for z in zones[:3]) or "none ranked yet"
    shortages = facts.get("shortage_count", 0)
    warnings = facts.get("verification_warnings", 0)
    demo_tag = " [SIMULATED DEMO DATA]" if facts.get("is_demo") else ""
    return (
        f"{scenario}{demo_tag}: Priority ranking highlights {top_str}. "
        f"Detected {facts.get('detection_count', 0)} CV object(s) and {facts.get('damage_count', 0)} damage assessment(s). "
        f"Resource planner flagged {shortages} shortage zone(s) and {warnings} verification warning(s). "
        "All outputs are decision-support recommendations requiring human operator review before dispatch."
    )
