"""登录页。"""
from __future__ import annotations

from pages.base_page import BasePage


class LoginPage(BasePage):
    path = "/"

    def login(self, username: str, password: str) -> "LoginPage":
        self.type("login-username", username)
        self.type("login-password", password)
        self.click("login-submit")
        return self

    def error_message(self) -> str:
        return self.text("login-error")

    def wait_error(self, expected: str) -> bool:
        return self.wait_text("login-error", expected)
