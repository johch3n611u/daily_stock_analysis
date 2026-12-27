# -*- coding: utf-8 -*-
"""Tests for theme watchlist loading, board summary, and outlook rendering."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.analyzer import AnalysisResult
from src.config import Config
from src.core.pipeline import StockAnalysisPipeline
from src.enums import ReportType
from src.notification import NotificationService
from src.services.theme_watchlist import (
    build_theme_report,
    get_theme_codes,
    load_theme_watchlist,
    select_themes,
)


def _make_result(code, name, score, advice="持有", change_pct=1.5, **overrides):
    payload = dict(
        code=code,
        name=name,
        sentiment_score=score,
        trend_prediction="看多",
        operation_advice=advice,
        decision_type="hold",
        report_language="zh",
        analysis_summary=f"{code} 摘要",
        change_pct=change_pct,
    )
    payload.update(overrides)
    return AnalysisResult(**payload)


class ThemeWatchlistTestCase(unittest.TestCase):
    def test_default_themes_load(self) -> None:
        themes = load_theme_watchlist()

        for name in ("光通信", "晶片", "電力", "儲存", "算力"):
            self.assertIn(name, themes)
        self.assertIn("NVDA", themes["晶片"])
        self.assertTrue(all(code == code.upper() for codes in themes.values() for code in codes))

    def test_select_themes_orders_and_dedupes_codes(self) -> None:
        watchlist = {"光通信": ["COHR", "LITE"], "晶片": ["NVDA", "COHR"], "電力": ["VST"]}

        selected = select_themes("晶片, 光通信", watchlist)
        self.assertEqual(list(selected.keys()), ["晶片", "光通信"])
        self.assertEqual(get_theme_codes(selected), ["NVDA", "COHR", "LITE"])

        self.assertEqual(list(select_themes("all", watchlist).keys()), ["光通信", "晶片", "電力"])
        with self.assertRaises(ValueError):
            select_themes("不存在", watchlist)

    def test_theme_report_groups_scores_and_missing(self) -> None:
        results = [
            _make_result("COHR", "Coherent", 75, advice="买入", change_pct=2.0),
            _make_result("LITE", "Lumentum", 45, advice="观望", change_pct=-1.0),
            _make_result("NVDA", "Nvidia", 60, advice="持有", change_pct=0.5),
        ]
        groups = {"光通信": ["COHR", "LITE", "MISSING"], "晶片": ["NVDA"]}

        report = build_theme_report(results, groups, report_date="2026-12-28")

        self.assertIn("2026-12-28 板块日报", report)
        self.assertIn("板块总览", report)
        self.assertIn("| 光通信 | 60.0 | +0.50% | 1 | 1 | 0 | COHR 75 买入 |", report)
        self.assertIn("| 晶片 | 60.0 | +0.50% | 1 | 0 | 0 | NVDA 60 买入 |", report)
        self.assertIn("未取得分析结果: **MISSING**", report)
        self.assertIn("COHR 摘要", report)

    def test_pipeline_prepends_theme_report_when_configured(self) -> None:
        pipeline = object.__new__(StockAnalysisPipeline)
        pipeline.theme_groups = {"晶片": ["NVDA"]}
        pipeline.config = Config(stock_list=[], report_language="zh")
        pipeline.notifier = mock.MagicMock()
        pipeline.notifier.generate_aggregate_report.return_value = "BASE REPORT"

        out = pipeline._generate_aggregate_report([_make_result("NVDA", "Nvidia", 60)], ReportType.SIMPLE)

        self.assertTrue(out.startswith("# 🧩"))
        self.assertIn("板块总览", out)
        self.assertTrue(out.endswith("BASE REPORT"))

    @mock.patch("src.notification.get_config")
    def test_outlook_section_rendered_in_dashboard_report(self, mock_get_config) -> None:
        for renderer_enabled in (False, True):
            with self.subTest(renderer_enabled=renderer_enabled):
                mock_get_config.return_value = Config(stock_list=[], report_renderer_enabled=renderer_enabled)
                service = NotificationService()
                result = _make_result(
                    "QQQ",
                    "Invesco QQQ",
                    60,
                    short_term_outlook="短线回踩支撑",
                    medium_term_outlook="中线看均线",
                    long_term_outlook="长线看 AI 资本开支",
                    dashboard={"core_conclusion": {"one_sentence": "持有观察"}},
                )

                out = service.generate_dashboard_report([result], report_date="2026-12-28")

                self.assertIn("短中长期展望", out)
                self.assertIn("短线回踩支撑", out)
                self.assertIn("中线看均线", out)
                self.assertIn("长线看 AI 资本开支", out)


if __name__ == "__main__":
    unittest.main()
