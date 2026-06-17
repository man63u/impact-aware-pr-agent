# Impact-Aware PR Review Agent

> Not only review what changed, but also analyze what is impacted.
> 不仅 Review 改了什么，更分析影响了什么。

Impact-Aware PR Review Agent 是一个面向代码变更影响分析的 PR Review Agent。
它不会只读取 diff 后直接生成评论，而是会分析改动可能影响到哪些函数、文件、测试和业务模块，并生成带证据的结构化 Review 报告。

This project is an MVP version of a local, impact-aware PR review agent.
It currently does not call GitHub APIs, LangGraph, or LLMs. It reads a local git diff, extracts changed Python functions/classes, finds repository references, checks for related tests, scores risk, and renders a structured Markdown report.

## Features / 功能

* Parse local git diff files
  解析本地 git diff 文件

* Extract changed Python functions and classes
  提取被修改的 Python 函数和类

* Find cross-file references in the repository
  查找仓库中的跨文件引用

* Detect related or missing tests
  检测相关测试文件是否存在

* Score change risk based on impact scope
  根据影响范围计算风险分数

* Generate structured Markdown review reports
  生成结构化 Markdown Review 报告

## Requirements / 环境要求

* Python 3.11+

## Run / 运行

```bash
cd impact-aware-pr-agent
python -m app.main --diff-file examples/sample.diff
```

You can also point the scanner at another repository root:

也可以指定其他仓库作为扫描目录：

```bash
python -m app.main --diff-file examples/sample.diff --repo-root /path/to/repo
```

## Test / 测试

```bash
pip install -e ".[dev]"
pytest
```

## MVP Modules / MVP 模块

* `impact.diff_parser`
  Parses unified git diff files.
  解析统一格式的 git diff 文件。

* `impact.entity_extractor`
  Extracts changed Python functions/classes with regex.
  使用正则提取被修改的 Python 函数和类。

* `impact.reference_finder`
  Searches repository text for entity references.
  在仓库中搜索函数/类的引用位置。

* `impact.related_file_finder`
  Maps changed files to likely test files.
  根据被修改文件推断可能相关的测试文件。

* `impact.evidence_builder`
  Combines changed entities, references, and tests.
  组合改动实体、引用关系和测试信息，形成证据。

* `impact.risk_scorer`
  Computes simple risk score and risk level.
  计算简单的风险分数和风险等级。

* `report.markdown_renderer`
  Renders the final Markdown review report.
  渲染最终的 Markdown Review 报告。

## Roadmap / 后续计划

* Replace regex extraction with Tree-sitter
  使用 Tree-sitter 替代正则，提升代码结构解析能力

* Add GitHub API input adapter
  接入 GitHub API，支持真实 PR 输入

* Add LangGraph orchestration
  使用 LangGraph 编排多阶段 Agent 流程

* Add LLM-based review suggestions using structured evidence
  基于结构化证据生成 LLM Review 建议

* Add impact graph visualization
  增加代码影响范围图可视化

* Add evaluation dataset and benchmark
  构建评估数据集和 benchmark
