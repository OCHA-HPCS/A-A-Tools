"""AI-powered narrative generation for Initial Impact reports.

Generates contextual narrative text using an LLM (OpenAI API) based on
the report data model and any ReliefWeb background context.  Falls back
to template-based narrative if no API key is configured.

Requires: OPENAI_API_KEY environment variable for AI mode.

Roadmap ID: II-11.07
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


def generate_narrative(
    report,  # InitialImpactReport
    reliefweb_reports: list[dict] | None = None,
) -> dict[str, str]:
    """Generate narrative sections for the report.

    Returns a dict with keys:
    - situation_overview: Rich paragraph summarising the event
    - humanitarian_impact: Assessment of humanitarian implications
    - background_context: Key government and partner reports

    If OPENAI_API_KEY is set, uses the AI model.  Otherwise uses
    template-based generation.
    """
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if api_key:
        try:
            return _generate_ai_narrative(report, reliefweb_reports, api_key)
        except Exception as e:
            logger.warning("AI narrative failed, falling back to template: %s", e)

    return _generate_template_narrative(report, reliefweb_reports)


def _generate_ai_narrative(
    report,
    reliefweb_reports: list[dict] | None,
    api_key: str,
) -> dict[str, str]:
    """Generate narrative using OpenAI API."""
    import urllib.request

    h = report.headline
    ev = report.event

    # Build context for the AI
    data_context = {
        "event_name": ev.name,
        "hazard_type": ev.hazard_type,
        "countries": ev.iso3_list,
        "event_date": ev.dates.get("event_date", ""),
        "activation_level": ev.activation_level,
        "total_population_exposed": h.exposed_population_total,
        "population_64kt": h.exposed_population_64kt,
        "population_50kt": h.exposed_population_50kt,
        "population_34kt": h.exposed_population_34kt,
        "admin_units_affected": report.sections.exposure_summary.get("total_admin_units_affected", 0),
        "health_facilities": h.health_facilities_exposed,
        "education_facilities": h.education_facilities_exposed,
        "confidence": h.confidence,
    }

    # Add source comparison
    comp = report.sections.source_comparison
    if comp.state != "not_available":
        data_context["source_comparison"] = {
            "aa_cell_estimate": comp.aa_population_total,
            "gdacs_estimate": comp.gdacs_population_total,
            "ratio": comp.ratio,
        }

    # ReliefWeb report excerpts removed from AI context for now
    rw_context = ""

    prompt = f"""You are an OCHA humanitarian analyst writing an Initial Impact Estimate
for a tropical cyclone.  Generate three sections based on the data below.

EVENT DATA:
{json.dumps(data_context, indent=2)}
{rw_context}

Generate exactly three sections in JSON format:
{{
  "situation_overview": "2-3 paragraphs describing the event, track, affected areas and population exposure",
  "humanitarian_impact": "1-2 paragraphs assessing humanitarian implications, infrastructure damage potential, vulnerable populations",
  "background_context": "1 paragraph summarising key government and partner reports if available, or noting reports are being collected"
}}

Rules:
- Use formal humanitarian reporting language (OCHA style)
- Include specific numbers from the data
- Do not fabricate casualty figures or damage numbers not in the data
- Reference the confidence level
- Keep each section concise (100-200 words)
"""

    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": "You are a humanitarian analyst at OCHA."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 1500,
        "response_format": {"type": "json_object"},
    }

    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "A-A-Tools/1.0",
        },
    )

    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read().decode("utf-8"))

    content = result["choices"][0]["message"]["content"]
    sections = json.loads(content)

    return {
        "situation_overview": sections.get("situation_overview", ""),
        "humanitarian_impact": sections.get("humanitarian_impact", ""),
        "background_context": sections.get("background_context", ""),
    }


def _generate_template_narrative(
    report,
    reliefweb_reports: list[dict] | None,
) -> dict[str, str]:
    """Template-based narrative fallback when no AI API is available."""
    h = report.headline
    ev = report.event
    comp = report.sections.source_comparison

    countries = ", ".join(ev.iso3_list) if ev.iso3_list else "affected countries"

    # Situation overview
    overview_parts = []
    overview_parts.append(
        f"{ev.name} affected {countries} starting on {ev.dates.get('event_date', 'the event date')}."
    )
    if h.exposed_population_total > 0:
        overview_parts.append(
            f"An estimated {h.exposed_population_total:,} people are directly exposed to "
            f"tropical cyclone wind speeds of ≥34 kt (63 km/h) or higher based on "
            f"satellite-derived population data (WorldPop R2025A constrained, 100m resolution)."
        )
    if h.exposed_population_64kt and h.exposed_population_64kt > 0:
        overview_parts.append(
            f"Of these, approximately {h.exposed_population_64kt:,} people are in areas "
            f"exposed to hurricane-force winds (≥64 kt / 119 km/h), where structural damage "
            f"to buildings and infrastructure is most likely."
        )
    n_admin = report.sections.exposure_summary.get("total_admin_units_affected", 0)
    area = report.sections.exposure_summary.get("total_area_km2", 0)
    if n_admin > 0:
        overview_parts.append(
            f"The wind field intersects {n_admin} administrative units across an "
            f"estimated {area:,.0f} km² of land area."
        )

    situation = " ".join(overview_parts)

    # Humanitarian impact
    impact_parts = []
    infra_items = []
    if h.health_facilities_exposed and h.health_facilities_exposed > 0:
        infra_items.append(f"{h.health_facilities_exposed:,} health facilities")
    if h.education_facilities_exposed and h.education_facilities_exposed > 0:
        infra_items.append(f"{h.education_facilities_exposed:,} education facilities")
    if h.road_km_exposed and h.road_km_exposed > 0:
        infra_items.append(f"{h.road_km_exposed:,.1f} km of roads")

    if infra_items:
        impact_parts.append(
            f"Critical infrastructure exposed includes {', '.join(infra_items)}. "
            f"Disruption to health services and education is anticipated in the most severely affected areas."
        )

    if h.exposed_population_64kt and h.exposed_population_64kt > 0:
        impact_parts.append(
            f"The {h.exposed_population_64kt:,} people in hurricane-force wind zones face the highest "
            f"risk of displacement, injury, and loss of shelter. Early impact assessments "
            f"should prioritise these areas for rapid needs assessment."
        )

    if comp.state != "not_available" and comp.ratio is not None:
        if comp.ratio < 0.5:
            impact_parts.append(
                "The A&A Cell estimate is significantly lower than external sources, "
                "suggesting our pixel-level analysis captures a more targeted exposure footprint."
            )
        elif comp.ratio > 2.0:
            impact_parts.append(
                "The A&A Cell estimate exceeds external sources, potentially due to "
                "higher-resolution population data or broader wind field coverage."
            )

    impact_parts.append(
        f"Overall confidence in these estimates is assessed as {h.confidence}. "
        f"Field verification is required to confirm actual impact."
    )

    humanitarian = " ".join(impact_parts)

    # Background context — ReliefWeb reports removed for now
    bg_parts = []

    bg_parts.append(
        "This estimate is based on pre-event population data and forecast/observed wind fields. "
        "Actual humanitarian impact will depend on local vulnerability, preparedness, and "
        "the accuracy of wind observations."
    )

    background = " ".join(bg_parts)

    return {
        "situation_overview": situation,
        "humanitarian_impact": humanitarian,
        "background_context": background,
    }
