from dataclasses import asdict, dataclass
import re

ADVISORY_NOTE = (
    "AI-assisted recommendation only; final severity and dispatch decisions "
    "must be confirmed by an authorized administrator."
)

CATEGORY_BASE_SCORES: dict[str, int] = {
    "Street Lighting & Electrical": 35,
    "Water & Drainage": 35,
    "Roads & Infrastructure": 30,
    "Parks & Public Safety": 25,
    "Sanitation & Waste": 20,
    "Uncategorized": 20,
    "Other": 20,
}

# Tuple format: (keyword_phrase, points_delta, human_readable_label)
HAZARD_KEYWORD_RULES: tuple[tuple[str, int, str], ...] = (
    ("live wire", 40, "potential live electrical wire hazard"),
    ("exposed wire", 35, "exposed electrical wiring"),
    ("sparking", 35, "active electrical sparking"),
    ("electrocut", 40, "electrocution risk reported"),
    ("open manhole", 35, "open/uncovered manhole hazard"),
    ("manhole", 25, "manhole hazard reported"),
    ("collapsed", 35, "structural or road collapse"),
    ("cave-in", 35, "road cave-in reported"),
    ("sinkhole", 35, "sinkhole reported"),
    ("flooding", 30, "active flooding reported"),
    ("sewage overflow", 25, "sewage overflow health hazard"),
    ("burst pipe", 25, "burst water main or pipe"),
    ("gas leak", 45, "suspected gas leak emergency"),
    ("fire", 40, "fire hazard reported"),
    ("fallen tree", 25, "fallen tree obstructing area"),
    ("accident", 25, "traffic or safety accident risk"),
    ("deep pothole", 20, "deep pothole hazard"),
    ("pothole", 12, "pothole reported"),
    ("blocked drain", 15, "blocked storm drain"),
    ("water leak", 15, "water leakage reported"),
    ("overflowing", 12, "overflowing waste or drain"),
    ("broken streetlight", 15, "non-functioning streetlight"),
    ("dark", 10, "poor nighttime visibility"),
    ("garbage", 8, "accumulated garbage"),
)

CONTEXT_AMPLIFIER_RULES: tuple[tuple[str, int, str], ...] = (
    ("hospital", 15, "near a hospital or healthcare facility"),
    ("school", 15, "near a school zone"),
    ("highway", 15, "on a high-speed highway"),
    ("main road", 10, "on a major arterial road"),
    ("junction", 10, "at a busy traffic junction"),
    ("intersection", 10, "at a road intersection"),
    ("market", 8, "in a crowded market area"),
)

VISION_SEVERITY_BONUSES: dict[str, int] = {
    "low": 0,
    "medium": 10,
    "high": 22,
    "critical": 35,
}


@dataclass(frozen=True)
class SeverityRecommendation:
    """Explainable AI-assisted severity recommendation (not an official determination)."""

    score: int
    level: str
    reasons: list[str]
    is_official_determination: bool
    advisory_note: str

    def to_dict(self) -> dict:
        return asdict(self)


def _score_to_level(score: int) -> str:
    if score >= 80:
        return "critical"
    if score >= 55:
        return "high"
    if score >= 30:
        return "medium"
    return "low"


def _match_rules(
    normalized_text: str,
    rules: tuple[tuple[str, int, str], ...],
) -> tuple[int, list[str]]:
    delta = 0
    reasons: list[str] = []
    matched_phrases: list[str] = []
    for keyword, points, label in rules:
        # Skip shorter sub-phrases already covered by a more specific match (e.g. 'open manhole' covers 'manhole')
        if any(keyword in prev for prev in matched_phrases):
            continue
        if re.search(rf"\b{re.escape(keyword)}", normalized_text):
            delta += points
            matched_phrases.append(keyword)
            reasons.append(f"+{points} pts: {label} (matched '{keyword}')")
    return delta, reasons


def score_issue_severity(
    *,
    title: str,
    description: str,
    category: str,
    address_text: str | None = None,
    vision_severity: str | None = None,
    vision_confidence: float | None = None,
) -> SeverityRecommendation:
    """Compute an explainable 0-100 severity recommendation for a civic issue."""
    clean_category = (category or "Other").strip()
    base_score = CATEGORY_BASE_SCORES.get(clean_category, 20)
    reasons = [f"+{base_score} pts: base risk weight for category '{clean_category}'"]

    combined_text = " ".join(
        part for part in (title, description, address_text or "") if part
    ).lower()

    hazard_delta, hazard_reasons = _match_rules(combined_text, HAZARD_KEYWORD_RULES)
    context_delta, context_reasons = _match_rules(combined_text, CONTEXT_AMPLIFIER_RULES)
    reasons.extend(hazard_reasons)
    reasons.extend(context_reasons)

    vision_delta = 0
    if vision_severity:
        normalized_vision = vision_severity.strip().lower()
        if normalized_vision in VISION_SEVERITY_BONUSES:
            raw_bonus = VISION_SEVERITY_BONUSES[normalized_vision]
            if vision_confidence is not None:
                clamped_conf = max(0.0, min(1.0, float(vision_confidence)))
                vision_delta = round(raw_bonus * (0.5 + 0.5 * clamped_conf))
            else:
                vision_delta = raw_bonus
            if vision_delta > 0:
                reasons.append(
                    f"+{vision_delta} pts: Qwen3-VL visual assessment '{normalized_vision}'"
                )

    raw_total = base_score + hazard_delta + context_delta + vision_delta
    final_score = max(0, min(100, raw_total))
    level = _score_to_level(final_score)

    if not hazard_reasons and not context_reasons and vision_delta == 0:
        reasons.append("No critical hazard keywords detected in citizen description.")

    reasons.append(
        f"Recommended level '{level}' based on total score {final_score}/100."
    )

    return SeverityRecommendation(
        score=final_score,
        level=level,
        reasons=reasons,
        is_official_determination=False,
        advisory_note=ADVISORY_NOTE,
    )
