# -*- coding: utf-8 -*-
"""Plain-language summary for stock analysis results.

Every value is derived locally from the canonical action and existing
structured report fields (no extra LLM calls), so the beginner-facing summary
cannot drift from the machine-readable verdict.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from src.report_language import localize_confidence_level, normalize_report_language
from src.schemas.decision_action import display_action_fields_for_result

_NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_RANGE_RE = re.compile(r"\d\s*[-~～至到]\s*\d")
_LEVEL_PREFIXES = (
    "理想入场位",
    "理想入场点",
    "理想买入点",
    "理想买入价",
    "理想买点",
    "次优入场位",
    "次优入场点",
    "次优买入点",
    "次优买入价",
    "次优买点",
    "止损位",
    "止损价",
    "止损",
    "目标位",
    "目标价",
    "目标",
    "ideal entry",
    "ideal buy",
    "secondary entry",
    "secondary buy",
    "stop loss",
    "stop-loss",
    "target price",
    "target",
)

_PLAIN_TEXT: Dict[str, Dict[str, Any]] = {
    "zh": {
        "title": "先看这里（白话版）",
        "colon": "：",
        "action_heading": "现在该做什么",
        "no_position": "还没买的人",
        "has_position": "已经持有的人",
        "one_liner": "一句话结论",
        "bull_heading": "为什么会涨",
        "bear_heading": "为什么会跌",
        "levels": "参考价位",
        "ideal_buy": "想买参考价",
        "secondary_buy": "更保守买价",
        "stop_loss": "跌破就卖（止损）",
        "take_profit": "到了可卖（目标）",
        "risk_reward": "划不划算",
        "risk": "最大风险",
        "confidence": "信心",
        "warnings": "特别注意",
        "score_label": "评分",
        "score_unit": "分",
        "headlines": {
            "buy": "可以考虑分批买进，但别一次押满",
            "add": "可以加码，但先等价格回到合理位置",
            "hold": "先拿着不动，不用急着买也不用急着卖",
            "watch": "先观望，不要急着买，等更好的机会",
            "reduce": "先卖掉一部分，先把风险降下来",
            "sell": "建议卖出，先保住本金",
            "avoid": "不建议买，先避开",
            "alert": "风险升高，有股票要特别小心",
        },
        "default_headline": "先观望，等信号更清楚再说",
        "no_position_defaults": {
            "buy": "可以小量试单，跌破止损就认赔",
            "add": "可以小量加码，跌破止损就认赔",
            "hold": "先不要追买，等回到合理价再说",
            "watch": "先不要买，观望就好",
            "reduce": "不要买，避开风险",
            "sell": "不要买，避开风险",
            "avoid": "不要买，先避开",
            "alert": "不要买，先避开风险",
        },
        "has_position_defaults": {
            "buy": "可以续抱，跌破止损才卖",
            "add": "可以续抱，跌破止损才卖",
            "hold": "继续持有，跌破止损才卖",
            "watch": "先续抱，但不要加码",
            "reduce": "先卖一部分，剩下的设好止损",
            "sell": "建议卖出或减码，不要硬撑",
            "avoid": "建议减码或卖出，不要硬撑",
            "alert": "建议减码或卖出，不要硬撑",
        },
        "rr_ok": "拿 1 元风险约换 {ratio:.1f} 元利润（划算）",
        "rr_mid": "拿 1 元风险约换 {ratio:.1f} 元利润（普通）",
        "rr_bad": "拿 1 元风险只换约 {ratio:.1f} 元利润（不划算，别急）",
        "rr_invalid": "止损或目标价设置不合理，先别照做",
        "warn_no_stop": "报告没有给止损价，先别急着买",
        "warn_bad_stop": "止损价没有低于买入价，点位不合理",
        "warn_bad_target": "目标价没有高于买入价，赚赔不成立",
        "warn_chase": "现价比理想买点高 {pct:.1f}%，别追高，等回落",
        "warn_below_ideal": "现价已低于理想买点 {pct:.1f}%，先确认没有转弱再买",
        "warn_broken_stop": "现价已经跌破止损价，不该再进场",
        "warn_bad_rr": "赚赔比小于 1，不划算",
    },
    "en": {
        "title": "Read this first (plain English)",
        "colon": ": ",
        "action_heading": "What to do now",
        "no_position": "If you do not own it",
        "has_position": "If you already own it",
        "one_liner": "One-line takeaway",
        "bull_heading": "Why it could rise",
        "bear_heading": "Why it could fall",
        "levels": "Reference prices",
        "ideal_buy": "Ideal buy",
        "secondary_buy": "Conservative buy",
        "stop_loss": "Stop loss",
        "take_profit": "Take profit",
        "risk_reward": "Reward vs risk",
        "risk": "Main risk",
        "confidence": "Confidence",
        "warnings": "Watch out",
        "score_label": "Score",
        "score_unit": "",
        "headlines": {
            "buy": "You can buy in batches, but do not go all in at once",
            "add": "You can add, but wait for a reasonable price first",
            "hold": "Hold what you have; no need to buy or sell in a hurry",
            "watch": "Wait and watch; do not rush to buy",
            "reduce": "Sell part of the position to cut risk first",
            "sell": "Selling is advised to protect your capital",
            "avoid": "Do not buy; stay away for now",
            "alert": "Risk is elevated; be extra careful if you hold it",
        },
        "default_headline": "Wait for a clearer signal",
        "no_position_defaults": {
            "buy": "Try a small position; cut the loss if stop loss breaks",
            "add": "Try a small add; cut the loss if stop loss breaks",
            "hold": "Do not chase; wait for a reasonable price",
            "watch": "Do not buy yet; just watch",
            "reduce": "Do not buy; avoid the risk",
            "sell": "Do not buy; avoid the risk",
            "avoid": "Do not buy; stay away",
            "alert": "Do not buy; avoid the risk",
        },
        "has_position_defaults": {
            "buy": "Keep holding; sell only if stop loss breaks",
            "add": "Keep holding; sell only if stop loss breaks",
            "hold": "Keep holding; sell only if stop loss breaks",
            "watch": "Keep holding, but do not add",
            "reduce": "Sell part now and set a stop loss on the rest",
            "sell": "Sell or reduce; do not hold and hope",
            "avoid": "Sell or reduce; do not hold and hope",
            "alert": "Sell or reduce; do not hold and hope",
        },
        "rr_ok": "Risk 1 to make about {ratio:.1f} (good)",
        "rr_mid": "Risk 1 to make about {ratio:.1f} (average)",
        "rr_bad": "Risk 1 to make only about {ratio:.1f} (not worth it)",
        "rr_invalid": "Stop loss or target looks wrong; do not follow it yet",
        "warn_no_stop": "No stop loss in this report; do not rush to buy",
        "warn_bad_stop": "Stop loss is not below the buy price",
        "warn_bad_target": "Target is not above the buy price",
        "warn_chase": "Price is {pct:.1f}% above the ideal buy; do not chase",
        "warn_below_ideal": "Price is {pct:.1f}% below the ideal buy; confirm it is not weakening",
        "warn_broken_stop": "Price is already below the stop loss; do not enter",
        "warn_bad_rr": "Reward/risk is below 1; not worth it",
    },
    "ko": {
        "title": "먼저 여기부터 (쉬운 설명)",
        "colon": ": ",
        "action_heading": "지금 할 일",
        "no_position": "아직 없다면",
        "has_position": "이미 가지고 있다면",
        "one_liner": "한 줄 요약",
        "bull_heading": "오르는 이유",
        "bear_heading": "내리는 이유",
        "levels": "참고 가격",
        "ideal_buy": "매수 참고가",
        "secondary_buy": "보수적 매수가",
        "stop_loss": "손절가(아래로 가면 매도)",
        "take_profit": "목표가(도달하면 매도 검토)",
        "risk_reward": "손익비",
        "risk": "최대 리스크",
        "confidence": "신뢰도",
        "warnings": "주의",
        "score_label": "점수",
        "score_unit": "점",
        "headlines": {
            "buy": "분할 매수는 가능하지만 한 번에 다 사지 마세요",
            "add": "추가 매수는 가능하지만 가격이 돌아올 때까지 기다리세요",
            "hold": "가지고 있는 것은 유지하고, 서두르지 마세요",
            "watch": "관망하세요. 지금은 급하게 사지 마세요",
            "reduce": "먼저 일부 매도해서 리스크를 줄이세요",
            "sell": "매도를 권합니다. 원금을 먼저 지키세요",
            "avoid": "매수하지 마세요. 일단 피하세요",
            "alert": "리스크가 높습니다. 보유 중이면 특히 조심하세요",
        },
        "default_headline": "신호가 더 분명해질 때까지 관망하세요",
        "no_position_defaults": {
            "buy": "소량으로만 시작하고 손절가 아래면 정리하세요",
            "add": "소량만 추가하고 손절가 아래면 정리하세요",
            "hold": "추격 매수하지 말고 합리적인 가격을 기다리세요",
            "watch": "아직 사지 말고 관망하세요",
            "reduce": "사지 말고 리스크를 피하세요",
            "sell": "사지 말고 리스크를 피하세요",
            "avoid": "사지 말고 피하세요",
            "alert": "사지 말고 리스크를 피하세요",
        },
        "has_position_defaults": {
            "buy": "보유는 유지하고 손절가 아래면 매도하세요",
            "add": "보유는 유지하고 손절가 아래면 매도하세요",
            "hold": "보유는 유지하고 손절가 아래면 매도하세요",
            "watch": "보유는 유지하되 추가 매수는 하지 마세요",
            "reduce": "일부 매도하고 남은 물량에 손절가를 두세요",
            "sell": "매도하거나 비중을 줄이세요. 버티지 마세요",
            "avoid": "매도하거나 비중을 줄이세요. 버티지 마세요",
            "alert": "매도하거나 비중을 줄이세요. 버티지 마세요",
        },
        "rr_ok": "1의 리스크로 약 {ratio:.1f}의 수익 (괜찮음)",
        "rr_mid": "1의 리스크로 약 {ratio:.1f}의 수익 (보통)",
        "rr_bad": "1의 리스크로 약 {ratio:.1f}의 수익뿐 (비효율)",
        "rr_invalid": "손절가나 목표가가 부적절합니다. 따라 하지 마세요",
        "warn_no_stop": "보고서에 손절가가 없습니다. 급하게 사지 마세요",
        "warn_bad_stop": "손절가가 매수가보다 낮지 않습니다",
        "warn_bad_target": "목표가가 매수가보다 높지 않습니다",
        "warn_chase": "현재가가 매수 참고가보다 {pct:.1f}% 높습니다. 추격하지 마세요",
        "warn_below_ideal": "현재가가 매수 참고가보다 {pct:.1f}% 낮습니다. 약세 확인 후 접근하세요",
        "warn_broken_stop": "현재가가 이미 손절가 아래입니다. 진입하지 마세요",
        "warn_bad_rr": "손익비가 1 미만이라 비효율적입니다",
    },
}


def get_plain_title(report_language: Optional[str]) -> str:
    """Return the localized section title for the plain-language summary."""
    return _PLAIN_TEXT[normalize_report_language(report_language)]["title"]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _clean_level(value: Any) -> str:
    text = _text(value)
    if not text or text.upper() in {"N/A", "NA", "NONE", "NULL", "NAN", "-", "--"}:
        return ""
    lowered = text.lower()
    for prefix in _LEVEL_PREFIXES:
        if lowered.startswith(prefix):
            text = text[len(prefix):].lstrip(" ：:")
            break
    text = re.sub(r"[（(][^）)]*[）)]", "", text).strip(" ：:，,;；")
    return text[:40]


def _numbers(text: str) -> List[float]:
    values: List[float] = []
    for match in _NUM_RE.finditer(text or ""):
        try:
            values.append(float(match.group(0).replace(",", "")))
        except ValueError:
            continue
    return values


def _to_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = _text(value).replace(",", "")
    match = _NUM_RE.search(text)
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


def _price_bounds(text: str) -> Optional[Tuple[float, float]]:
    values = _numbers(text)
    if not values:
        return None
    if len(values) >= 2 and _RANGE_RE.search(text):
        return min(values[0], values[1]), max(values[0], values[1])
    return values[0], values[0]


def _risk_reward(
    ideal_buy: str,
    stop_loss: str,
    take_profit: str,
    text_map: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    entry_bounds = _price_bounds(ideal_buy)
    stop_bounds = _price_bounds(stop_loss)
    target_bounds = _price_bounds(take_profit)
    if not (entry_bounds and stop_bounds and target_bounds):
        return None
    entry = entry_bounds[1]  # conservative: highest entry in a range
    stop = stop_bounds[0]  # conservative: lowest stop in a range
    target = target_bounds[0]  # conservative: lowest target in a range
    risk = entry - stop
    reward = target - entry
    if risk <= 0 or reward <= 0:
        return {"ratio": None, "rating": "invalid", "text": text_map["rr_invalid"]}
    ratio = reward / risk
    if ratio >= 2:
        rating, template = "good", text_map["rr_ok"]
    elif ratio >= 1:
        rating, template = "average", text_map["rr_mid"]
    else:
        rating, template = "poor", text_map["rr_bad"]
    return {
        "ratio": round(ratio, 2),
        "rating": rating,
        "text": template.format(ratio=ratio),
        "entry": round(entry, 4),
        "stop_loss": round(stop, 4),
        "take_profit": round(target, 4),
    }


def build_plain_summary(result: Any, report_language: Optional[str] = None) -> Dict[str, Any]:
    """Build a deterministic plain-language summary from an AnalysisResult."""
    language = normalize_report_language(report_language or getattr(result, "report_language", "zh"))
    text_map = _PLAIN_TEXT[language]
    dashboard = getattr(result, "dashboard", None)
    dashboard = dashboard if isinstance(dashboard, dict) else {}
    core = dashboard.get("core_conclusion") if isinstance(dashboard.get("core_conclusion"), dict) else {}
    battle = dashboard.get("battle_plan") if isinstance(dashboard.get("battle_plan"), dict) else {}
    intel = dashboard.get("intelligence") if isinstance(dashboard.get("intelligence"), dict) else {}
    sniper = battle.get("sniper_points") if isinstance(battle.get("sniper_points"), dict) else {}
    position_advice = core.get("position_advice") if isinstance(core.get("position_advice"), dict) else {}

    action_fields = display_action_fields_for_result(result, report_language=language)
    action = action_fields.get("action")
    action_label = action_fields.get("action_label") or _text(getattr(result, "operation_advice", None))

    headline = text_map["headlines"].get(action or "", text_map["default_headline"])
    no_position = _text(position_advice.get("no_position")) or text_map["no_position_defaults"].get(
        action or "", text_map["no_position_defaults"].get("watch", "")
    )
    has_position = _text(position_advice.get("has_position")) or text_map["has_position_defaults"].get(
        action or "", text_map["has_position_defaults"].get("hold", "")
    )

    one_sentence = _text(core.get("one_sentence"))
    analysis_summary = _text(getattr(result, "analysis_summary", None))
    summary = one_sentence or analysis_summary

    levels: Dict[str, str] = {}
    for key in ("ideal_buy", "secondary_buy", "stop_loss", "take_profit"):
        cleaned = _clean_level(sniper.get(key))
        if cleaned:
            levels[key] = cleaned

    price_position = (
        dashboard.get("data_perspective", {}).get("price_position", {})
        if isinstance(dashboard.get("data_perspective"), dict)
        else {}
    )
    current_price = _to_float(getattr(result, "current_price", None))
    if current_price is None and isinstance(price_position, dict):
        current_price = _to_float(price_position.get("current_price"))

    risk_reward: Optional[Dict[str, Any]] = None
    if action in {"buy", "add", "hold", "watch", None} and all(
        levels.get(key) for key in ("ideal_buy", "stop_loss", "take_profit")
    ):
        risk_reward = _risk_reward(
            levels["ideal_buy"], levels["stop_loss"], levels["take_profit"], text_map
        )

    entry_bounds = _price_bounds(levels.get("ideal_buy", ""))
    stop_bounds = _price_bounds(levels.get("stop_loss", ""))
    target_bounds = _price_bounds(levels.get("take_profit", ""))
    entry_value = entry_bounds[1] if entry_bounds else None
    stop_value = stop_bounds[0] if stop_bounds else None
    target_value = target_bounds[0] if target_bounds else None

    warnings: List[str] = []
    if action in {"buy", "add"}:
        if not levels.get("stop_loss"):
            warnings.append(text_map["warn_no_stop"])
        if entry_value is not None and stop_value is not None and stop_value >= entry_value:
            warnings.append(text_map["warn_bad_stop"])
        if entry_value is not None and target_value is not None and target_value <= entry_value:
            warnings.append(text_map["warn_bad_target"])
        if risk_reward and risk_reward.get("rating") == "poor":
            warnings.append(text_map["warn_bad_rr"])
    if action in {"buy", "add", "watch"}:
        if current_price is not None and stop_value is not None and current_price <= stop_value:
            warnings.append(text_map["warn_broken_stop"])
        if current_price is not None and entry_value is not None and entry_value > 0:
            diff_pct = (current_price - entry_value) / entry_value * 100
            if diff_pct > 3:
                warnings.append(text_map["warn_chase"].format(pct=diff_pct))
            elif diff_pct < -3 and action in {"buy", "add"}:
                warnings.append(text_map["warn_below_ideal"].format(pct=abs(diff_pct)))

    risk_warning_raw = getattr(result, "risk_warning", None)
    if isinstance(risk_warning_raw, list):
        risk = "；".join(_text(item) for item in risk_warning_raw if _text(item))
    elif isinstance(risk_warning_raw, str):
        risk = risk_warning_raw.strip()
    else:
        risk = ""
    if not risk:
        risk_alerts = intel.get("risk_alerts")
        if isinstance(risk_alerts, list):
            risk = next((_text(item) for item in risk_alerts if _text(item)), "")
        elif isinstance(risk_alerts, str):
            risk = risk_alerts.strip()

    attribution = dashboard.get("signal_attribution") if isinstance(dashboard.get("signal_attribution"), dict) else {}
    bull_reasons: List[str] = []
    bear_reasons: List[str] = []

    def _push_reason(bucket: List[str], value: Any) -> None:
        text = _text(value)
        if not text or len(bucket) >= 3:
            return
        text = text[:90]
        if text in bucket or text == risk:
            return
        bucket.append(text)

    _push_reason(bull_reasons, attribution.get("strongest_bullish_signal"))
    _push_reason(bear_reasons, attribution.get("strongest_bearish_signal"))
    catalysts = intel.get("positive_catalysts")
    if isinstance(catalysts, list):
        for item in catalysts[:2]:
            _push_reason(bull_reasons, item)
    risk_alerts = intel.get("risk_alerts")
    if isinstance(risk_alerts, list):
        for item in risk_alerts[:2]:
            _push_reason(bear_reasons, item)
    op_reason = _text(getattr(result, "buy_reason", None))
    if op_reason:
        if action in {"buy", "add"}:
            _push_reason(bull_reasons, op_reason)
        elif action in {"sell", "reduce", "avoid", "alert"}:
            _push_reason(bear_reasons, op_reason)

    confidence_raw = _text(getattr(result, "confidence_level", None))
    confidence = localize_confidence_level(confidence_raw, language) if confidence_raw else ""

    score = getattr(result, "sentiment_score", None)

    return {
        "title": text_map["title"],
        "action": action,
        "action_label": action_label,
        "headline": headline,
        "summary": summary,
        "no_position": no_position,
        "has_position": has_position,
        "levels": levels,
        "risk_reward": risk_reward,
        "risk": risk,
        "bull_reasons": bull_reasons,
        "bear_reasons": bear_reasons,
        "confidence": confidence,
        "score": score,
        "warnings": warnings,
    }


def format_plain_summary_lines(
    plain: Dict[str, Any],
    report_language: Optional[str] = None,
    *,
    heading_level: Optional[int] = None,
    stock_title: Optional[str] = None,
) -> List[str]:
    """Format a plain summary as readable markdown bullet lines."""
    language = normalize_report_language(report_language)
    text_map = _PLAIN_TEXT[language]
    colon = text_map["colon"]
    lines: List[str] = []
    if stock_title:
        if heading_level:
            lines.extend([f"{'#' * heading_level} {stock_title}", ""])
        else:
            lines.append(f"**{stock_title}**")

    meta_parts: List[str] = []
    if plain.get("action_label"):
        meta_parts.append(str(plain["action_label"]))
    score = plain.get("score")
    if score not in (None, ""):
        meta_parts.append(f"{text_map['score_label']} {score}{text_map['score_unit']}")
    if plain.get("confidence"):
        meta_parts.append(f"{text_map['confidence']} {plain['confidence']}")
    meta = f"（{'｜'.join(meta_parts)}）" if meta_parts and language == "zh" else (
        f" ({' | '.join(meta_parts)})" if meta_parts else ""
    )

    lines.append(f"**👉 {text_map['action_heading']}{colon}{plain.get('headline', '')}**{meta}")
    lines.append(f"- 🆕 **{text_map['no_position']}**{colon}{plain.get('no_position', '')}")
    lines.append(f"- 💼 **{text_map['has_position']}**{colon}{plain.get('has_position', '')}")
    if plain.get("summary"):
        lines.append(f"- 💬 **{text_map['one_liner']}**{colon}{plain['summary']}")

    reason_separator = "；" if language == "zh" else "; "
    bull_reasons = plain.get("bull_reasons") if isinstance(plain.get("bull_reasons"), list) else []
    if bull_reasons:
        lines.append(
            f"- 📈 **{text_map['bull_heading']}**{colon}{reason_separator.join(str(item) for item in bull_reasons)}"
        )
    bear_reasons = plain.get("bear_reasons") if isinstance(plain.get("bear_reasons"), list) else []
    if bear_reasons:
        lines.append(
            f"- 📉 **{text_map['bear_heading']}**{colon}{reason_separator.join(str(item) for item in bear_reasons)}"
        )

    levels = plain.get("levels") if isinstance(plain.get("levels"), dict) else {}
    level_parts = [
        f"{text_map[key]} {levels[key]}"
        for key in ("ideal_buy", "secondary_buy", "stop_loss", "take_profit")
        if levels.get(key)
    ]
    if level_parts:
        separator = " ｜ " if language == "zh" else " | "
        lines.append(f"- 🎯 **{text_map['levels']}**{colon}{separator.join(level_parts)}")

    risk_reward = plain.get("risk_reward") if isinstance(plain.get("risk_reward"), dict) else None
    if risk_reward and risk_reward.get("text"):
        lines.append(f"- ⚖️ **{text_map['risk_reward']}**{colon}{risk_reward['text']}")

    if plain.get("risk"):
        lines.append(f"- ⚠️ **{text_map['risk']}**{colon}{plain['risk']}")

    warnings = plain.get("warnings") if isinstance(plain.get("warnings"), list) else []
    if warnings:
        separator = "；" if language == "zh" else "; "
        lines.append(f"- ❗ **{text_map['warnings']}**{colon}{separator.join(str(item) for item in warnings)}")
    return lines
