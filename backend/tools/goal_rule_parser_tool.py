import re
from typing import Any


TARGET_EXAM_PATTERNS = [
    ("cet6", [r"六级", r"cet\s*6", r"cet6"]),
    ("cet4", [r"四级", r"cet\s*4", r"cet4"]),
    ("postgraduate_english", [r"考研英语", r"考研"]),
    ("ielts", [r"雅思", r"ielts"]),
    ("toefl", [r"托福", r"toefl"]),
]

WEAK_AREA_PATTERNS = [
    ("vocabulary", [r"词汇", r"单词", r"词汇弱"]),
    ("reading", [r"阅读"]),
    ("listening", [r"听力"]),
    ("writing", [r"写作", r"作文"]),
    ("grammar", [r"语法"]),
]


def _contains_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _parse_target_exam(text: str) -> str | None:
    for target_exam, patterns in TARGET_EXAM_PATTERNS:
        if _contains_any(text, patterns):
            return target_exam
    return None


def _parse_skill_pack_type(text: str, target_exam: str | None) -> str | None:
    if target_exam:
        return "english_exam"
    if _contains_any(text, [r"英语", r"english", r"词汇", r"单词", r"阅读", r"听力", r"写作", r"语法"]):
        return "english_exam"
    return None


def _parse_daily_time_budget(text: str) -> int | None:
    compact_text = re.sub(r"\s+", "", text.lower())
    if "半小时" in compact_text:
        return 30

    minute_match = re.search(r"(每天)?(\d{1,3})(分钟|min)", compact_text)
    if minute_match:
        return int(minute_match.group(2))

    hour_match = re.search(r"(每天)?(\d{1,2})(小时|h)", compact_text)
    if hour_match:
        return int(hour_match.group(2)) * 60

    return None


def _parse_weak_area(text: str) -> str | None:
    for weak_area, patterns in WEAK_AREA_PATTERNS:
        if _contains_any(text, patterns):
            return weak_area
    return None


def _confidence(missing_fields: list[str], skill_pack_type: str | None) -> str:
    recognized_count = 3 - len(missing_fields)
    if recognized_count == 3:
        return "high"
    if recognized_count == 2:
        return "medium"
    if recognized_count == 1 or skill_pack_type:
        return "low"
    return "low"


def parse_goal_text(raw_text: str) -> dict[str, Any]:
    """Parse goal text（目标文本）with P0 rule-first keyword matching."""
    normalized_text = raw_text.strip()
    target_exam = _parse_target_exam(normalized_text)
    daily_time_budget = _parse_daily_time_budget(normalized_text)
    weak_area = _parse_weak_area(normalized_text)
    skill_pack_type = _parse_skill_pack_type(normalized_text, target_exam)

    extracted_goal = {
        "raw_goal": normalized_text,
        "skill_pack_type": skill_pack_type,
        "target_exam": target_exam,
        "daily_time_budget": daily_time_budget,
        "weak_area": weak_area,
    }
    missing_fields = [
        field
        for field in ("target_exam", "daily_time_budget", "weak_area")
        if extracted_goal[field] is None
    ]
    confidence = _confidence(missing_fields, skill_pack_type)

    return {
        **extracted_goal,
        "missing_fields": missing_fields,
        "confidence": confidence,
        "need_clarification": len(missing_fields) >= 2,
    }
