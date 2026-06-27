# Implementation Plan — Impact-Aware PR Review Agent

> 基于 `project-design-doc.md` 的 backlog（A/B/D 三条工程线，C 仅展开 C1，C2 推迟到下一轮）拆解而成。拆解前已对照代码核实关键事实：
> - `app/main.generate_review_report()` 当前**完全没有调用** `impact/llm_reviewer.review_entity`，`ReviewReport.review_comments` 永远是空列表——这意味着 A 线第一个任务必须是"把 LLM reviewer 接进主流程"，而不是默认它已经接好了。
> - `impact/evidence_builder.py` 里 legacy 证据的 `severity="medium", confidence=0.5` 是硬编码常量；真正的"legacy vs 非 legacy 双轨计分"逻辑发生在 `risk_scorer._score_entity_evidence` 内部的 if/else 分支。D1 任务必须同时改这两个文件才算把债还干净。

---

## 1. 任务总表

### Module: `app/main.py`（管道入口）

| 字段 | 内容 |
|---|---|
| task_id | T-01 |
| title | 把 LLM Reviewer 接入主分析流程 |
| module | app/main.py（管道入口，对应设计文档 §3.1 数据流图最后一段） |
| description | 在 `generate_review_report()` 里，对 `risk_results` 中非 low 风险的 entity 调用 `impact.llm_reviewer.review_entity(...)`，把结果汇总进 `ReviewReport.review_comments`。新增 CLI 开关 `--enable-llm-review`（默认 False，避免无意中触发外部 API 调用/计费）。client 暂时用一个最小的占位实现（例如永远走 fallback 路径的 `NullReviewerClient`），真实 DeepSeek client 由 T-03 单独提供，二者通过 `ReviewerClient` Protocol 解耦 |
| inputs | `impact.llm_reviewer.review_entity(entity, evidence_items, risk_result, client, max_retries=1, repo_root=None, known_call_graph_names=None) -> ReviewComment`（§3.2 已有签名，不改）；`schema.ReviewComment`、`report.report_schema.ReviewReport.review_comments` 字段（已存在，不改） |
| outputs | `generate_review_report()` 返回的 `ReviewReport.review_comments` 从恒为空变为按风险等级真实填充；新增 CLI flag，不改变默认行为（flag 默认关闭时行为与现状完全一致） |
| acceptance | 新增 `tests/test_main.py`：①`--enable-llm-review` 关闭时 `review_comments == []`（行为不变回归）；②开启且用 fake client 时，high/medium 风险 entity 产生 `source="llm"` 或重试失败后的 `source="fallback"` 评论，low 风险 entity 产生 `source="skipped_low_risk"` 评论，且数量与 `risk_results` 一一对应 |
| depends_on | 无 |
| size | M |
| risk_flag | 否（纯新增调用路径，默认关闭，不影响现有 benchmark） |

### Module: `app/config.py`（运行时配置）

| 字段 | 内容 |
|---|---|
| task_id | T-02 |
| title | 扩展 AppConfig：DeepSeek 连接参数 + 外部代码分享开关 |
| module | app/config.py |
| description | 在 `AppConfig` dataclass 里新增 `deepseek_api_key: str \| None`、`deepseek_base_url: str`（带默认值）、`allow_external_code_sharing: bool = False`。API key 从环境变量 `DEEPSEEK_API_KEY` 读取，不写进代码或默认值 |
| inputs | 现有 `AppConfig`/`DEFAULT_CONFIG`（§2.2 安全节提到的"是否把代码发外部 API"开关在此落地） |
| outputs | `AppConfig` 新增三个字段；`DEFAULT_CONFIG` 实例化时从环境变量读取 key，未设置时为 `None` 且不报错（报错时机推迟到真正调用 DeepSeek client 时） |
| acceptance | 新增 `tests/test_config.py`：①未设置环境变量时 `DEFAULT_CONFIG.deepseek_api_key is None`；②设置 `DEEPSEEK_API_KEY` 环境变量后重新构造 `AppConfig()` 能读到对应值；③`allow_external_code_sharing` 默认 `False` |
| depends_on | 无 |
| size | S |
| risk_flag | 否，但是**单写者文件**——T-03、T-04 都要读这次新增的字段，必须等本任务落地后才能开始（见下方 Wave 划分），不能与它们并行 |

### Module: 新增 `impact/deepseek_client.py`（LLM Reviewer 边界扩展）

| 字段 | 内容 |
|---|---|
| task_id | T-03 |
| title | 实现 DeepSeekReviewerClient |
| module | impact/llm_reviewer.py 的 `ReviewerClient` Protocol 边界（新文件，不改 llm_reviewer.py 本身） |
| description | 新建 `impact/deepseek_client.py`，实现 `class DeepSeekReviewerClient` 满足 `ReviewerClient` Protocol：把 `messages: list, tools: list[dict]` 翻译成 DeepSeek 的 tool-calling 请求格式，发 HTTP 请求，把响应解析回 `ReviewerResponse(tool_name, tool_input)`。需要引入 HTTP 客户端依赖（如 `httpx`），需在 `pyproject.toml` 加依赖 |
| inputs | `impact.llm_reviewer.ReviewerClient`（Protocol，签名：`async def complete(self, messages: list, *, tools: list[dict]) -> ReviewerResponse`）；`impact.llm_reviewer.ReviewerResponse(tool_name: str, tool_input: dict)`；T-02 提供的 `AppConfig.deepseek_api_key/deepseek_base_url` |
| outputs | 新类 `DeepSeekReviewerClient`，对外只暴露 `async complete(...)`，不改变 Protocol 本身 |
| acceptance | 新增 `tests/test_deepseek_client.py`：用 `unittest.mock` patch 掉 HTTP 调用，验证①请求体里 tools 正确转换成 DeepSeek 期望的 schema；②工具调用类响应正确解析成 `ReviewerResponse(tool_name=..., tool_input=...)`；③纯文本响应（无工具调用）按约定方式处理（参考 `llm_reviewer._complete` 里对 dict/旧式响应的兼容逻辑）。**不发真实网络请求** |
| depends_on | T-02 |
| size | M |
| risk_flag | 否 |

### Module: `impact/deep_dive_tools.py`

| 字段 | 内容 |
|---|---|
| task_id | T-04 |
| title | 在代码片段工具里落地"外部分享"开关 |
| module | impact/deep_dive_tools.py |
| description | `execute_get_code_snippet` 增加 `allow_external_sharing: bool` 参数（默认从 `AppConfig` 读取），为 `False` 时直接返回 `{"error": "外部代码分享未开启，已拒绝"}`，不读文件内容。`llm_reviewer._execute_tool` 调用处传入该配置值 |
| inputs | T-02 的 `AppConfig.allow_external_code_sharing`；现有签名 `execute_get_code_snippet(file_path: str, start_line: int, end_line: int, repo_root: Path) -> dict`（本任务是扩展签名，见 outputs） |
| outputs | `execute_get_code_snippet` 签名变为 `execute_get_code_snippet(file_path, start_line, end_line, repo_root, allow_external_sharing: bool = False) -> dict`；调用方（`impact/llm_reviewer.py::_execute_tool`）需同步更新传参 |
| acceptance | 扩展 `tests/test_deep_dive_tools.py`：①`allow_external_sharing=False` 时返回拒绝错误且不读文件；②`=True` 时行为与现状一致（不破坏既有路径越权测试）。同步检查 `tests/test_llm_reviewer_deep_dive.py` 中调用 `_execute_tool` 的用例仍通过（需要顺带传参，不算新功能，是签名变更的必然回归） |
| depends_on | T-02 |
| size | S |
| risk_flag | 否，但**签名变更**需要同步检查所有调用点（仅 `llm_reviewer.py` 一处），属于"小但要细心"的任务 |

### Module: `impact/llm_reviewer.py` + 真实模型（验证类任务）

| 字段 | 内容 |
|---|---|
| task_id | T-05 |
| title | 用真实 DeepSeek 模型验证 prompt 有效性 |
| module | impact/llm_reviewer.py（不改代码，做验证） |
| description | 新建 `scripts/manual_llm_smoke.py`：取 benchmark 5 个 case 里的非 low-risk entity，用 `DeepSeekReviewerClient` 跑一遍 `review_entity`，记录每次结果的 `source`（llm/fallback）、是否触发过 `evidence_refs` 校验失败重试、deep-dive 工具被调用的次数，汇总写入 `benchmark/results/llm_smoke_report.md` |
| inputs | T-01（流程已接入）、T-03（真实 client 已实现） |
| outputs | 一份**记录真实运行数据**的报告文件，包含：样本数、`evidence_refs` 违规率、平均 deep-dive 调用轮次、`source=fallback` 占比 |
| acceptance | **不是 pytest 断言**——验收标准是"脚本可重复运行 + `llm_smoke_report.md` 里有非占位的真实数字"。需要真实 `DEEPSEEK_API_KEY`，**不接入 CI**（消耗真实 token，结果非确定性） |
| depends_on | T-01, T-03 |
| size | M |
| risk_flag | **是**——依赖真实外部 API、结果不确定、有真实费用，不能当成常规自动化任务对待，执行时需要人工盯着跑一次并解读结果，不要批量重跑 |

### Module: `report/markdown_renderer.py` + `report/report_schema.py`

| 字段 | 内容 |
|---|---|
| task_id | T-06 |
| title | 报告中展示 LLM 评论来源分布 |
| module | report/markdown_renderer.py |
| description | 在渲染报告时新增一个小节，统计 `report.review_comments` 里 `source` 字段（`llm`/`fallback`/`skipped_low_risk`）的分布计数，附加到 Markdown 输出末尾 |
| inputs | `schema.ReviewComment.source: Literal["llm", "fallback", "skipped_low_risk"]`（已存在）；`report.report_schema.ReviewReport.review_comments: list[ReviewComment]`（已存在） |
| outputs | `render_markdown_report(report)` 输出新增一段统计文字，不改变已有章节结构和现有测试断言依赖的文本片段 |
| acceptance | 扩展 `tests/test_markdown_renderer.py`：手工构造一个带 3 条不同 `source` 的 `review_comments` 的 `ReviewReport`，断言渲染结果包含 `llm: 1`/`fallback: 1`/`skipped_low_risk: 1`（或等价计数文本） |
| depends_on | 无（可直接用手工构造的 `ReviewReport`验证，不需要等 T-01 把真实流程接通） |
| size | S |
| risk_flag | 否 |

### Module: 新增 `scripts/perf_probe.py`（性能验证）

| 字段 | 内容 |
|---|---|
| task_id | T-07 |
| title | 在真实中型仓库上实测分析耗时 |
| module | impact/call_graph_builder.py + impact/reference_finder.py（只读，不改代码） |
| description | 新建 `scripts/perf_probe.py`：指向一个本地 checkout 的中型开源 Python 仓库（如 `requests` 或 `flask` 源码，需要用户提供路径或脚本自行 clone 到 scratch 目录），计时 `call_graph_builder.build_call_graph(repo_root)` 和对若干个 entity 调用 `reference_finder.find_references` 的真实耗时，输出到 `benchmark/results/perf_probe_report.md`，替换设计文档里"千文件仓库约 10s"的推算值 |
| inputs | 现有 `build_call_graph(repo_root: Path) -> list[CallGraphEdge]`、`find_references(entity, repo_root) -> list[Reference]`（均不改） |
| outputs | 一份带真实耗时数字的报告（仓库文件数、耗时、是否符合设计文档推算） |
| acceptance | **不是 pytest 断言**——脚本可重复运行 + 报告里有具体仓库名/文件数/耗时数字。这份数据是 T-09（是否做缓存）的决策输入，不是功能验收 |
| depends_on | 无 |
| size | M |
| risk_flag | 是——结果将决定是否启动 T-09/T-10/T-11，**完成后需要人工查看数字再决定是否继续**，不要自动接着做缓存 |

### Module: 新增 `.github/workflows/`（CI）

| 字段 | 内容 |
|---|---|
| task_id | T-08 |
| title | 把 pytest + benchmark 接入 CI gate |
| module | 仓库根目录 `.github/workflows/ci.yml`（新文件） |
| description | 新建 GitHub Actions workflow：在 push/PR 上跑 `pip install -e ".[dev]"` → `pytest` → `python -m benchmark.run_benchmark`，benchmark summary 出现非 allowed 的 failed case 时让 job 失败（读取 `benchmark/results/latest.json` 的 `summary.failed - summary.allowed_failures > 0` 作为失败条件） |
| inputs | 现有 `pytest`（`pyproject.toml` 已配置 `testpaths=["tests"]`）、`benchmark/run_benchmark.py::run_benchmark()` 写出的 `latest.json` 结构（`{"cases": [...], "summary": {"total", "passed", "failed", "allowed_failures"}}`，不改） |
| outputs | `.github/workflows/ci.yml`；如果失败条件判断需要，新增一个小脚本 `scripts/check_benchmark_gate.py` 读取 `latest.json` 并以 exit code 反映通过/失败 |
| acceptance | 本地手动按 workflow 里的步骤顺序跑一遍，确认全部命令 exit code 为 0；workflow 文件本身用 `actionlint` 或 GitHub 的 workflow 语法检查（如可用）确认无语法错误。真正验证"CI 真的会跑"需要推送到远程触发一次 Actions 运行，确认 run 状态为绿色 |
| depends_on | 无 |
| size | S |
| risk_flag | 否 |

### Module: 新增 `impact/ast_cache.py`（共享缓存层）

| 字段 | 内容 |
|---|---|
| task_id | T-09 |
| title | 实现仓库级 AST 解析缓存 |
| module | 新文件，被 call_graph_builder/reference_finder 共用 |
| description | 新建 `impact/ast_cache.py`，提供 `get_parsed_module(path: Path) -> ast.Module \| None`：以文件内容哈希（或 mtime+size）为 key 缓存已解析的 `ast.Module`，文件变化时自动失效重新解析，文件不存在/语法错误时返回 `None`（与现有 `_parse_source` 行为一致） |
| inputs | 无外部契约依赖，是一个全新的纯函数式缓存模块 |
| outputs | `impact.ast_cache.get_parsed_module(path: Path) -> ast.Module \| None`——这是 T-10/T-11 要消费的新接口，本任务落地后即冻结 |
| acceptance | 新增 `tests/test_ast_cache.py`：①同一文件连续两次调用，第二次命中缓存（可用 spy/计数包裹 `ast.parse` 验证只调用一次）；②修改文件内容后再次调用，缓存失效并重新解析；③语法错误文件返回 `None` 且不抛异常 |
| depends_on | 无强制依赖，但**只有在 T-07 的实测数据显示确有必要时才启动**（人工决策 gate，见 Wave 划分说明） |
| size | M |
| risk_flag | 否（独立新模块，未接入任何现有调用点前不影响任何现有行为） |

### Module: `impact/call_graph_builder.py`（缓存接入）

| 字段 | 内容 |
|---|---|
| task_id | T-10 |
| title | call_graph_builder 接入 AST 缓存 |
| module | impact/call_graph_builder.py |
| description | 把 `_collect_definitions` 里直接调用 `_read_source` + `_parse_source` 的部分替换为调用 `impact.ast_cache.get_parsed_module(path)` |
| inputs | T-09 提供的 `get_parsed_module(path: Path) -> ast.Module \| None` |
| outputs | `call_graph_builder.py` 内部实现变化，`build_call_graph`/`find_call_graph_for_entity` 对外签名和行为不变 |
| acceptance | 既有 `tests/test_call_graph.py` 全部保持通过（行为不变是硬性要求）；新增一个用例：连续两次调用 `build_call_graph(同一 repo_root)`，用 spy 验证底层解析只发生一次（缓存命中），证明真的接上了缓存而不是摆设 |
| depends_on | T-09 |
| size | S |
| risk_flag | 与 T-12 **共享同一文件**（`call_graph_builder.py`），不可并行，见第 3 节"假并行"说明 |

### Module: `impact/reference_finder.py`（缓存接入）

| 字段 | 内容 |
|---|---|
| task_id | T-11 |
| title | reference_finder 接入 AST 缓存 |
| module | impact/reference_finder.py |
| description | 把 `find_references` 里直接调用 `_read_source` + `_parse_source` 的部分替换为调用 `impact.ast_cache.get_parsed_module(path)` |
| inputs | T-09 提供的 `get_parsed_module(path: Path) -> ast.Module \| None` |
| outputs | `reference_finder.py` 内部实现变化，`find_references`/`find_references_async` 对外签名和行为不变 |
| acceptance | 既有 `tests/test_reference_finder.py` 全部保持通过；新增缓存命中验证用例（同 T-10 的验证方式） |
| depends_on | T-09 |
| size | S |
| risk_flag | 否（与 T-10 不共享文件，可并行） |

### Module: `impact/call_graph_builder.py`（精度增强）

| 字段 | 内容 |
|---|---|
| task_id | T-12 |
| title | 支持 `import X` + `X.func()` 形式的调用消解 |
| module | impact/call_graph_builder.py |
| description | 当前 `_extract_from_imports` 只解析 `from X import Y` 绑定；裸 `import X`（含 `as alias`）后通过 `X.func()` 调用目前会落入 `_extract_callee_name` 的"未解析属性调用"分支（`confidence=0.5`，不区分文件）。本任务扩展 `_extract_from_imports`（或新增 `_extract_module_imports`）记录 `alias -> module_file_path` 映射，并在 `_extract_callee_name`/`_resolve_callee` 里识别"调用对象是某个裸 import 别名"的情况，按绑定文件精确解析（`confidence=1.0`），而不是退化成模糊匹配 |
| inputs | `_resolve_callee(callee_name, is_unresolved_attribute, imported_target, by_name, by_simple_name) -> tuple[str \| None, float]`（现有签名，本任务在其内部逻辑增加一个判断分支，不改对外签名） |
| outputs | `call_graph_builder` 对外签名不变；内部对裸 `import X; X.func()` 场景的解析精度提升，`confidence` 从 0.5（或歧义的 0.7）提升为 1.0（精确匹配时） |
| acceptance | 新增 `tests/test_call_graph.py` 用例：fixture 里一个文件写 `import utils` 后调用 `utils.helper()`，断言生成的 `CallGraphEdge.callee_file` 精确指向 `utils.py` 且 `confidence == 1.0`；同时确认现有 `from X import Y` 与 `self.` 相关用例（含 benchmark case 005）不受影响 |
| depends_on | T-10（必须在缓存接入版本之上修改，且二者共享同一文件，技术上必须排队，不是逻辑依赖） |
| size | M |
| risk_flag | 是——精度提升可能改变某些 benchmark fixture 里现有调用边的 `confidence` 值，落地后必须重跑 5 个 benchmark case 确认没有意外改变 `expected_direct_callers`/`expected_direct_callees` 断言；如有变化需要更新对应 `expected.json`（视为本任务验收的一部分，不能不管） |

### Module: `impact/risk_scorer.py` + `impact/evidence_builder.py`（技术债务）

| 字段 | 内容 |
|---|---|
| task_id | T-13 |
| title | 统一 legacy / 非 legacy 双轨计分公式 |
| module | impact/risk_scorer.py、impact/evidence_builder.py |
| description | 当前 `evidence_builder.build_evidence` 给 legacy 证据写死 `severity="medium", confidence=0.5`，而 `risk_scorer._score_entity_evidence` 对 legacy 证据走专门的"引用文件数×10（上限40）+缺测试20分"公式，对其他来源走 `SEVERITY_WEIGHTS[severity]×confidence` 公式，两条路径并存。本任务：①让 `evidence_builder` 按真实引用数/缺测试情况算出有意义的 `severity`/`confidence`（而不是写死常量）；②让 `risk_scorer` 删除 legacy 专属分支，所有来源统一走 `SEVERITY_WEIGHTS[severity] × confidence` 公式 |
| inputs | 现有 `Evidence(severity, confidence, ...)` 字段（不改 dataclass 结构，只改 legacy 证据如何赋值）；`SEVERITY_WEIGHTS = {"high": 50, "medium": 25, "low": 10}`（可能需要按新公式重新校准权重，本任务范围内可调整这个常量表的数值，但要在任务描述里写清楚新权重怎么定的） |
| outputs | `evidence_builder.build_evidence` 产出的 legacy `Evidence.severity`/`confidence` 不再是常量；`risk_scorer.score_entities` 计分逻辑单一化，不再区分 `evidence.source == "legacy"` |
| acceptance | 更新 `tests/test_risk_scorer.py`：原有测试用例的预期分数按新公式重新计算并更新断言（这是**对既有断言的刻意修改**，不是新增断言，需要在 PR 描述里写清楚每个 case 分数为什么变了）；`python -m benchmark.run_benchmark` 必须仍然 5/5 通过——如果新公式导致某个 case 的 `expected_risk_level` 改变，必须同步更新对应 `benchmark/cases/*/expected.json` 并在任务说明里解释为什么这次的等级变化是合理的（不能为了让测试通过而随意调权重) |
| depends_on | 无技术依赖，但按优先级排在所有功能性任务（A/B/C）之后执行 |
| size | L |
| risk_flag | **是，最高风险**——直接改动 benchmark 锚定的核心计分逻辑，必须独占一个 wave，不与任何同时改动 `benchmark/cases/*/expected.json` 或 `risk_scorer.py`/`evidence_builder.py` 的任务并行 |

### Module: `impact/router.py`（架构改进）

| 字段 | 内容 |
|---|---|
| task_id | T-14 |
| title | Router 收集器从硬编码 if-else 改成注册式 |
| module | impact/router.py |
| description | 把当前 4 个硬编码的 `_route_xxx` 函数调用（`route_collectors` 函数体里逐个调用）改造成一个收集器注册表（如 `list[CollectorSpec]`，每个 spec 包含名字 + 判定函数），`route_collectors` 遍历注册表生成 `RouterDecision`，新增收集器只需要注册一条 spec，不需要修改 `route_collectors` 函数体本身 |
| inputs | `route_collectors(changed_files: list[ChangedFile]) -> RouterDecision`（**对外签名和返回的 `CollectorRoute` 列表内容必须完全不变**，这是本任务最核心的约束） |
| outputs | `impact/router.py` 内部结构改变（新增注册表/装饰器或显式 list），对外行为 0 改变 |
| acceptance | 既有 `tests/test_router.py` 全部不改断言、全部通过（行为零回归是硬性验收标准）；`python -m benchmark.run_benchmark` 5/5 通过；新增一个测试：注册一个第 5 个 demo 收集器后，验证不需要修改 `route_collectors` 函数体即可生效（证明注册机制真的解耦了扩展点），测试结束后移除这个 demo 收集器或放在测试专属的临时注册表里，不污染生产配置 |
| depends_on | 无技术依赖，按优先级排在 T-13 之后执行（同属 D 线技术债务，先处理风险更高的 T-13，让 benchmark 基线先稳定下来再做这个） |
| size | M |
| risk_flag | 否（不改外部契约，且排在 T-13 之后执行可以避免同时有两个任务在改动会影响 benchmark 断言的代码） |

---

## 2. Mermaid DAG

```mermaid
graph TD
    T01["T-01 接入LLM到主流程<br/>(app/main.py)"]
    T02["T-02 扩展AppConfig<br/>(app/config.py)"]
    T03["T-03 DeepSeekClient<br/>(impact/deepseek_client.py)"]
    T04["T-04 外部分享开关<br/>(impact/deep_dive_tools.py)"]
    T05["T-05 真实模型验证<br/>(scripts/manual_llm_smoke.py)"]
    T06["T-06 报告LLM来源分布<br/>(report/markdown_renderer.py)"]
    T07["T-07 真实仓库性能探测<br/>(scripts/perf_probe.py)"]
    T08["T-08 CI接入benchmark<br/>(.github/workflows/ci.yml)"]
    T09["T-09 AST解析缓存<br/>(impact/ast_cache.py)"]
    T10["T-10 call_graph接入缓存<br/>(impact/call_graph_builder.py)"]
    T11["T-11 reference_finder接入缓存<br/>(impact/reference_finder.py)"]
    T12["T-12 裸import调用消解<br/>(impact/call_graph_builder.py)"]
    T13["T-13 统一双轨计分公式<br/>(risk_scorer.py + evidence_builder.py)"]
    T14["T-14 Router注册式重构<br/>(impact/router.py)"]

    GATE1{{"人工Gate：看T-07数据<br/>决定是否启动T-09/10/11"}}

    T02 --> T03
    T02 --> T04
    T01 --> T05
    T03 --> T05
    T07 --> GATE1
    GATE1 --> T09
    T09 --> T10
    T09 --> T11
    T10 -. 同文件排队 .-> T12
    T13 -. 优先级排序，非技术依赖 .-> T14
```

---

## 3. 并行批次分组

| Wave | 任务 | 并行数 / 建议 worktree 数 | 说明 |
|---|---|---|---|
| **Wave 1** | T-01, T-02, T-06, T-07, T-08 | 5 | 互不依赖、不共享文件，可直接开 5 个独立 worktree 同时跑。T-07 的输出是后续 Gate 的输入,不要忽略它的结果 |
| **Gate**（人工，非任务） | 查看 T-07 的 `perf_probe_report.md` | — | 决定 T-09/T-10/T-11 这一组缓存工作是否值得做；如果真实仓库测出来耗时远低于预期（比如几百毫秒级），可以直接跳过 Wave 2 后半段，把 T-09/10/11 整体降级为 backlog 待办而不强行执行 |
| **Wave 2** | T-03, T-04, T-09 | 3 | T-03/T-04 依赖 T-02（必须等 Wave 1 的 T-02 落地，AppConfig 字段冻结后才能开始）；T-09 依赖 Gate 决策通过。三者互不共享文件，可并行 |
| **Wave 3** | T-05, T-10, T-11 | 3 | T-05 依赖 T-01+T-03 都已落地；T-10/T-11 依赖 T-09。三者分别落在 `scripts/`、`call_graph_builder.py`、`reference_finder.py`，互不冲突 |
| **Wave 4** | T-12 | 1（独占） | 必须等 T-10 落地后才能改 `call_graph_builder.py`（同文件排队，非逻辑依赖）。本 wave 不安排第二个任务，避免任何人同时改同一个文件 |
| **Wave 5** | T-13 | 1（独占，高风险） | 改动 benchmark 基线锚定的核心计分逻辑，必须独占一个 wave，前后不与任何接触 `risk_scorer.py`/`evidence_builder.py`/`benchmark/cases/*/expected.json` 的任务重叠 |
| **Wave 6** | T-14 | 1 | 按优先级排在 D 线最后；技术上不强制依赖 T-13，但安排在其后执行以确保 benchmark 基线先稳定 |

C2（多跳调用链传播）按约定**不在本轮拆解**，作为 backlog 条目保留，留给下一轮 implementation-plan。

---

## 4. 接口冻结清单

**Wave 1 冻结**：
- `schema.py` / `report/report_schema.py` 里所有 dataclass/Pydantic 模型字段（`ChangedEntity`、`Evidence`、`CollectorRoute`、`ReviewComment`、`RiskResult`、`CallGraphEdge`、`ReviewReport`）——本 wave 任何任务都不能改这些结构。
- `impact.llm_reviewer.review_entity(...)` 函数签名（T-01 按现状调用，不可临时改签名来"顺便"适配自己的需求）。
- `impact.router.route_collectors(changed_files) -> RouterDecision` 的输出格式（T-08 的 CI gate 间接依赖这个稳定性）。

**Wave 2 冻结**：
- `AppConfig` dataclass 在 T-02 落地后的完整字段集合（T-03、T-04 只读新增字段，不能各自再加字段，避免出现"谁的 PR 先合并谁的字段生效"的竞态）。
- `impact.llm_reviewer.ReviewerClient` Protocol（`async def complete(self, messages: list, *, tools: list[dict]) -> ReviewerResponse`）——T-03 必须照这个协议实现，不能改协议本身去适配 DeepSeek 的怪异返回格式（怪异格式应该在 `DeepSeekReviewerClient.complete` 内部转换掉）。
- `impact.deep_dive_tools.execute_get_call_graph_neighbors` 签名不变（T-04 只改 `execute_get_code_snippet`）。

**Wave 3 冻结**：
- `impact.ast_cache.get_parsed_module(path: Path) -> ast.Module | None`（T-09 产出后立即冻结，T-10/T-11 只是接入方，不能回头改这个函数的签名或行为）。
- `impact.llm_reviewer.ReviewerResponse` / `schema.ReviewComment` 结构（T-05 依赖现状不变才能做有意义的真实模型验证）。

**Wave 4 冻结**：
- T-09 产出的 `ast_cache` 接口（T-12 不应该因为顺手就去改缓存层）。
- `_resolve_callee` 对外的元组返回形态 `(file_path: str | None, confidence: float)`（T-12 在内部加分支，不改返回值结构）。

**Wave 5 冻结**：
- `impact.router.route_collectors` 行为和 `CollectorRoute` 输出（T-13 只动计分，不该牵连路由层）。
- `app/main.generate_review_report` 的整体编排结构（T-01 已经落地的调用顺序不应被 T-13 顺手重排）。

**Wave 6 冻结**：
- T-13 落地后的 `benchmark/cases/*/expected.json` 内容（T-14 是只读消费方，验收标准要求"零行为回归"，绝不能反过来再改一次 expected 值让自己的测试凑巧通过）。

---

## 5. 待确认/风险点（挑剔技术负责人自检）

1. **T-13（D1）的体量和风险是否应该再拆？**
   T-13 标了 `size: L` 且是全文档风险最高的任务，按"必须能立刻验证"的标准，它确实是一个可以验证的整体（改完公式 + 跑 benchmark 看分数），但"改公式"和"重新校准 benchmark 基线"这两件事如果分给两个 agent 窗口做,中间状态（公式已改但 benchmark 还没重新校准）是不可验证、不可合并的中间态。**结论：保持合并成一个任务是对的，但执行时不要把它分给一个长会话之外的并行批次，必须独占 Wave 5，且建议执行者本人要同时具备"改计分逻辑"和"判断 benchmark 分数变化是否合理"两种判断力,不能拆给两个不同背景的 agent 分两半做**。

2. **T-05 和 T-07 的 acceptance 不是传统意义上的"可运行验证"。**
   这两个任务的本质是"做一次真实世界的测量,产出数据供人判断",不是"写代码让某个 assert 通过"。我特意没有伪造一个"耗时 < X 秒就算通过"之类的假阈值,因为目前没有真实数据支撑任何具体阈值——硬写一个阈值反而是不可验证标准的另一种形式。**风险**：如果执行者图省事，可能会把这两个任务的输出做成"假数据占位"而不是真的跑一次,需要在分配任务时明确强调"必须是真实运行的输出,不是占位 mock"。

3. **"假并行"排查发现两处，已经在 Wave 划分里处理，但要明确写出来不能漏：**
   - T-10 与 T-12 表面上一个是"接缓存"一个是"加新解析分支",看起来互不相关,但两者都要改 `impact/call_graph_builder.py` 同一个文件——已强制排队（T-12 放在独立的 Wave 4，且 `depends_on: T-10`）。
   - T-12 与 T-13 不共享任何源码文件,但都有可能间接改动 `benchmark/cases/*/expected.json`（T-12 因为新增调用解析能力可能改变某些 case 的 call graph 断言；T-13 因为计分公式变化可能改变 risk_level 断言）——如果两者并行,会出现"谁的改动导致 expected.json 这次变化"无法追溯、合并时互相覆盖对方校准结果的情况。已通过把 T-12 放 Wave 4、T-13 放 Wave 5（不重叠）来规避，**但这是优先级排序带来的"恰好不重叠"，如果未来 backlog 顺序调整，务必重新检查这一条，不能假设它永远成立**。

4. **T-02 是隐藏的单点瓶颈。**
   Wave 2 里 T-03 和 T-04 看起来是两个独立并行任务，但其实都单向依赖 T-02 这一个小任务（扩展 `AppConfig`）。如果 T-02 出于某种原因延迟（比如评审意见要求重新设计配置加载方式），会卡住下游两个任务同时延期。**建议**：T-02 本身体量是 S，应该作为 Wave 1 里最先完成、最先验收的任务来对待，不要和 T-07（探测脚本，可能耗时较长——取决于找到/clone 一个真实仓库的时间）混在同一优先级里。

5. **测试任务是否都独立列出？**
   逐项检查：T-01/T-03/T-04/T-09/T-10/T-11/T-12/T-14 的 acceptance 都明确指向"新增或扩展某个具体测试文件的具体断言"，不是隐藏在功能描述里。**例外且需要明确说明的两处**：
   - T-13 的"测试改动"是**修改既有断言的预期值**，不是新增测试用例——这是比"加测试"更高风险的操作（改的是 pin 住行为的契约值），文档里已经特别强调"需要在 PR 描述里解释为什么分数变化是合理的"，执行时不能跳过这个解释,否则等于在悄悄改变 benchmark 的含义而不留痕迹。
   - T-05/T-07 不产出 pytest 断言，产出的是数据报告——已在风险点 2 中说明，这里不重复，只是再次确认没有漏掉，是有意为之的设计。

6. **关于 C1（T-12）是否真的该排在 T-10 之后而不是更早。**
   如果严格按用户给的优先级"C1 排在 B 之后、D 之前"，T-12 理论上应该紧跟 Wave 3 之后就做，这点已经满足（Wave 4）。但需要明确指出：T-12 排在 T-10 之后**纯粹是因为文件锁**，不是因为 C1 在逻辑上依赖缓存功能——如果未来决定不做 B2（缓存）这一组任务（参考风险点里 Gate 可能跳过 Wave 2 后半段的情况），T-12 应该直接接在 Wave 1/Wave 2 之后执行，不需要等一个不存在的 T-10。**这份依赖关系是"当前 backlog 顺序下的产物"，不是 C1 本身的硬性要求，调整 backlog 顺序时要重新评估这条边**。
