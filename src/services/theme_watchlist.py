# -*- coding: utf-8 -*-
"""Theme/sector watchlist loading and board summary rendering.

Themes live in a user-editable JSON file (default ``config/themes.json``,
override with ``THEME_WATCHLIST_FILE``). Each theme expands to stock codes for
the regular analysis pipeline; this module only loads the mapping and renders
the board-level overview that is prepended to the standard report.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.report_language import (
    get_report_labels,
    get_signal_level,
    localize_trend_prediction,
    normalize_report_language,
)
from src.schemas.decision_action import (
    display_action_fields_for_result,
    display_decision_type_for_result,
    display_operation_advice_for_result,
)

DEFAULT_THEME_FILE = Path(__file__).resolve().parents[2] / "config" / "themes.json"

_BUCKET_TO_SIGNAL = {
    "buy": "buy",
    "add": "buy",
    "hold": "hold",
    "reduce": "reduce",
    "sell": "sell",
    "watch": "watch",
    "avoid": "hold",
    "alert": "sell",
}

_TEXT: Dict[str, Dict[str, str]] = {
    "zh": {
        "title": "板块日报",
        "overview": "板块总览",
        "board": "板块",
        "avg_score": "均分",
        "avg_change": "平均涨跌",
        "leader": "最强标的",
        "missing": "未取得分析结果",
        "stocks": "只股票",
        "boards": "个板块",
        "one_line": "一句话",
    },
    "en": {
        "title": "Theme Board",
        "overview": "Theme Overview",
        "board": "Theme",
        "avg_score": "Avg Score",
        "avg_change": "Avg Change",
        "leader": "Leader",
        "missing": "No analysis result",
        "stocks": "stocks",
        "boards": "themes",
        "one_line": "Takeaway",
    },
    "ko": {
        "title": "테마 보드",
        "overview": "테마 개요",
        "board": "테마",
        "avg_score": "평균 점수",
        "avg_change": "평균 등락",
        "leader": "최강 종목",
        "missing": "분석 결과 없음",
        "stocks": "종목",
        "boards": "테마",
        "one_line": "한 줄 요약",
    },
}


def _default_theme_path() -> Path:
    env_path = (os.getenv("THEME_WATCHLIST_FILE") or "").strip()
    if not env_path:
        return DEFAULT_THEME_FILE
    path = Path(env_path).expanduser()
    return path if path.is_absolute() else Path.cwd() / path


def load_theme_watchlist(path: Optional[Any] = None) -> Dict[str, List[str]]:
    """Load and validate the theme -> stock codes mapping."""
    theme_path = Path(path).expanduser() if path else _default_theme_path()
    if not theme_path.exists():
        raise FileNotFoundError(f"找不到板块配置文件: {theme_path}")
    try:
        data = json.loads(theme_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"板块配置不是有效 JSON: {theme_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"板块配置必须是 JSON 对象: {theme_path}")

    themes: Dict[str, List[str]] = {}
    for raw_name, raw_codes in data.items():
        name = str(raw_name or "").strip()
        if not name or not isinstance(raw_codes, list):
            raise ValueError(f"板块配置项格式无效: {raw_name!r} 应为 \"板块名\": [\"代码\", ...]")
        codes: List[str] = []
        for item in raw_codes:
            code = str(item or "").strip().upper()
            if code and code not in codes:
                codes.append(code)
        if codes:
            themes[name] = codes
    if not themes:
        raise ValueError(f"板块配置为空: {theme_path}")
    return themes


def select_themes(spec: Optional[str], watchlist: Dict[str, List[str]]) -> Dict[str, List[str]]:
    """Select themes by comma-separated names, or all themes when spec is blank/all."""
    if not watchlist:
        raise ValueError("板块配置为空")
    raw_spec = str(spec or "").strip()
    if not raw_spec or raw_spec.lower() in {"all", "*"}:
        return {name: list(codes) for name, codes in watchlist.items()}

    lookup = {name.lower(): name for name in watchlist}
    selected: Dict[str, List[str]] = {}
    unknown: List[str] = []
    for token in re.split(r"[,，]", raw_spec):
        name = token.strip()
        if not name:
            continue
        canonical = lookup.get(name.lower())
        if canonical is None:
            unknown.append(name)
            continue
        if canonical not in selected:
            selected[canonical] = list(watchlist[canonical])
    if unknown:
        raise ValueError(
            f"未知板块: {', '.join(unknown)}；可选板块: {', '.join(watchlist)}"
        )
    if not selected:
        raise ValueError(f"未指定有效板块: {raw_spec}")
    return selected


def get_theme_codes(themes: Dict[str, List[str]]) -> List[str]:
    """Return deduplicated codes across themes, preserving order."""
    codes: List[str] = []
    for items in themes.values():
        for code in items:
            if code not in codes:
                codes.append(code)
    return codes


def _format_change(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "N/A"
    return f"{number:+.2f}%"


def _result_emoji(result: Any, report_language: str) -> str:
    action = display_action_fields_for_result(result, report_language=report_language).get("action")
    advice = display_operation_advice_for_result(result, report_language=report_language)
    signal = _BUCKET_TO_SIGNAL.get(action or "", action or advice)
    _, emoji, _ = get_signal_level(signal, getattr(result, "sentiment_score", None), report_language)
    return emoji


def build_theme_report(
    results: List[Any],
    theme_groups: Dict[str, List[str]],
    *,
    report_language: Optional[str] = None,
    report_date: Optional[str] = None,
) -> str:
    """Render a theme overview section from analyzed results."""
    if not theme_groups:
        return ""
    language = normalize_report_language(
        report_language
        or next(
            (getattr(r, "report_language", None) for r in results if getattr(r, "report_language", None)),
            None,
        )
        or "zh"
    )
    text = _TEXT[language]
    labels = get_report_labels(language)
    date_text = report_date or datetime.now().strftime("%Y-%m-%d")

    by_code: Dict[str, Any] = {}
    for result in results or []:
        code = str(getattr(result, "code", "") or "").strip().upper()
        if code:
            by_code[code] = result

    total_codes = sum(len(items) for items in theme_groups.values())
    lines: List[str] = [
        f"# 🧩 {date_text} {text['title']}",
        "",
        f"> {len(theme_groups)} {text['boards']} / {total_codes} {text['stocks']}",
        "",
        f"## 🧩 {text['overview']}",
        "",
        f"| {text['board']} | {text['avg_score']} | {text['avg_change']} | "
        f"🟢{labels['buy_label']} | 🟡{labels['watch_label']} | 🔴{labels['sell_label']} | {text['leader']} |",
        "|---|---|---|---|---|---|---|",
    ]

    per_theme: List[tuple[str, List[Any], List[str]]] = []
    for theme_name, codes in theme_groups.items():
        found: List[Any] = []
        missing: List[str] = []
        for code in codes:
            result = by_code.get(code.upper())
            if result is None:
                missing.append(code)
            else:
                found.append(result)
        per_theme.append((theme_name, found, missing))

        if found:
            scores = [float(getattr(r, "sentiment_score", 0) or 0) for r in found]
            avg_score = sum(scores) / len(scores)
            changes = [
                float(r.change_pct)
                for r in found
                if getattr(r, "change_pct", None) is not None
                and isinstance(r.change_pct, (int, float))
            ]
            avg_change = _format_change(sum(changes) / len(changes)) if changes else "N/A"
            buckets = [display_decision_type_for_result(r, report_language=language) for r in found]
            buy_count = buckets.count("buy")
            sell_count = buckets.count("sell")
            hold_count = len(buckets) - buy_count - sell_count
            leader = max(found, key=lambda r: float(getattr(r, "sentiment_score", 0) or 0))
            leader_advice = display_operation_advice_for_result(leader, report_language=language)
            leader_text = (
                f"{getattr(leader, 'code', '')} "
                f"{getattr(leader, 'sentiment_score', '')}{text.get('score_unit', '')} {leader_advice}"
            )
            lines.append(
                f"| {theme_name} | {avg_score:.1f} | {avg_change} | "
                f"{buy_count} | {hold_count} | {sell_count} | {leader_text} |"
            )
        else:
            lines.append(f"| {theme_name} | N/A | N/A | 0 | 0 | 0 | N/A |")

    lines.append("")
    for theme_name, found, missing in per_theme:
        lines.extend([f"## {theme_name}", ""])
        if not found and not missing:
            lines.append(f"- {text['missing']}")
        for result in sorted(found, key=lambda r: float(getattr(r, "sentiment_score", 0) or 0), reverse=True):
            emoji = _result_emoji(result, language)
            advice = display_operation_advice_for_result(result, report_language=language)
            trend = localize_trend_prediction(getattr(result, "trend_prediction", ""), language)
            change = _format_change(getattr(result, "change_pct", None))
            lines.append(
                f"- {emoji} **{getattr(result, 'code', '')}** {getattr(result, 'name', '') or ''} "
                f"{advice} | {labels['score_label']} {getattr(result, 'sentiment_score', '')} | {trend} | {change}"
            )
            summary = str(getattr(result, "analysis_summary", "") or "").strip()
            if summary:
                lines.append(f"  - {text['one_line']}: {summary[:100]}")
        for code in missing:
            lines.append(f"- {text['missing']}: **{code}**")
        lines.append("")
    return "\n".join(lines).rstrip()
