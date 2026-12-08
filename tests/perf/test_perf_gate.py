"""性能门禁：解析 JMeter statistics.json 做阈值断言。

阈值说明（在 fixture 里通过环境变量可覆写）：
  TPS       > 5     — 混合场景 ThroughputController 限流，值较低属正常
  P95       < 500ms  — 单进程 uvicorn 单机场景
  errorRate < 1.0%  — 混合场景包含读写，错误容忍比接口层宽

单进程 FastAPI/uviorn 单机 benchmark，阈值偏保守，非容量规划上限。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import allure


# ----- 阈值 --------------------------------------------------------------
THRESHOLD = {
    "tps":        float(__import__("os").getenv("PERF_TPS_MIN", "5")),
    "p95_ms":     float(__import__("os").getenv("PERF_P95_MAX", "500")),
    "error_pct":  float(__import__("os").getenv("PERF_ERR_MAX", "1.0")),
}


@pytest.fixture(scope="session")
def total_stats(jmeter_report: dict) -> dict:
    """从 statistics.json 取 Total 条目，断言存在。"""
    stats = jmeter_report.get("aggregate", {})
    total = stats.get("Total")
    assert total is not None, f"JMeter statistics.json 缺少 Total 条目，keys={list(stats.keys())}"
    return total


# =======================================================================
# 门禁断言
# =======================================================================

@allure.feature("性能门禁")
@allure.story("混合场景吞吐")
@pytest.mark.perf
def test_tps_meets_threshold(total_stats: dict):
    """TPS 必须高于阈值（混合场景限流，阈值较低）。"""
    tps = total_stats["throughput"]
    allure.attach(f"TPS={tps:.2f}", name="Measured", attachment_type=allure.attachment_type.TEXT)
    allure.attach(f"threshold={THRESHOLD['tps']}", name="Threshold", attachment_type=allure.attachment_type.TEXT)
    assert tps >= THRESHOLD["tps"], (
        f"TPS={tps:.2f} < {THRESHOLD['tps']} —— 混合场景吞吐不足"
    )


@allure.feature("性能门禁")
@allure.story("P95 延迟")
@pytest.mark.perf
def test_p95_latency_under_threshold(total_stats: dict):
    """P95 响应时间必须低于阈值。"""
    # JMeter statistics.json: pct1=P90 pct2=P95 pct3=P99
    p95 = total_stats["pct2ResTime"]
    allure.attach(f"P95={p95:.1f}ms", name="Measured", attachment_type=allure.attachment_type.TEXT)
    allure.attach(f"threshold={THRESHOLD['p95_ms']}ms", name="Threshold", attachment_type=allure.attachment_type.TEXT)
    assert p95 <= THRESHOLD["p95_ms"], (
        f"P95={p95:.1f}ms > {THRESHOLD['p95_ms']}ms —— 延迟过高"
    )


@allure.feature("性能门禁")
@allure.story("错误率")
@pytest.mark.perf
def test_error_rate_under_threshold(total_stats: dict):
    """总体错误率必须低于阈值。"""
    err_pct = total_stats["errorPct"]
    allure.attach(f"error_rate={err_pct:.2f}%", name="Measured", attachment_type=allure.attachment_type.TEXT)
    allure.attach(f"threshold={THRESHOLD['error_pct']}%", name="Threshold", attachment_type=allure.attachment_type.TEXT)
    assert err_pct <= THRESHOLD["error_pct"], (
        f"error_rate={err_pct:.2f}% > {THRESHOLD['error_pct']}% —— 错误率过高"
    )


# =======================================================================
# 每个接口的独立指标（信息用例，不做硬断言）
# =======================================================================

@allure.feature("性能门禁")
@allure.story("接口级指标")
@pytest.mark.perf
def test_per_endpoint_metrics(jmeter_report: dict):
    """各接口的 sampleCount / TPS / P95 列出来，便于定位瓶颈。"""
    stats = jmeter_report.get("aggregate", {})
    rows = []
    for label, data in stats.items():
        if label == "Total":
            continue
        rows.append(
            f"{label:30s} samples={data['sampleCount']:6d}  "
            f"TPS={data['throughput']:.2f}  "
            f"P95={data['pct2ResTime']:.0f}ms  "
            f"err={data['errorPct']:.1f}%"
        )
    allure.attach("\n".join(rows), name="Per-endpoint metrics",
                  attachment_type=allure.attachment_type.TEXT)
    # 只是信息展示，不做断言
    assert len(rows) > 0, "JMeter 没采集到任何接口数据"
