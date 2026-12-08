# mall-api-test 项目说明

## 一、项目概述

`mall-api-test` 是一套面向自建电商靶场的**全栈测试工程**，覆盖接口自动化、UI 自动化、性能门禁与 CI 流水线四个层面。

项目起点是一个纯接口自动化工程（pytest + YAML 数据驱动 + AI 辅助生成用例），在此基础上补齐了 UI 端到端测试、JMeter 性能门禁、Docker 容器化与 Selenium Grid、多 job 并行 CI 与 Allure 报告聚合，形成一个可本地执行、可容器编排、可 CI 自动回归的完整测试平台。

| 项 | 说明 |
| --- | --- |
| 仓库 | https://github.com/Serena170601/mall-api-test |
| 被测系统 | `target_service/`，FastAPI 自建靶场，15 个接口 + 4 个前端页面 |
| 用例规模 | 62 条（接口 52 / UI 6 / 性能门禁 4）；CI 中 UI 按两浏览器执行 |
| 当前状态 | 本地三层通过；CI api / ui / perf / report 全部跑通 |

## 二、被测对象

被测系统是自写的 `target_service/app.py`，不依赖外部环境，保证本地与 CI 同一套：

- **15 个 REST 接口**：认证（登录、个人信息）、商品（列表、详情、搜索、分页）、购物车（增删查）、订单（创建、支付、取消、查询）、管理端（订单列表、统计）、健康检查
- **4 个前端页面**：登录、商品列表、购物车、订单，元素统一带 `data-testid`，专为 UI 自动化设计
- **业务语义**：统一信封 `{code, message, data}`；18 个业务错误码（1001 密码错误、2002 库存不足、3001 订单状态不允许支付、4001 未登录、4003 无权限、4029 限流等）
- **可控状态**：数据存内存，重启即复位；`POST /api/_test/reset` 在 `MALL_MOCK_TEST_MODE=1` 时可用，供用例之间重置数据

## 三、项目做了什么

### 1. 接口自动化（52 条）

| 类型 | 数量 | 做法 |
| --- | --- | --- |
| YAML 数据驱动 | 19 | `data/*.yaml`，一条 YAML 即一个用例，人机都可审 |
| 人工 pytest 用例 | 17 | `tests/test_order.py`，覆盖状态机、越权、库存回滚 |
| AI 生成用例 | 15（11 通过 / 4 草稿 skip） | `data/generated/case_drafts.yaml`，仅 `reviewed: true` 执行 |

覆盖方法：等价类、边界值（`page=0`、`size=51`）、错误码逐条验证、鉴权（401 与 403 严格区分）、订单状态机（支付后不可取消）、数据一致性（下单扣库存 / 取消回滚 / 多商品金额汇总）。

并行策略：`-m read` 用 xdist 四进程并行；`-m write` 串行，避免状态互相污染。

### 2. AI 辅助用例生成管道

```
openapi.json → extract_openapi.py → operations.yaml（15 接口）
                                   + business_codes.md（错误码，spec 中缺失）
             → gen_cases.py（LLM）→ 三道闸门 → case_drafts.yaml → 人工审核 → pytest
```

三道闸门：① `path` 白名单拦截编造接口；② 业务断言门槛丢弃"只断言状态码"的假严格用例；③ 人工 `reviewed` 字段控制执行。第三道是唯一不可自动化的——前两道保证用例语法与接口合法，第三道保证期望值正确。

### 3. UI 自动化（6 条）

- Page Object 模式：`pages/base_page.py` + 登录 / 商品 / 购物车 / 订单四个页面对象
- 统一 `data-testid` 定位，`_retry_stale` 包装处理 StaleElementReference
- 链路：登录成功 / 错误密码 / 匿名访问被重定向 / 加购物车 / 结算 / 支付订单
- 每条用例前自动调 `/api/_test/reset`；失败自动截图并挂到 Allure
- 驱动解析优先级：环境变量 > `drivers/` 本地目录 > Selenium Manager 自动匹配

### 4. 性能测试（4 条门禁）

- `perf/mall_mixed.jmx`：7 接口混合场景，用 ThroughputController 控制流量比例 50/10/15/5/10/8/2（合计 100%）
- `tests/perf/conftest.py`：session 级 fixture，一条命令完成"起靶场 → 跑 JMeter → 解析 `statistics.json`"
- 四个门禁：TPS ≥ 5、P95 ≤ 500ms、错误率 ≤ 1%、逐接口指标展示；阈值可用环境变量覆写
- 结论定位明确：单进程 uvicorn 单机 benchmark，不作为容量规划依据

### 5. 容器化与 CI

- `docker/` 三个 Dockerfile：`target`（靶场）、`api-runner`、`ui-runner`；compose 编排并通过 `profile: grid` 附加 Selenium Hub + Chrome/Firefox 节点
- `target` 带 `/health` healthcheck，runner 用 `condition: service_healthy` 等待其就绪
- CI 四 job：`api` 先跑，`ui`（matrix: chrome/firefox）用 `needs: api` 串行在后；`perf` 仅在手动调度或每日定时触发，push/PR 跳过；`report` 用 `needs + if: always()` 汇总
- `perf` job 自装 Java 17 + JMeter 5.6.3 并用 `actions/cache` 缓存，命中后整套 perf 从 14m53s 降到 1m30s
- 三份 `allure-results` 展平合并后一次 `allure generate`，部署到 GitHub Pages；任一 job 失败也能看到其余层的结果

## 四、技术栈

| 层面 | 工具 / 技术 | 用途 |
| --- | --- | --- |
| 测试框架 | pytest 9.2、pytest-xdist 3.8 | 用例组织、标记分层、多进程并行 |
| HTTP 客户端 | requests 2.34 | 接口请求（统一封装 Session、token、超时、重试） |
| 数据驱动 | PyYAML 6.0 | YAML 用例描述，转 `pytest.param` |
| 断言 | jsonschema 4.26、jsonpath-ng 1.16 | 结构断言 + 字段断言 + 组合断言 |
| 报告 | allure-pytest 2.16 + Allure CLI 2.29 | 用例分级、步骤、附件（请求/响应/截图） |
| UI 自动化 | Selenium 4.53 + Page Object | 浏览器端到端测试 |
| 跨浏览器 | Selenium Grid 4（hub + node-chrome/firefox） | 多浏览器矩阵执行 |
| 性能测试 | Apache JMeter 5.6.3（Java 8） | 混合场景压测、HTML dashboard |
| 容器 | Docker / Docker Compose | 靶场与执行器镜像化、服务编排 |
| CI | GitHub Actions | 多 job 并行、矩阵构建、制品上传、Pages 部署 |
| 被测系统 | FastAPI 0.162 + Uvicorn 0.54 + Pydantic 2.14 | 自建靶场（内存态、可重置） |
| 契约与生成 | openapi-spec-validator、LLM API | 接口契约校验、AI 用例草稿生成 |
| 语言 / 环境 | Python 3.12、Windows 11 / Ubuntu runner | 开发与 CI 运行环境 |

## 五、工程结构（核心部分）

```
mall-api-test/
├── config/            配置 + JSON Schema（product/order/login/error）
├── core/              请求封装、三层断言、YAML 加载与执行、日志
├── data/              product/auth/cart YAML + generated/（OpenAPI 抽取、AI 草稿）
├── tests/
│   ├── test_auth|product|cart|order|case_drafts.py
│   ├── ui/            conftest（driver + reset + 截图）+ 6 条链路
│   └── perf/          conftest（JMeter 编排）+ 4 条门禁
├── pages/             BasePage + 4 个页面对象
├── perf/              mall_mixed.jmx + users.csv
├── docker/            3 个 Dockerfile + docker-compose.test.yml
├── target_service/    FastAPI 靶场 + 4 个静态页面
├── tools/             extract_openapi.py + gen_cases.py
├── docs/              方案、契约、AI 管道、失效模式、总结、项目说明
└── .github/workflows/test.yml
```

## 六、成果

### 量化指标

| 指标 | 数值 |
| --- | --- |
| 用例总数 | 62 条（接口 52 / UI 6 / 性能 4）；CI 中 UI 按两浏览器执行，报告内 12 条 |
| 本地执行结果 | 接口 48 通过 + 4 跳过；UI 6 通过；性能门禁 4 通过 |
| CI 执行结果 | api / ui(chrome+firefox) / perf / report 全部通过；perf job 加缓存后 1m30s |
| AI 用例管道产出 | 88 条草稿 → 审核通过 11 条、留草稿 4 条、删除 73 条（淘汰率 83%） |
| 性能基线 | 单接口 ~1340 TPS；混合场景 ~6.7 TPS；P95 < 10ms；错误率 0% |
| 跨浏览器覆盖 | Chrome、Firefox（CI 矩阵） |
| 文档 | 7 份（README、方案、业务契约、AI 管道、失效模式、总结、本说明） |

### 工程能力成果

1. **三层测试统一入口**：一条 `pytest` 命令可按标记切分接口 / UI / 性能，Allure 三份结果可合并成一份报告。
2. **AI 用例闭环可复现**：从 OpenAPI 抽取到草稿生成、三道闸门、人工审核、执行，全链路脚本化，且用 83% 淘汰率给出可复现的质量结论。
3. **性能从 0 到 1**：把"没有性能验证"推进到"每次可量化断言 TPS/P95/错误率"，阈值有依据、结论有边界声明。
4. **环境一致性**：靶场、执行器、浏览器全部容器化，本地与 CI 同一套镜像，避免"我这儿能跑"。
5. **CI 失败可诊断**：报告 job 用 `if: always()`，任意层失败仍能产出其余层结果；失败时上传 SUT 日志，UI 失败带截图。

### 沉淀的方法论

- **薄用例进 YAML，厚用例进 pytest**：单接口参数组合用 YAML，跨接口状态流用代码 + fixture。
- **数量不等于质量**：用例按"每条能回答一个业务风险"的标准取舍，AI 草稿默认 `reviewed: false`，宁缺毋假绿。
- **阈值来自理解而非拍脑袋**：混合场景 TPS 阈值定 5 是因为 ThroughputController 的设计行为，而非压不上去。

## 七、已知边界

- 靶场为内存态，数据不持久，并发竞态场景（如两人同抢最后一件库存）未覆盖。
- 性能结论仅适用于单进程 uvicorn 单机场景，不用于容量规划。
- `perf` job 自动安装 Java 17 + JMeter 5.6.3 并缓存安装目录，本地未装 JMeter 时需自行指定 `JMETER_HOME`。
- 4 条 AI 草稿因依赖预置订单 / 限流计数仍处于 skip，需补 fixture 后转正。
- 开发机 Docker Desktop 在当前网络环境下拉取镜像会崩溃（WSL2 NAT + DNS 解析异常），容器相关验证依赖 CI runner 完成。
- 并发场景、移动端兼容性、探索性测试未覆盖。

## 八、快速开始

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

pytest -m "not ui and not perf" -q     # 接口层，自动拉起靶场
pytest -m ui -q                        # UI 层，默认 headless
pytest -m perf -v                      # 性能门禁，自动跑 JMeter

allure generate allure-results -o allure-report --clean
allure open allure-report
```
