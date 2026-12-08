# mall-api-test

全栈三层测试工程：**Python + Requests + Pytest + YAML 数据驱动 + jsonschema/jsonpath 三层断言 + Selenium PO + JMeter 混合场景 + Allure + GitHub Actions 并行流水线**。

仓库内置一个自建的轻量被测系统 `target_service/`（mini-mall），clone 下来即可跑通完整链路，不依赖 Docker。

![api-test](https://github.com/Serena170601/mall-api-test/actions/workflows/test.yml/badge.svg)

- 在线报告（GitHub Pages）：https://serena170601.github.io/mall-api-test/
- 用例规模：**62 条**（接口 52 = 48 通过 + 4 条待审核 AI 草稿；UI 6 条；性能门禁 4 条）。CI 中 UI 按 chrome / firefox 矩阵各跑一遍，报告内为 12 条实例。

## 快速开始

```powershell
# ===== 安装 =====
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# ===== 三层测试 =====
# 接口（52 条，自动拉起靶场）
pytest -m "not ui and not perf" --tb=short -q
pytest -m read -n 4                   # 查询类 4 进程并行
pytest -m write                       # 写接口串行

# UI（6 条，默认 headless + Edge）
pytest -m ui --tb=short -q

# 性能（4 个门禁，自动跑 JMeter + 断言阈值）
pytest -m perf -v --tb=short

# ===== Allure 报告 =====
allure generate allure-results -o allure-report --clean
allure open allure-report
```

Windows 安装 Allure CLI（GitHub Release 下载常失败，走 Maven 镜像）：

```powershell
$dir = "D:\tools"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
Invoke-WebRequest -Uri "https://maven.aliyun.com/repository/public/io/qameta/allure/allure-commandline/2.29.0/allure-commandline-2.29.0.zip" -OutFile "$dir\allure.zip"
Expand-Archive "$dir\allure.zip" -DestinationPath $dir
$env:Path += ";$dir\allure-2.29.0\bin"
allure --version
```

## 目录结构

```
.
├── config/
│   ├── config.yaml            # base_url / 超时 / 重试 / 测试账号，CI 用 BASE_URL 覆盖
│   └── schemas/               # jsonschema：product / order / login / error ...
├── core/
│   ├── request_client.py      # 请求封装：Session、token、超时、重试、日志、Allure 附件
│   ├── assertion.py           # 三层断言 + 组合断言
│   ├── case_loader.py         # YAML -> pytest.param
│   ├── case_runner.py         # YAML 用例执行器
│   ├── config.py              # 配置加载（YAML + 环境变量 BASE_URL 覆盖）
│   └── logger.py
├── data/
│   ├── product.yaml           # 查询类用例（纯读，可并行）
│   ├── auth.yaml              # 认证类用例（写限流计数，串行）
│   └── generated/             # OpenAPI 抽取结果 / AI 生成的用例草稿
├── tests/
│   ├── test_auth.py           # YAML 驱动 + 登录限流 429
│   ├── test_product.py        # YAML 驱动
│   ├── test_order.py          # 下单、越权、状态机、库存回滚、数据准备与清理
│   ├── test_case_drafts.py    # 只执行人工审核通过的 AI 用例
│   ├── ui/
│   │   ├── conftest.py        # driver fixture + 自动 reset + 失败截图挂 Allure
│   │   └── test_ui_flow.py    # 6 条核心链路，@pytest.mark.ui
│   └── perf/
│       ├── conftest.py        # jmeter_report fixture：自动跑 JMeter + 解析 statistics.json
│       └── test_perf_gate.py  # 4 个门禁用例，@pytest.mark.perf
├── pages/                     # UI 页面对象（BasePage + 4 页，_retry_stale 处理 StaleElement）
├── drivers/                   # 本地浏览器驱动（已 gitignore）
├── perf/                      # JMeter 脚本（7 接口混合场景 + ThroughputController）
│   ├── mall_mixed.jmx         # 主测试计划，JMeter 5.6.3 通过 XML 规范校验
│   ├── users.csv              # 测试账号
│   └── .gitignore             # 排除 *.jtl / report/ / jmeter.log
├── docker/                    # 容器化
│   ├── Dockerfile.target      # 靶场：python:3.12-slim + 清华 PyPI + uvicorn host 0.0.0.0
│   ├── Dockerfile.api-runner  # 接口测试执行器，CMD pytest -m "not ui and not perf"
│   ├── Dockerfile.ui-runner   # UI 测试执行器，默认 SELENIUM_REMOTE_URL=http://grid-hub:4444/wd/hub
│   └── docker-compose.test.yml# target + api-runner + ui-runner + profile: grid（selenium/hub + node-chrome + node-firefox）
├── .dockerignore              # 构建上下文瘦身（排除 .venv / allure-results / drivers / perf/report ...）
├── target_service/            # 自建被测系统（FastAPI），CI 与本地同一套
│   ├── app.py                 # 15 个接口 + 4 个前端页面路由
│   └── static/                # 极简前端页面（login/products/cart/orders），data-testid 定位
├── tools/
│   ├── extract_openapi.py     # OpenAPI -> operations.yaml
│   └── gen_cases.py           # operations.yaml -> LLM -> case_drafts.yaml
├── docs/                      # 文档（见上方“文档导航”）
│   ├── project_overview.md    # 项目说明：内容 / 技术栈 / 成果
│   ├── summary.md             # 项目总结：数字 / 遗留 / 速查
│   ├── fullstack_test_plan.md # 全栈方案 + 实际落地记录
│   ├── business_codes.md      # 业务错误码契约（AI 生成上下文）
│   ├── case_generation.md     # AI 用例管道一页纸
│   ├── draft_failure_modes.md # AI 草稿的 8 类失效模式
│   └── openapi.json           # 接口契约原文
└── .github/workflows/test.yml # CI：api → ui(串行) + perf(条件) → report 聚合 Allure → Pages
```

## 文档导航

| 文档 | 内容 | 适合谁 |
| --- | --- | --- |
| [README.md](README.md) | 操作手册：安装、三层命令、目录、CI、踩坑 | 第一次接触项目的人 |
| [docs/project_overview.md](docs/project_overview.md) | 项目说明：做了什么、技术栈、成果 | 汇报 / 评审 / 面试 |
| [docs/summary.md](docs/summary.md) | 项目总结：最终数字、遗留事项、速查 | 快速了解全局 |
| [docs/fullstack_test_plan.md](docs/fullstack_test_plan.md) | 方案与实施记录：架构、里程碑、决策、风险、验收 | 想知道"为什么这么设计"的人 |
| [docs/business_codes.md](docs/business_codes.md) | 业务错误码契约，同时是 AI 生成用例的输入上下文 | 写断言 / 调 prompt |
| [docs/case_generation.md](docs/case_generation.md) | AI 用例管道：数据流、三道闸门、量化结果 | 想复现 AI 生成流程的人 |
| [docs/draft_failure_modes.md](docs/draft_failure_modes.md) | 88 条 AI 草稿的 8 类失效模式与审核结论 | 审核 AI 草稿时对照 |
| [docs/openapi.json](docs/openapi.json) | FastAPI 导出的接口契约原文 | `extract_openapi.py` 的输入 |

## 设计决策

**1. 请求封装层：不让用例里出现重复劳动**
用例里只会写 `resp = clients["user"].get("/api/orders")`，不会有：
- URL 拼接（统一 `base_url`）
- headers 里塞 token（Session 上挂一次）
- 超时时间散落各处（config 里集中配）
- 重试（只对 GET 的 502/503/504 开，**写接口重试会掩盖幂等缺陷**——比如重试一次下单就重复扣库存）
- 日志（每一步自动打，Allure 附件自动落盘，失败时直接打开报告看请求/响应，不用翻控制台）

**2. 三层断言：把"假绿"干掉**
这个靶场故意设计成：**业务失败也是 HTTP 200 + code!=0**（比如密码错了返回 HTTP 200 + `{"code":1001,"message":"用户名或密码错误"}`）。
- 只断 `status_code==200` → 会把业务失败当成通过（假绿）
- 只断字段值 → 字段新增/删除/类型变了发现不了（比如后端把 `stock` 从 `integer` 改成 `string`，只断值会漏）
- 所以固定顺序：HTTP 状态码（传输层）→ JSON Schema（结构层）→ jsonpath 业务字段（业务层）

**3. YAML 数据驱动：新增接口用例只改 YAML，不动 Python**
`data/*.yaml` 里每条就是一个用例，结构是 `method / path / auth / params / json / expected`。比如要加一个"支付后订单状态变成 PAID"的用例，写完 YAML 就能跑，`tests/test_order.py` 不需要改一行。
好处：测试同学和开发同学都能看懂 YAML，Review 成本低；出 bug 时 YAML 就是复现步骤。

**4. 为什么先生成中间 YAML 而不是让 AI 直接写 .py**
YAML 是人和机器都能审的格式：AI 输出的用例草稿先写成 YAML，然后**人工逐条审核**（删掉"只断状态码"的废用例、删掉"让 AI 重复下单 100 次"的危险用例），最后 `reviewed: true` 才会被 pytest 执行。直接让 AI 写 `.py`，审查成本太高，而且很难统一约束断言。

## AI 辅助用例生成

```bash
# 方式一：项目根目录 .env（已 gitignore），只填 key 即可
#   LLM_API_KEY=sk-xxx
#   LLM_BASE_URL=https://api.deepseek.com/v1
#   LLM_MODEL=deepseek-chat
# 方式二：临时环境变量，优先级高于 .env
set LLM_API_KEY=sk-xxx

python tools/extract_openapi.py                 # 抓 /openapi.json -> operations.yaml
python tools/gen_cases.py --dry-run             # 先看 prompt，不花钱
python tools/gen_cases.py                       # 生成 case_drafts.yaml（全部 reviewed: false）
```

产物默认全部 `reviewed: false`，`tests/test_case_drafts.py` 会把这些草稿显示为 skip；人工逐条审核后把 `reviewed` 改成 `true` 才会真正执行。

脚本内置三道闸门：编造 `path` 的草稿直接丢弃、只断言状态码的草稿直接丢弃、`schema` 不在白名单时置空并标记待审。

本轮实测结果与流程说明见 [docs/case_generation.md](docs/case_generation.md)，生成的 8 类失效模式见 [docs/draft_failure_modes.md](docs/draft_failure_modes.md)。

## UI 自动化

页面对象在 `pages/`，用例在 `tests/ui/`，定位统一使用 `data-testid`，每条用例执行前会调用 `/api/_test/reset` 重置数据。失败自动截图挂 Allure。

```powershell
# 本地 headless（默认）
pytest -m ui

# 有头浏览器观察
$env:UI_HEADLESS = "0"; pytest -m ui

# 走 Selenium Grid（compose --profile grid up 后）
$env:SELENIUM_REMOTE_URL = "http://localhost:4444/wd/hub"
$env:UI_BROWSER = "chrome"          # 或 firefox
pytest -m ui
```

| 环境变量 | 作用 |
| --- | --- |
| `UI_BROWSER` | `chrome` / `edge` / `firefox` |
| `UI_HEADLESS` | `0` 打开有头浏览器 |
| `UI_BASE_URL` | 浏览器访问被测系统的地址，默认取 `config.base_url`；CI 里容器访问 runner 需填网关 IP |
| `SELENIUM_REMOTE_URL` | 设置后走 Selenium Grid（`webdriver.Remote`） |
| `CHROMEDRIVER_PATH` / `EDGEDRIVER_PATH` | 显式指定本地驱动 |

驱动解析优先级：环境变量 > `drivers/` 本地目录（已 gitignore）> Selenium Manager 自动匹配。CI 环境（GitHub Actions ubuntu）用 Selenium Manager 自动下载。

## Docker 容器化

三个独立 Dockerfile，compose 编排三个核心服务 + 可选 Selenium Grid profile。

```powershell
# 仅 CI 推荐：本机 Docker Desktop 在某些网络环境下拉镜像会让引擎崩溃
docker compose -f docker/docker-compose.test.yml build \
    --build-arg BASE_IMAGE=docker.1ms.run/library/python:3.12-slim

# 跑接口测试（target 健康后 api-runner 自动启动）
docker compose -f docker/docker-compose.test.yml up --build --abort-on-container-exit api-runner

# + Grid 跑 UI（先起 hub + 两个 node，再跑 ui-runner）
docker compose -f docker/docker-compose.test.yml --profile grid up -d
docker compose -f docker/docker-compose.test.yml up --build --abort-on-container-exit ui-runner
```

compose 关键设计：
- `target` 带 `healthcheck` 轮询 `/health`，runner 用 `depends_on: condition: service_healthy` 等它
- runner 的 `BASE_URL=http://target:8000`（compose 内部 DNS）
- ui-runner 默认 `SELENIUM_REMOTE_URL=http://grid-hub:4444/wd/hub`
- `.dockerignore` 排除 `.venv`、`allure-results`、`drivers/`、`perf/report/`、`*.pyc`、`.env`

镜像加速：CI 里用 `--build-arg BASE_IMAGE=镜像源前缀` 覆写 python:3.12-slim，**不要**在 daemon.json 里加 registry-mirrors（Docker Desktop 4.99 会崩溃）。

## JMeter 性能测试

混合场景 7 接口，ThroughputController 控制比例（50/10/15/5/10/8/2 = 100%）。

```powershell
# 手动跑 JMeter（会生成 HTML dashboard + jtl）
$jmeter = "c:\Users\86186\OneDrive\桌面\Work\mall\.tools\apache-jmeter-5.6.3\bin\jmeter.bat"
& $jmeter -n -t perf/mall_mixed.jmx `
  -Jthreads=10 -Jramp_up=15 -Jduration=60 `
  -l perf/results.jtl -e -o perf/report

# 或直接跑 pytest 门禁（conftest 自动起靶场 + 跑 jmeter + 解析 statistics.json）
pytest -m perf -v --tb=short
```

`pytest -m perf` 会跑 4 个门禁用例，读 JMeter 输出的 `statistics.json` 断言：

| 门禁 | 阈值 | 实际值（10 线程 60s） |
|---|---|---|
| 总 TPS | > 5 | ~6.7（ThroughputController 限流） |
| P95 响应时间 | < 500ms | < 10ms |
| 错误率 | < 1.0% | 0% |
| 接口级指标 | 信息展示，不断言 | 7 个接口独立 TPS/P95/错误率 |

阈值可以通过环境变量覆写：`PERF_TPS_MIN` / `PERF_P95_MAX` / `PERF_ERR_MAX`。

⚠️ **注意**：这是单进程 uvicorn 的单机 benchmark，瓶颈在 Python 应用层而非网络。纯 GET /api/products 在无限流时 ~1340 TPS。报告里必须写明"非容量规划结论"。

## CI 流水线

重写后的 `.github/workflows/test.yml` 四 job 结构。

触发矩阵：

| 事件 | api | ui | perf | report |
| --- | --- | --- | --- | --- |
| push → `main` | 跑 | 跑（`needs: api`） | 跳过 | 跑 |
| pull_request | 跑 | 跑（`needs: api`） | 跳过 | 跑 |
| `workflow_dispatch`（手动） | 跑 | 跑 | **跑** | 跑 |
| `schedule`（每日 UTC 01:00 = 北京 09:00） | 跑 | 跑 | **跑** | 跑 |

```
push(main) / PR / dispatch / schedule
        │
        ├── job: api           pytest -m "not ui and not perf"   → allure-results-api
        │     │
        │     └── job: ui      needs: api   matrix: [chrome, firefox]
        │                      services: grid-hub + docker run selenium/node-*
        │                      pytest -m ui                       → allure-results-ui-{browser}
        │
        ├── job: perf          if: dispatch || schedule
        │                      自动跑 jmeter + pytest -m perf     → allure-results-perf
        │
        └── job: report        needs: [api, ui, perf]   if: always()
                               下载全部 artifact → flatten 合并
                               allure generate → 上传 artifact → 部署 gh-pages
```

关键设计：
- `api` 先跑，`ui` 用 `needs: api` **串行**在后（api 失败则 ui 直接跳过）；`perf` 没有 `needs`，被触发时与 api 并行
- `perf` 只在手动 `workflow_dispatch` 或每日 `schedule` 触发，push / PR 一律跳过，避免每次提交都压靶场
- `concurrency.cancel-in-progress`：同一分支重复触发时取消旧运行，节省额度
- 每个 job 的 `alluredir` 落在子目录（`allure-results/{api,ui,perf}/`），汇总 job flatten 合并后一次 `allure generate`
- report job 用 `if: always()`，**任一层失败或跳过也能看到其余层结果**
- UI job 用 `strategy.matrix: [chrome, firefox]`，同一批用例跨浏览器各跑一遍

本地 Docker 拉镜像崩溃的问题**不影响 CI**——GitHub Actions ubuntu runner 拉 `python:3.12-slim` 和 `selenium/*` 走 GitHub Container Registry 直达。

## 已知边界

- 被测系统为自建靶场，数据存内存，重启即复位；`/api/_test/reset` 仅在 `MALL_MOCK_TEST_MODE=1` 时可用。
- 写接口用例必须串行（`-m write`），并行只在查询类用例上开启。
- AI 生成的用例无法自证"重复支付 / 并发 / 过期 token"等需要预置状态的场景，这部分由 `tests/test_order.py` 中的人工用例兜底。
- 性能测试结论仅适用于单进程 uvicorn 单机场景，不是容量规划依据。纯 `GET /api/products` 无限流 ~1340 TPS。
- 本机 Docker Desktop 拉镜像会让引擎崩溃（WSL2 NAT + 企业 DNS 硬伤），Docker 验证只走 CI。
- CI 仓库已推送，push 会触发 api → ui → report 三 job；`perf` 需手动 dispatch 或等每日定时才跑。
- `perf` job 已在 CI 跑通：自动装 Java 17 + JMeter 5.6.3，并用 `actions/cache` 缓存安装目录；命中后跳过 83MB 下载（首次 13m27s → 命中 1m30s），4 条门禁通过。

## 踩坑记录

**坑 1：xdist 下被测服务生命周期**
服务启动逻辑一开始放在 session fixture 里，一跑 `pytest -n 4`，4 个 worker 进程各自启动一个服务抢端口，还互相把对方的服务杀掉，报 ConnectionRefused。
**解决**：服务只由主进程（非 worker）在 `pytest_configure` 里统一启动，worker 只等 health check 通过。`conftest.py` 里的 `PYTEST_XDIST_WORKER` 判断就是为这个坑加的。

**坑 2：JSON 不支持注释**
改 `config/schemas/product.json` 时顺手加了一行 `# 故意改成 string`，`json.loads` 直接抛 JSONDecodeError。JSON 标准没有注释特性，`//` 和 `#` 都不行。
**教训**：YAML 可以加注释，JSON 不行。

**坑 3：Schema 里改 type 后约束字段不匹配**
把 `stock` 的 `type` 从 `integer` 改成 `string` 时，保留了 `"minimum": 0`，jsonschema 直接报错（`minimum` 只对数值类型有效）。
**教训**：改类型要同步清掉依赖旧类型的约束字段。

**坑 4：pip 默认源连接被 TLS 中断**
默认 `pip install` 反复 `Connection interrupted`，换成清华镜像才装完。
**教训**：`-i https://pypi.tuna.tsinghua.edu.cn/simple` 在国内基本是必加。

**坑 5：JMeter jmx XML 注释里不能有连续 `--`**
在 jmx 里写了 `----------` 装饰分隔线，JMeter 报 `XStream StreamException` 却没指明行号。XML 规范禁止注释内出现 `--`。
**教训**：XML 注释不能加装饰性分隔线。

**坑 6：JMeter jmx 的 hashTree 嵌套层级**
sampler 下的 `HeaderManager` 和 `JSONPostProcessor` 必须是**并列兄弟**（同一个 hashTree 的子节点），不能互相嵌套。另外 `scheduler` 是 `<boolProp>` 不是 `<intProp>`，`LoopController.loops="-1"` 要配合 `continue_forever=true`。

**坑 7：Docker Desktop 4.99 daemon.json 加 registry-mirrors 会崩溃**
实测加上后引擎永远起不来。**不能加**。镜像加速改用 compose 的 `--build-arg BASE_IMAGE=镜像源/python:3.12-slim` 覆写基础镜像。

**坑 8：Docker Engine 拉镜像就崩（WSL2 OOM）**
`docker desktop start` 后 Client/Server 都正常，一执行 `docker pull` 引擎就消失。根因是 WSL 默认不限制内存（物理 16GB），大流量传输时 OOM 杀掉 WSL。
**解决**：`C:\Users\86186\.wslconfig` 显式限制 `memory=4GB`、`processors=2`、`swapFile=D:\WSL\swap.vhdx`。彻底恢复还要 `wsl --shutdown` 再重启 Docker。

**坑 9：WSL 有两个 wsl.exe**
`C:\Windows\System32\wsl.exe` 是占位符，跑 `--version` 显示乱码；真版本在 `C:\Program Files\WSL\wsl.exe`（3.0.5）。
**教训**：所有 WSL 调用都用全路径 `& "C:\Program Files\WSL\wsl.exe"`。

**坑 10：本机 Chrome 驱动下载不到**
Selenium Manager 下载 chromedriver 时 DNS 连接重置，本机 Chrome 157 又没有对应驱动。
**解决**：手动下载 `drivers/msedgedriver.exe`（已 gitignore），用 Edge 158 跑本地用例；CI 的 ubuntu runner 走 Selenium Manager 自动匹配。

**坑 11：Chrome + Selenium Grid 下合成点击偶发丢失**
现象：`element.click()` 不报错，但页面毫无反应——不弹 toast、不发请求、按钮也没置灰。加日志后确认 `performance` 里 `POST /api/orders` 数量为 0，说明点击根本没触发处理函数。
**根因**：Selenium 的合成点击按元素坐标派发，Chrome 无头节点偶发没把事件交给目标元素，且不会抛 `ElementClickInterceptedException`。
**解决**：`BasePage.click_no_nav()` —— 点击前给元素挂 `__clicked` 计数器，点击后读计数；为 0 时用 `element.click()`（DOM click）兜底。加购、结算、支付三处都改用该方法。
**另外两个连带的坑**：① 两个浏览器的同名用例会被 Allure 当成「同一用例的重试」互相覆盖，需给 `driver` fixture 加 `allure.dynamic.parameter("browser", ...)`；② 购物车页数据是异步拉的，`wait_loaded` 只等静态外壳会在数据到达前点到按钮，被前端 `if (!cart.items.length) return` 静默吞掉，要等 `cart-count > 0`。

