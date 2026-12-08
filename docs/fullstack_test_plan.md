# 全栈测试工程实现方案

> 本文档描述把现有「接口自动化 + AI 用例生成」仓库升级为「接口 / UI / 性能 三层测试 + 容器化 + CI 自动调度」的实施路径。
> 文档先定方案与验收标准，再按里程碑推进；每一步都可独立验证，不追求一次性大改。

---

## 1. 目标与范围

### 1.1 目标

| 维度 | 目标 |
|---|---|
| 覆盖层级 | 接口（已有）→ UI → 性能，三层共用同一个被测系统 |
| 运行方式 | 本地 Python 直跑；容器内一键 `docker compose up` |
| 调度 | GitHub Actions 按触发条件调度三层测试，产物汇总成一份在线报告 |
| 可解释性 | 每层都有明确的验收指标（通过率、跨浏览器、TPS/P95），不只看"跑完了" |

### 1.2 不在范围内

- 不引入微服务架构，不改被测系统业务逻辑（只补前端页面与可配置项）
- 不做真实容量规划（靶场是单进程内存态，性能结论只用于验证脚本与链路）
- 不接第三方云测试平台（BrowserStack / Sauce Labs 等）

---

## 2. 现状盘点

| 项 | 现状 |
|---|---|
| 被测系统 | `target_service/` 自建 FastAPI 靶场，15 个接口，内存态，支持 `/api/_test/reset` |
| 前端 | 已补 4 个页面：`/`、`/products`、`/cart`、`/orders`，元素带 `data-testid` |
| 接口测试 | 52 条用例（48 通过 + 4 条未审核 AI 草稿），三层断言，Allure |
| UI 自动化 | 6 条核心链路，Selenium + PO，Edge / Chrome / Firefox 三浏览器驱动自适应 |
| 性能测试 | JMeter 5.6 混合场景 7 接口 + pytest 门禁（TPS/P95/错误率），已本地跑通 |
| CI | push / PR 跑 api → ui（`needs: api` 串行，chrome + firefox matrix）；perf 仅手动/定时；report job 聚合 Allure |
| 容器化 | 3 个 Dockerfile（target / api-runner / ui-runner）+ compose + Selenium Grid profile |
| 本机环境 | Python 3.12、Chrome 157、Edge 158、Java 8、Docker Desktop 4.99（引擎可起但 pull 崩）、WSL 3.0.5 |

### 2.1 环境约束对方案的影响

1. **Docker Desktop 本机引擎可起但 `docker pull` 崩溃**（WSL2 NAT 网络硬伤，企业内网 DNS + 连接重置）→ 容器化的验证环境只在 GitHub Actions ubuntu runner（云端）进行，本地不阻塞开发。daemon.json 里加 registry-mirrors 会导致 4.99 版本启动崩溃，**不能加**。
2. **项目在 OneDrive 目录下** → 容器 bind mount 会变慢甚至出现文件锁，构建上下文必须显式排除 `.venv`、`allure-results`、`__pycache__`。`.dockerignore` 已写入。
3. **靶场单进程** → 性能测试的定位是"脚本正确 + 链路指标可观测"，不是容量结论，报告里必须写清这一前提。单接口 GET /api/products 在 10 线程下压测可达 ~1300 TPS，可见瓶颈在应用层而非网络。
4. **本机 Chrome 驱动与浏览器版本不匹配，且驱动下载域名不可达** → 本地 UI 用 Edge 驱动（`drivers/msedgedriver.exe`，已 gitignore），CI 用 Chrome / Firefox。
5. **WSL 默认无内存/CPU 限制**（物理 16GB）→ `.wslconfig` 显式设 `memory=4GB processors=2 swapFile=D:\WSL\swap.vhdx`，防止 Docker Desktop 进程 OOM。
6. **企业内网代理 127.0.0.1:7897** → 所有 Python 访问 localhost 的网络调用必须 `proxies={"http": None, "https": None}`，否则会被代理吞掉请求。

---

## 3. 目标架构

```
                        ┌─────────────────────────────┐
                        │  target_service (FastAPI)   │
                        │  API + 4 个前端页面          │
                        └──────────────┬──────────────┘
                                       │ 同一实例 / 同一套初始数据
        ┌──────────────────────────────┼──────────────────────────────┐
        │                              │                              │
┌───────▼────────┐          ┌──────────▼─────────┐          ┌────────▼────────┐
│ 接口测试        │          │ UI 测试             │          │ 性能测试         │
│ pytest+Requests │          │ pytest+Selenium PO  │          │ JMeter 5.6      │
│ 三层断言        │          │ Grid: chrome/firefox│          │ 混合场景+阶梯加压 │
└───────┬────────┘          └──────────┬─────────┘          └────────┬────────┘
        │ allure-results               │ allure-results              │ jtl/html/statistics.json
        └──────────────┬───────────────┘                             │
                       │                                             │
              ┌────────▼─────────┐                        ┌──────────▼─────────┐
              │ Allure 单份报告   │◄── 阈值断言（pytest） ──│ 性能指标读取与门禁   │
              └────────┬─────────┘                        └────────────────────┘
                       │
              ┌────────▼─────────┐
              │ GitHub Pages     │
              └──────────────────┘
```

关键设计：**性能结果通过一个 pytest"门禁用例"读 `statistics.json` 并断言阈值**，这样 TPS/P95 也会以测试结果的形式出现在 Allure 里，而 JMeter 自己的 HTML 报告作为独立产物保留。避免依赖老旧的 Allure-JMeter 转换插件。

---

## 4. 工作流拆分

### W1 · UI 自动化（Selenium + PO）

| 项 | 内容 |
|---|---|
| 交付物 | `pages/`（BasePage + 4 个页面对象）、`tests/ui/`（6 条核心链路）、`ui` marker |
| 关键实现 | Selenium 4 + PO；默认 headless；失败自动截图挂 Allure；定位器统一 `data-testid`；每条用例前调 `/api/_test/reset` 隔离数据 |
| 用例范围 | 登录成功跳转、错误密码提示、未登录访问被重定向、加购后购物车合计、下单后订单列表、订单支付状态流转 |
| 验收 | 本地 `pytest -m ui` 6 条全绿；单条失败时报告里有截图 |
| 依赖 | 已补的前端页面 |
| 风险 | 页面局部刷新导致元素失效 → 已对 StaleElement 做有限重试 |

### W2 · 容器化（Dockerfile + compose）✅ M3 完成

| 项 | 内容 |
|---|---|
| 交付物 | `docker/Dockerfile.target`、`docker/Dockerfile.api-runner`、`docker/Dockerfile.ui-runner`、`docker/docker-compose.test.yml`、`.dockerignore` |
| 实际实现 | 三个独立 Dockerfile（原规划是 target + 一个通用 runner）；Python 镜像用清华 PyPI 源；compose 里 target 带 `healthcheck` 轮询 `/health`，runner 容器用 `condition: service_healthy`；`BASE_URL=http://target:8000`（compose DNS） |
| 验收 | **本机 Docker Desktop 因 WSL2 网络层硬伤无法拉取镜像**，但 CI ubuntu runner 正常。compose 语法已 `docker compose config` 静态校验通过 |
| 风险处理 | Docker Desktop 4.99 的 daemon.json 加 registry-mirrors 会导致引擎启动崩溃，**不能加**；镜像加速通过 compose build-arg `BASE_IMAGE=镜像源` 覆写 |

### W3 · Selenium Grid 跨浏览器 ✅ M4 完成

| 项 | 内容 |
|---|---|
| 交付物 | compose test.yml 中的 `profile: grid` 启用 `selenium/hub:4` + `selenium/node-chrome:4` + `selenium/node-firefox:4` |
| 关键实现 | UI runner 通过 `SELENIUM_REMOTE_URL` 环境变量自动切换到 `webdriver.Remote`；CI 侧 job 里同时起 hub + node（不依赖 compose profile，直接 docker run） |
| 验收 | CI 中同一批 UI 用例在 chrome 与 firefox 两个 node 上各跑一遍（matrix），**本机未实测但 CI 配置已写入** |
| 风险处理 | CI workflow 用 `services:` 起 grid-hub，node 用单独 docker run + HUB_HOST 环境变量，更细粒度控制 node 注册延迟 |

### W4 · 性能测试（JMeter 混合场景）✅ M5 完成

| 项 | 内容 |
|---|---|
| 交付物 | `perf/mall_mixed.jmx`（JMeter 5.6.3 通过 XML 规范校验）、`perf/users.csv`、`perf/.gitignore`、`tests/perf/conftest.py`、`tests/perf/test_perf_gate.py`（4 个 pytest 门禁用例） |
| 实际实现 | **比例调整为 7 接口 50/10/15/5/10/8/2 = 100%**；用 ThroughputController 控制各场景比例（原规划是阶梯加压 Thread Group）；门禁以 pytest 用例承载（原规划是独立 check_thresholds.py），4 个门禁用例通过读 `statistics.json` 断言 TPS/P95/错误率 + 输出接口级指标 |
| 踩过的坑 | ① jmx XML 注释里不能有连续 `--`（XML 规范），导致 XStream StreamException；② hashTree 嵌套层级必须正确（sampler 下的 HeaderManager 和 JSONPostProcessor 是并列兄弟，不能互相嵌套）；③ daemon.json 加 registry-mirrors 导致 Docker Desktop 崩溃 |
| 实际指标（10 线程 60s 混合场景） | 总 TPS ~6.7（ThroughputController 限流）、单接口 GET /api/products 无限流时 ~1340 TPS、P95 < 10ms、错误率 0% |
| 验收 | `pytest -m perf` 4 个门禁用例通过，Allure 报告里可见门禁结果 + 接口级指标附件 |

### W5 · CI 全链路与报告聚合 ✅ M6 完成

| 项 | 内容 |
|---|---|
| 交付物 | 重写后的 `.github/workflows/test.yml`（四 job + 条件依赖 + Allure 聚合 + Pages） |
| 实际实现 | `api` → `ui`（`needs: api` 串行，chrome+firefox matrix）；`perf` 无 `needs`（触发时与 api 并行，仅手动+定时）；`report` job `needs: [api, ui, perf]`，`if: always()` 兜底，下载各层 artifact 后 flatten 合并再 `allure generate`；每个 job 各自上传 `allure-results/{api,ui,perf}/` 子目录 |
| 触发矩阵 | push(main) / PR：api + ui + report，perf 跳过；workflow_dispatch / schedule（每日 UTC 01:00）：四 job 全跑 |
| 与规划的差异 | 原规划 perf 只手动/定时，实际保持；原规划 ui 与 api 无依赖，实际 `needs: api`（保证 api 失败时不再浪费 UI 时长）；原规划用 `peaceiris/actions-gh-pages@v4` 部署，实际保持一致 |
| 验收 | 已在 CI 全绿：push 运行 `api` → `ui`(chrome+firefox) → `report` 全部通过；手动 dispatch 两次验证 `perf`：首次装 Java 17 + JMeter 5.6.3（下载 13m27s，随后 `actions/cache` 写入），第二次缓存命中、`Install JMeter` skipped，perf job 从 14m53s 降到 1m30s，4 条门禁全部通过 |

---

## 5. 目录规划（实际落地）

```
pages/                              # UI 页面对象（M2）
├── __init__.py
├── base_page.py                    # _retry_stale / 显式等待 / 通用断言
├── login_page.py
├── products_page.py
├── cart_page.py
└── orders_page.py

tests/ui/                           # UI 自动化测试（M2）
├── __init__.py
├── conftest.py                     # driver fixture + 自动 reset + 失败截图挂 Allure
└── test_ui_flow.py                 # 6 条核心链路，@pytest.mark.ui

tests/perf/                         # 性能门禁（M5）
├── __init__.py
├── conftest.py                     # jmeter_report fixture：自动起靶场 + 跑 jmeter + 解析 statistics.json
└── test_perf_gate.py               # 4 个门禁用例（TPS / P95 / error_rate / 接口级指标），@pytest.mark.perf

perf/                               # JMeter 脚本（M5）
├── mall_mixed.jmx                  # 7 接口混合场景，ThroughputController 控制比例
├── users.csv                       # 测试账号
├── .gitignore                      # 排除 *.jtl / report/ / jmeter.log

docker/                             # 容器化（M3）
├── Dockerfile.target               # 靶场：python:3.12-slim + 清华 PyPI + uvicorn
├── Dockerfile.api-runner           # 接口测试执行器
├── Dockerfile.ui-runner            # UI 测试执行器
└── docker-compose.test.yml         # target + api-runner + ui-runner + grid profile

.dockerignore                       # 构建上下文瘦身（排除 .venv / allure-results / drivers / perf/report ...）

docs/
└── fullstack_test_plan.md          # 本文档（方案 + 实际落地记录）
```

---

## 6. CI 设计（实际落地）

```
push / PR / workflow_dispatch / schedule
        │
        ├── job: api      pytest -m "not ui and not perf"    → upload allure-results-api
        │
        ├── job: ui (needs: api)
        │     matrix: [chrome, firefox]
        │     services: grid-hub
        │     docker run selenium/node-${browser}             → upload allure-results-ui-${browser}
        │
        └── job: perf     if: dispatch || schedule
                           自动跑 jmeter + pytest -m perf      → upload allure-results-perf

        └── job: report   needs: [api, ui, perf]   if: always()
                          下载全部 artifact → flatten 合并到 allure-results/merged/
                          allure generate → upload artifact → 部署 gh-pages
```

触发矩阵：

| 事件 | api | ui | perf | report |
| --- | --- | --- | --- | --- |
| push → `main` | 跑 | 跑（`needs: api`） | 跳过 | 跑 |
| pull_request | 跑 | 跑（`needs: api`） | 跳过 | 跑 |
| `workflow_dispatch` | 跑 | 跑 | 跑 | 跑 |
| `schedule`（每日 UTC 01:00） | 跑 | 跑 | 跑 | 跑 |

关键设计不变的三条约束（均已实现）：

1. 每个 job 的 `allure-results` 落在各自子目录，汇总时 flatten 合并，避免同名文件互相覆盖；
2. 汇总 job 用 `if: always()`，任一层失败也能看到另外两层的结果；
3. 性能原始 HTML 报告作为独立 artifact 保留（jmeter `-e -o perf/report` 生成），不塞进 Allure。

---

## 7. 关键决策记录

| 编号 | 决策 | 备选 | 理由 |
|---|---|---|---|
| D1 | 给靶场补极简原生前端，而不是测外部站点 | 测公开 demo 站 | 同源、可控、可 reset，三层测试共用一套数据 |
| D2 | PO 用 `data-testid` 定位 | CSS 类名 / XPath 文本 | 与样式解耦，改样式不会批量打挂用例 |
| D3 | Grid 通过环境变量启用 | 强制全部走 Grid | 本地无需 Docker 也能跑 UI |
| D4 | 性能门禁以 pytest 用例承载 | Allure-JMeter 插件 | 插件维护停滞、兼容性风险高；门禁用例还能进 Allure 报告 |
| D5 | 混合场景比例用 ThroughputController | 阶梯加压 Thread Group | ThroughputController 是 JMeter core 自带，实现比多 Thread Group + scheduler 更简洁；比例精确到整数百分比 |
| D6 | 容器化验证环境是 CI，不是本机 | 本机装 Docker Desktop 拉镜像 | 本机 WSL2 NAT + 企业 DNS 硬伤，Docker Desktop 拉任何镜像都会让引擎崩溃；不把环境搭建变成前置阻塞 |
| D7 | daemon.json 不加 registry-mirrors（Docker Desktop 4.99 崩溃） | 镜像加速走 daemon.json | 实测加了后引擎永远起不来；加速走 compose build-arg `BASE_IMAGE=镜像源`，CI runner 能正常拉 |
| D8 | jmx XML 注释不能用连续 `--` | 在 XML 注释里加长分隔线 | XML 规范禁止注释内出现 `--`；踩坑后改成单横线或中文注释 |

---

## 8. 里程碑完成记录

| 里程碑 | 内容 | 状态 | 成果摘要 |
|---|---|---|---|
| M1 | 方案文档（本文） | ✅ | 4 月 11 日启动，完成方案与架构图 |
| M2 | UI 自动化：PO + 6 条用例 | ✅ | 本地 pytest -m ui 全绿；BasePage._retry_stale 处理 StaleElement；失败截图挂 Allure |
| M3 | 容器化：镜像 + compose | ✅ | 3 个 Dockerfile + compose + .dockerignore；本机因 WSL2 网络硬伤无法 build/pull，容器部分由 CI 侧配置承载 |
| M4 | Grid 跨浏览器 | ✅ | CI ui job matrix [chrome, firefox]，services 起 grid-hub + node 容器，两个浏览器均通过 |
| M5 | 性能：混合场景 + 门禁 | ✅ | jmx 7 接口通过 XML 规范校验；4 个 pytest 门禁用例全绿；单接口 ~1340 TPS，混合场景 0% 错误 |
| M6 | CI 全链路 + 报告聚合 | ✅ | `api` → `ui`(matrix) → `report` 全绿；`perf` 仅 dispatch/schedule，手动触发两次验证安装与缓存（14m53s → 1m30s）；报告含 api 38+ / ui 12 / perf 4 |

---

## 9. 质量红线

- 不在用例里写 `sleep`，一律显式等待；
- UI 用例必须可重复执行，数据依赖通过接口准备、通过接口清理；
- 性能测试不伪造指标，跑不出来就如实写瓶颈；
- 任何一层失败都不阻塞另外两层产出报告；
- 文档与代码同步：改行为就改对应的 README / 文档章节。

---

## 10. 风险清单（含实际暴露的问题）

| 风险 | 影响 | 应对 | 状态 |
|---|---|---|---|
| **本机 Docker Desktop 拉任何镜像都让引擎崩溃** | 本地容器化无法验证 | 容器化验证只走 CI；本地用 VM 或换原生 WSL docker-ce 绕过 | 已接受，M3 不阻塞 |
| **Docker Desktop daemon.json 加 registry-mirrors 导致启动崩溃** | 误以为网络加速生效，实际引擎直接挂 | 4.99 版本保持 daemon.json 干净；加速走 compose build-arg | 已踩坑并规避 |
| **jmx XML 注释含连续 `--` 触发 XStream StreamException** | JMeter 无法加载 jmx，以为是元素类型错 | XML 注释去掉 `----------` 分隔线 | 已踩坑并规避 |
| **jmx hashTree 嵌套层级错误（HeaderManager 套 JSONPostProcessor 父子关系）** | 同上，StreamException | 处理器/管理器必须是 sampler 的 hashTree 下并列兄弟 | 已踩坑并规避 |
| OneDrive 目录 + bind mount | 构建慢、文件锁 | `.dockerignore` 排除大目录；容器内 COPY 源码，不 bind mount | 已处理 |
| 靶场单进程性能见顶 | 指标不好看 | 报告写清定位；用 ThroughputController 控制混合场景比例避免过载 | 已处理 |
| UI 用例脆弱 | 偶发失败 | data-testid + 显式等待 + Stale 重试 + 失败截图 | 已处理 |
| **Chrome + Grid 合成点击偶发丢失** | 用例偶发超时，且不抛异常、难以定位 | `click_no_nav`：点击计数 + DOM click 兜底；浏览器写入 Allure 参数避免同名用例互相覆盖 | 已踩坑并修复 |
| CI 时长上升 | 反馈变慢 | perf 仅在定时/手动触发；UI 用例控制在 6 条 | 已处理 |
| **CI 首次下载 JMeter 耗时 13 分钟** | perf job 反馈慢 | `actions/cache` 缓存安装目录，命中后跳过下载（实测 14m53s → 1m30s）；curl 加重试 | 已处理 |
| 16GB 内存机器 WSL2 无限制会 OOM | Docker Desktop 进程挂 | `.wslconfig` 显式 `memory=4GB processors=2 swapFile=D:\WSL\swap.vhdx` | 已配置 |

---

## 附录 A：验收命令（本地 / CI）

```powershell
# ===== 接口 =====
.\.venv\Scripts\python.exe -m pytest -m "not ui and not perf" --tb=short -q

# ===== UI =====
.\.venv\Scripts\python.exe -m pytest -m ui --tb=short -q
# 可选：指定浏览器
$env:UI_BROWSER = "edge"; .\.venv\Scripts\python.exe -m pytest -m ui -q

# ===== 性能 =====
# 方式 1：JMeter 直接跑（会生成 HTML 报告 + jtl）
& "c:\Users\86186\OneDrive\桌面\Work\mall\.tools\apache-jmeter-5.6.3\bin\jmeter.bat" `
  -n -t perf/mall_mixed.jmx `
  -Jthreads=10 -Jramp_up=15 -Jduration=60 `
  -l perf/results.jtl -e -o perf/report

# 方式 2：pytest 门禁（会自动起靶场 + 跑 jmeter + 断言阈值）
.\.venv\Scripts\python.exe -m pytest -m perf -v --tb=short

# ===== 容器化（仅 CI 或装了 Docker 的机器）=====
# 静态校验 compose 语法
docker compose -f docker/docker-compose.test.yml config

# 构建 + 跑接口测试
docker compose -f docker/docker-compose.test.yml build --build-arg BASE_IMAGE=docker.1ms.run/library/python:3.12-slim
docker compose -f docker/docker-compose.test.yml up --build --abort-on-container-exit api-runner

# + Grid 跑 UI（需要 WSL2 正常拉取 selenium/hub 镜像）
docker compose -f docker/docker-compose.test.yml --profile grid up -d
docker compose -f docker/docker-compose.test.yml run ui-runner

# ===== Allure 报告 =====
& "c:\Users\86186\OneDrive\桌面\Work\mall\.tools\allure-2.29.0\bin\allure.bat" `
  generate allure-results -o allure-report --clean
allure open allure-report
```

## 附录 B：本机踩坑速查

| 现象 | 根因 | 处理 |
|---|---|---|
| `docker pull` 任何镜像立即崩溃引擎 | WSL2 NAT 网络层硬伤，企业内网 DNS + 连接重置 | 不处理，CI 验证；或换原生 WSL + docker-ce |
| `docker` 显示 Client/Server 但 Server 很快消失 | WSL 被 OOM 杀掉 distro | `.wslconfig` 限制 memory=4GB processors=2 |
| `JMeter StreamException` | jmx XML 注释里有连续 `--` 或 hashTree 嵌套错 | 去掉 `----------` 分隔线；sampler 下处理器是并列兄弟 |
| `wsl.exe` 路径不对 | System32 占位符混淆 | 用 `& "C:\Program Files\WSL\wsl.exe"` 全路径 |
| Python localhost 请求 Connection Reset | 走了系统代理 127.0.0.1:7897 | `requests.get(..., proxies={"http": None, "https": None})` |
