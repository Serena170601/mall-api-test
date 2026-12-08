"""购物车页。"""
from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from pages.base_page import BasePage


class CartPage(BasePage):
    path = "/cart"

    def wait_loaded(self) -> "CartPage":
        self.wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="cart-list"]'))
        )
        return self

    def item_count(self) -> int:
        return int(self.text("cart-count"))

    def total_amount(self) -> str:
        return self.text("cart-total")

    def row_count(self) -> int:
        return len(self.driver.find_elements(By.CSS_SELECTOR, '[data-testid^="cart-row-"]'))

    def checkout(self) -> "CartPage":
        self.click("checkout-btn")
        return self

    def wait_checkout_success(self) -> bool:
        return self.wait_text("toast", "下单成功")
