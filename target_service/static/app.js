/* mini-mall 前端公共脚本：登录态、请求封装、导航、提示。 */
const TOKEN_KEY = "mall_token";
const USER_KEY = "mall_user";

function getToken() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

function getUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || "null");
  } catch (e) {
    return null;
  }
}

function saveAuth(data) {
  localStorage.setItem(TOKEN_KEY, data.token);
  localStorage.setItem(USER_KEY, JSON.stringify({
    username: data.username,
    userId: data.userId,
    role: data.role,
  }));
}

function logout() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  location.replace("/");
}

function requireLogin() {
  if (!getToken()) {
    location.replace("/");
  }
}

/*
 * 统一请求封装：带上 token，拆开 {code, message, data} 信封。
 * 业务失败（code != 0）按异常抛出，调用方只管 catch。
 */
async function api(path, options) {
  const opts = options || {};
  const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
  const token = getToken();
  if (token) {
    headers.Authorization = "Bearer " + token;
  }

  const resp = await fetch(path, Object.assign({}, opts, { headers }));
  let body = null;
  try {
    body = await resp.json();
  } catch (e) {
    body = null;
  }

  if (resp.status === 401 || (body && (body.code === 4001 || body.code === 4002))) {
    logout();
    throw new Error("登录状态已失效");
  }
  if (!resp.ok) {
    throw new Error((body && body.message) || "请求失败：HTTP " + resp.status);
  }
  if (body && body.code !== 0) {
    throw new Error(body.message || "业务处理失败");
  }
  return body ? body.data : null;
}

function money(value) {
  return "¥" + Number(value).toFixed(2);
}

function toast(message, isError) {
  let el = document.getElementById("toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "toast";
    el.setAttribute("data-testid", "toast");
    document.body.appendChild(el);
  }
  el.textContent = message;
  el.className = "toast show" + (isError ? " error" : "");
  clearTimeout(el.timer);
  el.timer = setTimeout(function () {
    el.className = "toast";
  }, 2600);
}

const NAV_ITEMS = [
  { href: "/products", label: "商品", key: "products" },
  { href: "/cart", label: "购物车", key: "cart" },
  { href: "/orders", label: "我的订单", key: "orders" },
];

function renderNav(active) {
  const user = getUser();
  const links = NAV_ITEMS.map(function (item) {
    const cls = item.key === active ? "active" : "";
    return '<a href="' + item.href + '" data-testid="nav-' + item.key +
      '" class="' + cls + '">' + item.label + "</a>";
  }).join("");

  document.getElementById("nav").innerHTML =
    '<div class="brand">mini-mall</div>' +
    "<nav>" + links + "</nav>" +
    '<div class="who"><span data-testid="nav-user">' +
    (user ? user.username : "") +
    '</span><button type="button" class="link" data-testid="logout" onclick="logout()">退出</button></div>';
}
