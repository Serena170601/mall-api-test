"""购物车页。"""
from __future__ import annotations

from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from pages.base_page import BasePage


class CartPage(BasePage):
    path = "/cart"

    def wait_loaded(self) -> "CartPage":
        self.wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="cart-list"]'))
        )
        # cart-list 只是静态外壳，购物车数据是异步拉取的。必须等件数渲染出来再操作，
        # 否则会在数据到达前点到静态的「创建订单」按钮，被前端
        # `if (!cart.items.length) return` 静默吞掉（Chrome 速度更快，已复现）。
        def _has_items(driver) -> bool:
            try:
                count = driver.find_element(
                    By.CSS_SELECTOR, '[data-testid="cart-count"]'
                ).text
                return int(count or 0) > 0
            except WebDriverException:
                return False

        self.wait.until(_has_items)
        return self

    def item_count(self) -> int:
        return int(self.text("cart-count"))

    def total_amount(self) -> str:
        return self.text("cart-total")

    def row_count(self) -> int:
        return len(self.driver.find_elements(By.CSS_SELECTOR, '[data-testid^="cart-row-"]'))

    def checkout(self) -> "CartPage":
        # 先挂一个点击计数器：Selenium 的合成点击依赖元素坐标，
        # Chrome 下出现过点击没落到按钮上（既不报错也不触发处理函数），
        # 用计数器识别这种情况并退回 DOM click。
        self.driver.execute_script(
            "window.__checkoutClicks = 0;"
            "document.querySelector('[data-testid=\"checkout-btn\"]')"
            ".addEventListener('click', function(){ window.__checkoutClicks++; });"
        )
        self.click("checkout-btn")
        if not self.driver.execute_script("return window.__checkoutClicks"):
            self.driver.execute_script(
                "document.querySelector('[data-testid=\"checkout-btn\"]').click()"
            )
        return self

    def wait_checkout_success(self, timeout: float | None = None) -> bool:
        """下单成功：出现「下单成功」toast，或页面已跳转到订单页（二者任一）。

        toast 只显示约 2.6s，但 800ms 后就会整页跳转，元素随之销毁；
        WebDriverWait 默认 0.5s 轮询有可能正好落在跳转之后（Chrome 已出现过），
        所以把跳转到 /orders 也当成成功信号，避免这种时序竞态导致的偶发失败。
        """

        seen_toasts: list[str] = []

        def _ok(driver) -> bool:
            try:
                if "/orders" in driver.current_url:
                    return True
                elements = driver.find_elements(By.CSS_SELECTOR, '[data-testid="toast"]')
                for element in elements:
                    text = element.text
                    if text and text not in seen_toasts:
                        seen_toasts.append(text)
                    if "下单成功" in text:
                        return True
                return False
            except WebDriverException:
                # 跳转瞬间取 current_url / 元素 text 可能抛异常，视为还没成功，继续轮询
                return False

        try:
            return bool(WebDriverWait(self.driver, timeout or self.timeout).until(_ok))
        except TimeoutException:
            # 采集失败现场：期间出现过的 toast、页面文本、是否真的发出了下单请求
            body, detail = "", {}
            try:
                body = self.driver.find_element(By.TAG_NAME, "body").text[:300]
                detail["orders_requests"] = self.driver.execute_script(
                    "return performance.getEntriesByType('resource')"
                    ".filter(function(r){return r.name.indexOf('/api/orders') >= 0}).length"
                )
                detail["btn_disabled"] = self.driver.find_element(
                    By.CSS_SELECTOR, '[data-testid="checkout-btn"]'
                ).get_attribute("disabled")
                detail["clicks"] = self.driver.execute_script(
                    "return window.__checkoutClicks === undefined ? null : window.__checkoutClicks"
                )
            except WebDriverException:
                pass
            raise AssertionError(
                f"下单未成功：url={self.driver.current_url!r} "
                f"toasts_seen={seen_toasts!r} {detail} body={body!r}"
            ) from None
