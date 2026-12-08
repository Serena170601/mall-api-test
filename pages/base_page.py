"""页面对象基类：显式等待、导航与通用交互。

约定：
- 所有页面元素通过 data-testid 定位，与样式解耦；
- 不用 sleep，等待全部走 WebDriverWait；
- 超时时间可用环境变量 UI_TIMEOUT 覆盖。
"""
from __future__ import annotations

import os
import time

from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class BasePage:
    path = "/"

    def __init__(self, driver, base_url: str):
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.wait = WebDriverWait(driver, self.timeout)

    @property
    def timeout(self) -> float:
        return float(os.getenv("UI_TIMEOUT", "10"))

    # ------------------------------------------------------------------
    # 导航
    # ------------------------------------------------------------------
    def open(self):
        self.driver.get(self.base_url + self.path)
        return self

    def current_url(self) -> str:
        return self.driver.current_url

    # ------------------------------------------------------------------
    # 元素操作
    # ------------------------------------------------------------------
    @staticmethod
    def _selector(testid: str) -> tuple[str, str]:
        return By.CSS_SELECTOR, f'[data-testid="{testid}"]'

    def _retry_stale(self, action, attempts: int = 3):
        """页面局部刷新会让已定位的元素失效，这里做有限次重试。"""
        last_error: Exception | None = None
        for _ in range(attempts):
            try:
                return action()
            except StaleElementReferenceException as exc:
                last_error = exc
                time.sleep(0.2)
        if last_error is not None:
            raise last_error

    def find(self, testid: str):
        return self.wait.until(EC.presence_of_element_located(self._selector(testid)))

    def click(self, testid: str):
        def _click():
            element = self.wait.until(EC.element_to_be_clickable(self._selector(testid)))
            element.click()

        self._retry_stale(_click)
        return self

    def click_no_nav(self, testid: str):
        """点击「不引发页面跳转」的元素，并确认事件真的被触发。

        Selenium 的合成点击依赖元素坐标，在 Chrome + Selenium Grid 下出现过
        点击既没报错也没触发处理函数的情况；这里用计数器识别并退回 DOM click。
        仅适用于点击后不会导航的元素（导航后元素消失，无法再读计数器）。
        """
        selector = f'[data-testid="{testid}"]'
        self.driver.execute_script(
            "var el = document.querySelector(arguments[0]);"
            "if (el) { el.__clicked = 0;"
            "  el.addEventListener('click', function () { el.__clicked++; }); }",
            selector,
        )
        self.click(testid)
        if not self.driver.execute_script(
            "var el = document.querySelector(arguments[0]);"
            "return el ? el.__clicked : null;",
            selector,
        ):
            self.driver.execute_script(
                "var el = document.querySelector(arguments[0]); if (el) el.click();",
                selector,
            )
        return self

    def type(self, testid: str, value: str):
        def _type():
            element = self.find(testid)
            element.clear()
            element.send_keys(value)

        self._retry_stale(_type)
        return self

    def text(self, testid: str) -> str:
        return self._retry_stale(lambda: self.find(testid).text)

    def is_visible(self, testid: str, timeout: float | None = None) -> bool:
        try:
            WebDriverWait(self.driver, timeout or self.timeout).until(
                EC.visibility_of_element_located(self._selector(testid))
            )
            return True
        except TimeoutException:
            return False

    def wait_text(self, testid: str, expected: str, timeout: float | None = None) -> bool:
        def _contains(driver) -> bool:
            elements = driver.find_elements(*self._selector(testid))
            if not elements:
                return False
            try:
                return expected in elements[0].text
            except StaleElementReferenceException:
                return False

        return bool(WebDriverWait(self.driver, timeout or self.timeout).until(_contains))

    def wait_url_contains(self, fragment: str, timeout: float | None = None) -> bool:
        return bool(
            WebDriverWait(self.driver, timeout or self.timeout).until(
                EC.url_contains(fragment)
            )
        )
