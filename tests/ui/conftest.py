"""UI 测试夹具：本地驱动与 Grid 远程驱动二选一，失败自动截图。

环境变量：
- UI_BASE_URL         被测系统地址，默认取 config.base_url
- UI_BROWSER          chrome / firefox / edge，默认 chrome（本地缺 Chrome 驱动时自动退到 Edge）
- UI_HEADLESS         0 打开有头浏览器，默认 headless
- SELENIUM_REMOTE_URL 设置后走 Selenium Grid（如 http://localhost:4444/wd/hub）
- CHROMEDRIVER_PATH / EDGEDRIVER_PATH 显式指定驱动，优先级最高

驱动查找顺序：环境变量 -> 仓库 drivers/ 目录 -> PATH。
"""
from __future__ import annotations

import os
from pathlib import Path

import allure
import pytest
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.firefox.options import Options as FirefoxOptions

from core.config import settings
from core.logger import log

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def ui_base_url() -> str:
    return os.getenv("UI_BASE_URL", settings.base_url).rstrip("/")


@pytest.fixture(autouse=True)
def reset_target(ui_base_url):
    """每条 UI 用例执行前重置靶场数据，避免购物车/订单在用例之间串味。"""
    try:
        requests.post(
            f"{ui_base_url}/api/_test/reset",
            timeout=5,
            proxies={"http": None, "https": None},
        )
    except requests.RequestException:
        log.warning("靶场重置失败，继续执行；用例可能受脏数据影响")


def _is_headless() -> bool:
    return os.getenv("UI_HEADLESS", "1") != "0"


def _driver_path(env_key: str, filename: str) -> str | None:
    """只认显式配置和仓库 drivers/ 目录。

    不走 PATH：本机 PATH 里可能残留与浏览器版本不匹配的旧驱动，
    交给 Selenium Manager 反而会直接报 SessionNotCreated。
    """
    configured = os.getenv(env_key)
    if configured and Path(configured).exists():
        return configured
    local = ROOT / "drivers" / filename
    return str(local) if local.exists() else None


def _resolve_browser() -> str:
    explicit = os.getenv("UI_BROWSER")
    if explicit:
        return explicit.lower()
    if os.getenv("SELENIUM_REMOTE_URL"):
        return "chrome"
    # 本机有 Edge 驱动但没有 Chrome 驱动时直接走 Edge，避免 Selenium Manager 联网下载卡住
    if not _driver_path("CHROMEDRIVER_PATH", "chromedriver.exe") and _driver_path(
        "EDGEDRIVER_PATH", "msedgedriver.exe"
    ):
        log.info("未找到 Chrome 驱动，自动使用 Edge")
        return "edge"
    return "chrome"


def _chrome_options() -> ChromeOptions:
    options = ChromeOptions()
    if _is_headless():
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,900")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    return options


def _edge_options() -> EdgeOptions:
    options = EdgeOptions()
    if _is_headless():
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,900")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    return options


def _firefox_options() -> FirefoxOptions:
    options = FirefoxOptions()
    if _is_headless():
        options.add_argument("-headless")
    return options


def _build_driver():
    browser = _resolve_browser()
    remote_url = os.getenv("SELENIUM_REMOTE_URL")

    if browser == "firefox":
        options = _firefox_options()
    elif browser == "edge":
        options = _edge_options()
    else:
        options = _chrome_options()

    if remote_url:
        log.info("UI 使用远程驱动: %s / %s", remote_url, browser)
        return webdriver.Remote(command_executor=remote_url, options=options)

    log.info("UI 使用本地驱动: %s / headless=%s", browser, _is_headless())
    if browser == "firefox":
        return webdriver.Firefox(options=options)
    if browser == "edge":
        path = _driver_path("EDGEDRIVER_PATH", "msedgedriver.exe")
        return webdriver.Edge(service=EdgeService(path) if path else EdgeService(), options=options)
    path = _driver_path("CHROMEDRIVER_PATH", "chromedriver.exe")
    return webdriver.Chrome(service=ChromeService(path) if path else ChromeService(), options=options)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, "rep_" + report.when, report)


@pytest.fixture
def driver(request):
    instance = _build_driver()
    # 把浏览器写进 Allure 参数：一是报告里能区分，二是让 chrome / firefox 的
    # 同名用例拥有不同 historyId，避免被当作同一用例的重试而互相覆盖状态
    allure.dynamic.parameter("browser", _resolve_browser())
    instance.set_window_size(1440, 900)
    yield instance

    report = getattr(request.node, "rep_call", None)
    if report is not None and report.failed:
        try:
            allure.attach(
                instance.get_screenshot_as_png(),
                name="失败截图",
                attachment_type=allure.attachment_type.PNG,
            )
        except Exception:  # 截图失败不应掩盖真正的断言错误
            log.warning("失败截图采集失败")

    instance.quit()
