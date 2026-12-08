# mall-api-test 项目总结

> 项目周期：2026-11 · 仓库：`mall/mall-api-test` · 状态：M1-M6 全部完成，本地三层全绿

## 一、项目定位

从一个纯接口自动化测试项目（pytest + FastAPI 自建靶场），升级为**全栈测试工程**，覆盖四条工作流：

| 工作流 | 内容 | 状态 |
| --- | --- | --- |
| 接口自动化 | YAML 数据驱动 + AI 辅助生成 + 状态机人工用例 | ✅ 原有，增强 |
| UI 自动化 | Selenium Page Object + data-testid 定位 | ✅ 新增 |
| 性能测试 | JMeter 混合场景 + pytest 门禁断言 | ✅ 新增 |
| 容器化与 CI | 3 个 Dockerfile + compose + Grid + 四 job 流水线 | ✅ 新增（已推送，push 已验证 api 通过、perf 按配置跳过） |

## 二、最终数字

- **用例总数 62 条**：接口 52（48 通过 + 4 条 AI 草稿 skip）+ UI 6 + 性能门禁 4。CI 中 UI 按 chrome/firefox 矩阵各跑一遍，报告内为 12 条实例
- **AI 用例管道**：88 条草稿 → 三道闸门 + 人工审核 → 11 条入回归、4 条留草稿、73 条删除（淘汰率 83%）
- **性能基线**：纯 GET `/api/products` ~1340 TPS；7 接口混合场景 ~6.7 TPS（ThroughputController 限流属设计预期）；P95 < 10ms；错误率 0%
- **CI 状态**：api / ui(chrome+firefox) / perf / report 全部跑通；perf job 加缓存后 1m30s
- **文档 7 份**：README、project_overview、summary（本文）、fullstack_test_plan、business_codes、case_generation、draft_failure_modes

## 三、三层测试体系

```
pytest
├── 接口层（52 条）
│   ├── data/*.yaml          19 条薄用例：product 9 / auth 7 / cart 3，YAML 驱动
│   ├── tests/test_order.py  17 条厚用例：状态机、越权、库存回滚，fixture 预置+清理
│   └── tests/test_case_drafts.py 15 条 AI 用例，仅 reviewed:true 执行
│   并行策略：read 类 xdist 4 进程并行，write 类串行
│
├── UI 层（6 条）
│   ├── pages/               BasePage + login/products/cart/orders，_retry_stale 处理 StaleElement
│   └── tests/ui/            登录成功/错误密码/匿名重定向/加购/结算/支付
│   每条用例前调 /api/_test/reset 重置数据；失败自动截图挂 Allure
│
└── 性能层（4 条门禁）
    ├── perf/mall_mixed.jmx  7 接口混合，比例 50/10/15/5/10/8/2
    └── tests/perf/          session fixture 跑一次 JMeter，4 用例共享 statistics.json
    门禁：TPS≥5 · P95≤500ms · 错误率≤1%（环境变量可覆写）
```

设计原则：**薄用例进 YAML，厚用例进 pytest**——前者人或机器都能审，后者处理跨接口状态流。

## 四、AI 用例生成管道（项目最大亮点）

```
openapi.json → extract_openapi.py → operations.yaml(15 接口)
                                    ＋ business_codes.md(错误码，spec 里没有)
             → gen_cases.py(LLM) → 三道闸门 → case_drafts.yaml → 人工审核 → pytest
```

三道闸门：① path 白名单拦截编造接口；② 业务断言门槛拦截"只断言状态码"（修复过 `code: null` 绕过漏洞）；③ 人工 `reviewed` 字段控制执行——唯一不可自动化的一道。

8 类失效模式已归档（虚构账号、臆造信封字段、凭空假设鉴权、依赖预置状态、边界值靠猜、schema 错配、绕过闸门、破坏性操作），每条附实测证据，是下一轮审核的检查清单。

**结论：AI 产出只能当候选，不能当结论。** 83% 淘汰率是当前 prompt 与 spec 质量下的真实水平。

## 五、容器化与 CI

- `docker/` 三个 Dockerfile：target（靶场）/ api-runner / ui-runner，compose 编排 + `profile: grid`（hub + node-chrome + node-firefox），target 带 `/health` healthcheck，runner 用 `condition: service_healthy` 等待
- CI 四 job：`api` → `ui`(`needs: api`，matrix: chrome/firefox，services 起 Grid) → `report`(`needs: [api, ui, perf]` + `if: always()`，flatten 合并三份 allure-results，一次 generate 部署 gh-pages)；`perf` 无 `needs`，仅 `workflow_dispatch` / 每日 `schedule` 触发，push/PR 跳过
- `perf` job 自己装 Java 17 + JMeter 5.6.3，并用 `actions/cache` 缓存安装目录：首次 14m53s，命中后 1m30s
- 任一层失败也能看到另外两层的结果

## 六、关键教训（11 条踩坑精华）

1. **xdist 服务生命周期**：服务只能由主进程在 `pytest_configure` 启动，worker 等 health check
2. **JSON 不支持注释**，YAML 可以——别搞混
3. **改 Schema type 要同步删约束字段**（`minimum` 对 string 无效）
4. **pip 必加清华镜像**，默认源 TLS 中断
5. **JMeter jmx XML 注释禁 `--`**（`----------` 分隔线直接 StreamException）
6. **jmx hashTree 里 HeaderManager 与 JSONPostProcessor 必须是兄弟节点**
7. **Docker Desktop 4.99 daemon.json 禁加 registry-mirrors**（引擎永远起不来）
8. **WSL 默认不限内存会 OOM 崩 Docker**，`.wslconfig` 限 4GB；加速走 `--build-arg BASE_IMAGE`
9. **WSL 用全路径** `"C:\Program Files\WSL\wsl.exe"`，System32 是占位符
10. **本机驱动下载不动就手动放 `drivers/`**（gitignore），CI 走 Selenium Manager
11. **Chrome + Grid 下合成点击会偶发丢失**：不报错、不触发处理函数；用点击计数 + DOM click 兜底（`click_no_nav`），并给用例加 `browser` 参数避免两个浏览器结果互相覆盖

环境硬约束：本机 Docker 拉镜像必崩（WSL2 NAT + DNS 解析异常），容器验证只走 CI；所有 localhost 请求须 `proxies={"http": None, "https": None}` 绕过本地代理。

## 七、遗留事项

| 事项 | 说明 |
| --- | --- |
| perf 触发方式 | 只在 `workflow_dispatch` 或每日 `schedule` 触发，push/PR 一律跳过 |
| perf 环境依赖 | CI 已缓存 JMeter，命中后无需下载；本地需 `JMETER_HOME` 指向本机安装目录 |
| 本机 Docker 不可用 | compose/Grid 仅静态校验过语法，端到端依赖 CI runner |
| 4 条 AI 草稿未审 | 依赖预置订单/限流计数，需人工补 fixture 后转正 |
| 性能结论边界 | 单进程 uvicorn 单机 benchmark，非容量规划依据 |

## 八、速查命令

```powershell
pytest -m "not ui and not perf" -q        # 接口层，自动拉起靶场
pytest -m ui -q                           # UI 层
pytest -m perf -v                         # 性能门禁，自动跑 JMeter
allure generate allure-results -o allure-report --clean && allure open allure-report
```
