"""商品列表页。"""
from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from pages.base_page import BasePage


class ProductsPage(BasePage):
    path = "/products"

    def wait_loaded(self) -> "ProductsPage":
        self.wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid^="product-card-"]'))
        )
        return self

    def card_count(self) -> int:
        return len(self.driver.find_elements(By.CSS_SELECTOR, '[data-testid^="product-card-"]'))

    def stock(self, product_id: int) -> int:
        return int(self.text(f"product-stock-{product_id}"))

    def add_to_cart(self, product_id: int) -> "ProductsPage":
        self.click_no_nav(f"add-to-cart-{product_id}")
        return self

    def wait_added_toast(self) -> bool:
        return self.wait_text("toast", "已加入购物车")
