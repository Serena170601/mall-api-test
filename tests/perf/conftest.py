"""pytest fixture：自动启动靶场 + 运行 JMeter。

设计要点：
1. session 级自动拉起 target_service（和接口层 conftest 类似）；
2. 通过 subprocess.run 调用 jmeter -n，用 .jtl 输出 + -e -o 生成 report；
3. 返回 report 目录路径，由测试函数解析 statistics.json。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import requests

ROOT = Path(__file__).resolve().parents[2]


def _default_jmeter_home() -> Path:
    """JMeter 安装目录：环境变量 > 仓库同级的 .tools（本机开发布局） > PATH。"""
    env = os.getenv("JMETER_HOME")
    if env:
        return Path(env)
    local = ROOT.parent / ".tools" / "apache-jmeter-5.6.3"
    if local.exists():
        return local
    found = shutil.which("jmeter")
    return Path(found).resolve().parent.parent if found else local


JMETER_HOME = _default_jmeter_home()
# Windows 用 jmeter.bat，Linux / macOS 用无扩展名的 jmeter 启动脚本
JMETER_BIN = JMETER_HOME / "bin" / ("jmeter.bat" if os.name == "nt" else "jmeter")


def _healthy(base_url: str) -> bool:
    try:
        return requests.get(
            f"{base_url}/health", timeout=2, proxies={"http": None, "https": None}
        ).status_code == 200
    except requests.RequestException:
        return False


@pytest.fixture(scope="session")
def jmeter_report(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """运行 JMeter 混合场景，返回 report 路径和聚合指标。"""
    base_url = os.getenv("BASE_URL", "http://127.0.0.1:8000")

    # 确保靶场在跑
    if not _healthy(base_url):
        pytest.skip(f"靶场不可用：{base_url}")

    # 环境里没有 JMeter 时给出明确提示，而不是抛 FileNotFoundError
    if not JMETER_BIN.exists():
        pytest.fail(
            f"未找到 JMeter 可执行文件：{JMETER_BIN}；"
            "请设置 JMETER_HOME 指向 JMeter 安装目录"
        )

    jmx = ROOT / "perf" / "mall_mixed.jmx"
    report_dir = tmp_path_factory.mktemp("jmeter_report")
    jtl = report_dir / "results.jtl"

    threads = os.getenv("JM_THREADS", "10")
    ramp_up = os.getenv("JM_RAMP_UP", "15")
    duration = os.getenv("JM_DURATION", "60")

    env = {**os.environ, "MALL_MOCK_TEST_MODE": "1"}
    cmd = [
        str(JMETER_BIN), "-n",
        "-t", str(jmx),
        f"-Jbase_url={base_url.replace('http://', '')}",
        f"-Jthreads={threads}",
        f"-Jramp_up={ramp_up}",
        f"-Jduration={duration}",
        "-l", str(jtl),
        "-e", "-o", str(report_dir),
    ]

    proc = subprocess.run(cmd, cwd=str(ROOT), env=env,
                          capture_output=True, text=True, errors="replace",
                          timeout=300)
    if proc.returncode != 0:
        pytest.fail(f"JMeter 退出码 {proc.returncode}\n{proc.stderr[-2000:]}")

    # 解析聚合指标
    stats_json = report_dir / "statistics.json"
    aggregate: dict[str, Any] = {}
    if stats_json.exists():
        import json as _json
        try:
            aggregate = _json.loads(stats_json.read_text(encoding="utf-8"))
        except Exception:
            aggregate = {}

    return {
        "report_dir": str(report_dir),
        "jtl": str(jtl),
        "aggregate": aggregate,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }
