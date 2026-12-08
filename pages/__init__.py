"""页面对象层：每个页面一个类，用例只调方法、不写定位器。"""
from pages.base_page import BasePage
from pages.cart_page import CartPage
from pages.login_page import LoginPage
from pages.orders_page import OrdersPage
from pages.products_page import ProductsPage

__all__ = ["BasePage", "LoginPage", "ProductsPage", "CartPage", "OrdersPage"]
