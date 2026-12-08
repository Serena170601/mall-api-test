"""UI 核心链路用例：登录、鉴权跳转、加购、下单、支付。"""
from __future__ import annotations

import allure
import pytest

from pages.cart_page import CartPage
from pages.login_page import LoginPage
from pages.orders_page import OrdersPage
from pages.products_page import ProductsPage

pytestmark = pytest.mark.ui

FEATURE = "UI 核心链路"


def _open(url: str, driver) -> LoginPage:
    return LoginPage(driver, url).open()


@allure.feature(FEATURE)
@allure.story("登录")
@allure.title("正确账号登录后进入商品列表")
def test_login_success_enters_products(driver, ui_base_url):
    login = _open(ui_base_url, driver)
    login.login("alice", "alice123")

    assert login.wait_url_contains("/products")
    products = ProductsPage(driver, ui_base_url).wait_loaded()
    assert products.card_count() >= 1


@allure.feature(FEATURE)
@allure.story("登录")
@allure.title("密码错误时留在登录页并提示业务错误")
def test_login_wrong_password_shows_error(driver, ui_base_url):
    login = _open(ui_base_url, driver)
    login.login("alice", "wrong-password")

    assert login.wait_error("用户名或密码错误")
    assert "/products" not in login.current_url()


@allure.feature(FEATURE)
@allure.story("鉴权")
@allure.title("未登录直接访问商品页会被重定向回登录页")
def test_anonymous_redirected_to_login(driver, ui_base_url):
    driver.get(ui_base_url + "/products")

    login = LoginPage(driver, ui_base_url)
    assert login.is_visible("login-submit")
    assert "/products" not in driver.current_url


@allure.feature(FEATURE)
@allure.story("购物车")
@allure.title("加入购物车后数量与合计正确")
def test_add_to_cart_updates_total(driver, ui_base_url):
    login = _open(ui_base_url, driver)
    login.login("bob", "bob123")
    assert login.wait_url_contains("/products")

    products = ProductsPage(driver, ui_base_url).wait_loaded()
    products.add_to_cart(1)
    assert products.wait_added_toast()

    cart = CartPage(driver, ui_base_url).open().wait_loaded()
    assert cart.item_count() >= 1
    assert cart.row_count() >= 1
    assert "999.00" in cart.total_amount()


@allure.feature(FEATURE)
@allure.story("下单")
@allure.title("购物车结算后订单出现在订单列表且状态为待支付")
def test_checkout_creates_order(driver, ui_base_url):
    login = _open(ui_base_url, driver)
    login.login("bob", "bob123")
    assert login.wait_url_contains("/products")

    products = ProductsPage(driver, ui_base_url).wait_loaded()
    products.add_to_cart(2)

    cart = CartPage(driver, ui_base_url).open().wait_loaded()
    cart.checkout()
    assert cart.wait_checkout_success()

    orders = OrdersPage(driver, ui_base_url)
    orders.wait_url_contains("/orders", timeout=15)
    orders.wait_loaded()
    assert orders.row_count() >= 1
    order_id = orders.first_order_id()
    assert orders.status(order_id) == "待支付"


@allure.feature(FEATURE)
@allure.story("订单状态机")
@allure.title("待支付订单支付后状态变为已支付")
def test_pay_order_changes_status(driver, ui_base_url):
    login = _open(ui_base_url, driver)
    login.login("carol", "carol123")
    assert login.wait_url_contains("/products")

    products = ProductsPage(driver, ui_base_url).wait_loaded()
    products.add_to_cart(1)

    cart = CartPage(driver, ui_base_url).open().wait_loaded()
    cart.checkout()
    assert cart.wait_checkout_success()

    orders = OrdersPage(driver, ui_base_url)
    orders.wait_url_contains("/orders", timeout=15)
    orders.wait_loaded()
    order_id = orders.first_order_id()
    assert orders.status(order_id) == "待支付"

    orders.pay(order_id)
    assert orders.wait_status(order_id, "已支付")
