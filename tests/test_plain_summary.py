# -*- coding: utf-8 -*-
"""Tests for deterministic plain-language summary output."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.analyzer import AnalysisResult
from src.config import Config
from src.notification import NotificationService
from src.services.plain_summary import (
    build_plain_summary,
    format_plain_summary_lines,
    get_plain_title,
)


def _make_result(**overrides):
    payload = dict(
        code="QQQ",
        name="Invesco QQQ",
        sentiment_score=72,
        trend_prediction="看多",
        operation_advice="持有",
        decision_type="hold",
        report_language="zh",
        analysis_summary="趋势向上，等回踩再买。",
        dashboard={
            "core_conclusion": {
                "one_sentence": "等回到 100 附近再买，跌破 90 要卖。",
                "position_advice": {
                    "no_position": "等 100 附近分批买。",
                    "has_position": "继续持有，跌破 90 卖出。",
                },
            },
            "intelligence": {
                "risk_alerts": ["财报前波动可能放大"],
                "positive_catalysts": ["降息预期升温", "资金回流科技股"],
            },
            "signal_attribution": {
                "strongest_bullish_signal": "站上季线且量能放大",
                "strongest_bearish_signal": "量能不足，追高意愿弱",
            },
            "battle_plan": {
                "sniper_points": {
                    "ideal_buy": "理想入场位：100元（回踩均线）",
                    "stop_loss": "止损位：90元",
                    "take_profit": "目标位：130元",
                }
            },
            "data_perspective": {"price_position": {"current_price": "105"}},
        },
    )
    payload.update(overrides)
    return AnalysisResult(**payload)


class PlainSummaryTestCase(unittest.TestCase):
    def test_uses_score_aligned_canonical_action(self) -> None:
        result = _make_result(sentiment_score=72, operation_advice="持有", decision_type="hold")

        plain = build_plain_summary(result, "zh")

        self.assertEqual(plain["action"], "buy")
        self.assertEqual(plain["action_label"], "买入")
        self.assertIn("分批买进", plain["headline"])

    def test_risk_reward_and_chase_warning_from_clean_levels(self) -> None:
        plain = build_plain_summary(_make_result(), "zh")

        self.assertEqual(plain["levels"]["ideal_buy"], "100元")
        self.assertEqual(plain["risk_reward"]["ratio"], 3.0)
        self.assertEqual(plain["risk_reward"]["rating"], "good")
        self.assertIn("3.0", plain["risk_reward"]["text"])
        self.assertTrue(any("5.0%" in item for item in plain["warnings"]))
        self.assertIn("财报前波动可能放大", plain["risk"])

    def test_rise_and_fall_reasons_are_surfaced(self) -> None:
        plain = build_plain_summary(_make_result(), "zh")
        lines = format_plain_summary_lines(plain, "zh")

        self.assertIn("站上季线且量能放大", plain["bull_reasons"])
        self.assertIn("降息预期升温", plain["bull_reasons"])
        self.assertIn("量能不足，追高意愿弱", plain["bear_reasons"])
        self.assertTrue(any("为什么会涨" in line and "降息预期升温" in line for line in lines))
        self.assertTrue(any("为什么会跌" in line and "量能不足" in line for line in lines))
        # 已作为「最大风险」展示的同一条风险不重复塞进下跌原因
        self.assertNotIn("财报前波动可能放大", plain["bear_reasons"])

    def test_range_levels_use_conservative_bounds(self) -> None:
        result = _make_result(
            dashboard={
                "core_conclusion": {"one_sentence": ""},
                "battle_plan": {
                    "sniper_points": {
                        "ideal_buy": "1420-1450",
                        "stop_loss": "1350",
                        "take_profit": "1580",
                    }
                },
            }
        )

        plain = build_plain_summary(result, "zh")

        self.assertEqual(plain["risk_reward"]["ratio"], 1.3)
        self.assertEqual(plain["risk_reward"]["rating"], "average")
        self.assertEqual(plain["summary"], "趋势向上，等回踩再买。")

    def test_warns_on_missing_or_inverted_levels(self) -> None:
        result = _make_result(
            dashboard={
                "core_conclusion": {"one_sentence": "等回踩"},
                "battle_plan": {
                    "sniper_points": {
                        "ideal_buy": "100",
                        "stop_loss": "105",
                        "take_profit": "95",
                    }
                },
            }
        )

        plain = build_plain_summary(result, "zh")

        self.assertEqual(plain["risk_reward"]["rating"], "invalid")
        self.assertIn("止损价没有低于买入价，点位不合理", plain["warnings"])
        self.assertIn("目标价没有高于买入价，赚赔不成立", plain["warnings"])

        no_stop = _make_result(
            dashboard={
                "core_conclusion": {"one_sentence": "等回踩"},
                "battle_plan": {"sniper_points": {"ideal_buy": "100"}},
            }
        )
        plain_no_stop = build_plain_summary(no_stop, "zh")
        self.assertIn("报告没有给止损价，先别急着买", plain_no_stop["warnings"])

    def test_english_output_and_formatting(self) -> None:
        result = _make_result(report_language="en", name="Invesco QQQ")
        plain = build_plain_summary(result, "en")

        self.assertEqual(plain["title"], "Read this first (plain English)")
        self.assertIn("batches", plain["headline"])
        lines = format_plain_summary_lines(plain, "en")
        self.assertTrue(any("What to do now" in line for line in lines))
        self.assertTrue(any("Reference prices" in line for line in lines))

    def test_to_dict_exposes_plain_summary(self) -> None:
        result = _make_result()
        payload = result.to_dict()

        self.assertIn("plain_summary", payload)
        self.assertEqual(payload["plain_summary"]["action"], "buy")
        self.assertEqual(payload["plain_summary"]["risk_reward"]["rating"], "good")

    @mock.patch("src.notification.get_config")
    def test_dashboard_and_single_reports_put_plain_block_first(self, mock_get_config) -> None:
        mock_get_config.return_value = Config(stock_list=[], report_renderer_enabled=False)
        service = NotificationService()
        result = _make_result()

        dashboard = service.generate_dashboard_report([result], report_date="2026-12-26")
        single = service.generate_single_stock_report(result)

        self.assertIn(get_plain_title("zh"), dashboard)
        self.assertLess(
            dashboard.index(get_plain_title("zh")),
            dashboard.index("分析结果摘要"),
        )
        self.assertIn("现在该做什么", dashboard)
        self.assertIn("划不划算", dashboard)
        self.assertIn("现在该做什么", single)
        self.assertIn("报告没有给止损价", service.generate_dashboard_report([
            _make_result(dashboard={"core_conclusion": {"one_sentence": "等回踩"}})
        ]))


if __name__ == "__main__":
    unittest.main()
