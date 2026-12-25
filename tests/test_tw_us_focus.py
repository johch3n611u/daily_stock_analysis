# -*- coding: utf-8 -*-
"""Regression tests for US/TW ETF focus (0050.TW / QQQ)."""

from src.analyzer import AnalysisResult
from src.data.stock_mapping import STOCK_ENGLISH_NAME_MAP, STOCK_NAME_MAP
from src.search_service import SearchResponse, SearchService
from src.services.decision_signal_outcome_service import SUPPORTED_OUTCOME_HORIZONS
from src.services.market_symbol_utils import is_tw_etf_symbol


def test_tw_etf_symbol_detection() -> None:
    assert is_tw_etf_symbol("0050.TW") is True
    assert is_tw_etf_symbol("006208.TW") is True
    assert is_tw_etf_symbol("00878.TW") is True
    assert is_tw_etf_symbol("0050.TWO") is True
    assert is_tw_etf_symbol("2330.TW") is False
    assert is_tw_etf_symbol("QQQ") is False
    assert is_tw_etf_symbol("") is False


def test_index_or_etf_detects_0050_and_qqq() -> None:
    assert SearchService.is_index_or_etf("0050.TW", "元大台湾50") is True
    assert SearchService.is_index_or_etf("0050.TW", "") is True
    assert SearchService.is_index_or_etf("006208.TW", "") is True
    assert SearchService.is_index_or_etf("2330.TW", "台积电") is False
    # QQQ stays classified even when the caller has no resolved name.
    assert SearchService.is_index_or_etf("QQQ", "") is True
    assert SearchService.is_index_or_etf("QQQ", "Invesco QQQ Trust") is True
    assert SearchService.is_index_or_etf("AAPL", "Apple") is False


def test_stock_mapping_registers_0050_and_qqq() -> None:
    assert STOCK_NAME_MAP["QQQ"] == "纳指100ETF"
    assert "QQQ" in STOCK_ENGLISH_NAME_MAP


def test_tw_etf_search_queries_avoid_a_share_terms(monkeypatch) -> None:
    service = SearchService()
    captured = []

    class FakeProvider:
        name = "FakeProvider"
        is_available = True

        def search(self, query, **kwargs):
            captured.append((query, kwargs))
            return SearchResponse(query=query, results=[], provider=self.name, success=True)

    service._providers = [FakeProvider()]
    monkeypatch.setattr("src.search_service.time.sleep", lambda *_: None)
    for method_name in (
        "_filter_news_response",
        "_normalize_and_limit_response",
        "_rank_news_response",
        "_filter_ranked_news_for_context",
        "_limit_search_response",
    ):
        monkeypatch.setattr(service, method_name, lambda response, **kwargs: response)
    monkeypatch.setattr(service, "_should_prefer_chinese_news", lambda *args, **kwargs: True)

    service.search_comprehensive_intel("0050.TW", "元大台湾50", max_searches=10)

    assert len(captured) == 6
    joined = " ".join(query for query, _ in captured)
    for forbidden in ("上交所", "深交所", "cninfo", "业绩预告", "减持"):
        assert forbidden not in joined
    assert "追蹤誤差" in joined
    assert "成分股" in joined


def test_long_term_outlook_field_and_horizons() -> None:
    result = AnalysisResult(
        code="QQQ",
        name="纳指100ETF",
        sentiment_score=60,
        trend_prediction="看多",
        operation_advice="持有",
        confidence_level="中",
    )
    result.long_term_outlook = "3-12个月展望"
    assert result.to_dict()["long_term_outlook"] == "3-12个月展望"
    assert SUPPORTED_OUTCOME_HORIZONS["swing"] == 20
    assert SUPPORTED_OUTCOME_HORIZONS["long"] == 60


def test_taiwan_market_review_region_and_profile_are_supported() -> None:
    from src.core.market_profile import get_profile
    from src.core.market_strategy import get_market_strategy_blueprint
    from src.core.trading_calendar import compute_effective_region
    from src.utils.market_review_region import (
        MARKET_REVIEW_REGION_ORDER,
        normalize_market_review_region_lenient,
    )

    assert "tw" in MARKET_REVIEW_REGION_ORDER
    assert normalize_market_review_region_lenient("tw") == "tw"
    assert normalize_market_review_region_lenient("us,tw") == "us,tw"
    assert normalize_market_review_region_lenient("both") == "cn,hk,us,jp,kr,tw"
    assert compute_effective_region("us,tw", {"us", "tw"}) == "us,tw"
    assert compute_effective_region("us,tw", {"tw"}) == "tw"
    assert get_profile("tw").region == "tw"
    assert get_profile("tw").mood_index_code == "TWII"
    assert get_market_strategy_blueprint("tw").region == "tw"
