"""订单列表页。"""
from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from pages.base_page import BasePage


class OrdersPage(BasePage):
    path = "/orders"

    def wait_loaded(self) -> "OrdersPage":
        self.wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="order-list"]'))
        )
        return self

    def row_count(self) -> int:
        return len(self.driver.find_elements(By.CSS_SELECTOR, '[data-testid^="order-row-"]'))

    def first_order_id(self) -> str:
        def _read() -> str:
            row = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid^="order-row-"]'))
            )
            return row.get_attribute("data-testid").replace("order-row-", "")

        return self._retry_stale(_read)

    def status(self, order_id: str) -> str:
        return self.text(f"order-status-{order_id}")

    def pay(self, order_id: str) -> "OrdersPage":
        self.click(f"pay-btn-{order_id}")
        return self

    def cancel(self, order_id: str) -> "OrdersPage":
        self.click(f"cancel-btn-{order_id}")
        return self

    def wait_status(self, order_id: str, expected: str, timeout: float | None = None) -> bool:
        return self.wait_text(f"order-status-{order_id}", expected, timeout)
