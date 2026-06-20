# Impact-Aware PR Review Agent Architecture

> Not only review what changed, but also analyze what is impacted.
>
> 不仅 Review 改了什么，更分析影响了什么。

---

# 1. Project Motivation（项目背景）

## Problem

传统 PR Review Agent 通常基于 Git Diff：

* 能知道改了什么
* 但很难知道影响了什么

然而真实软件系统中：

* 修改一个函数
* 可能影响多个调用方
* 可能破坏测试
* 可能影响支付、权限等核心模块

因此：

> 代码风险往往来自影响传播（Impact Propagation），而不仅仅是代码改动本身。

---

## Goal

设计一个能够：

* 分析代码改动
* 发现跨文件影响
* 检测测试覆盖
* 评估风险等级
* 生成证据驱动 Review

的 Impact-Aware PR Review Agent。

---

# 2. System Overview（系统概览）

## High-level Pipeline

```text
Git Diff
    ↓
Diff Parser
    ↓
Entity Extractor
    ↓
Reference Finder
    ↓
Related Test Finder
    ↓
Evidence Builder
    ↓
Risk Scorer
    ↓
Review Renderer
```

---

## MVP Workflow

```text
Input:
    local git diff

Output:
    markdown review report
```

---

# 3. Core Modules（核心模块）

## 3.1 Diff Parser

Path:

```text
impact/diff_parser.py
```

Responsibility:

* 解析 Git Diff
* 提取改动文件
* 提取修改代码

Input:

```text
git diff
```

Output:

```text
ChangedFile[]
```

---

## 3.2 Entity Extractor

Path:

```text
impact/entity_extractor.py
```

Responsibility:

* 提取修改函数
* 提取修改类
* 提取修改方法
* 判断 diff 修改行落在哪个实体范围内

V1:

```text
Regex over changed diff lines
```

V1.1:

```text
Python AST lineno/end_lineno range matching
```

Future:

```text
Tree-sitter for multi-language parsing
```

Note:

When a changed line is inside both a class and a method, the extractor returns
the most specific entity, usually `ClassName.method_name`, to avoid duplicate
evidence for the same changed line.

---

## 3.3 Reference Finder

Path:

```text
impact/reference_finder.py
```

Responsibility:

* 查找引用关系
* 发现潜在影响范围

Input:

```text
ChangedEntity
```

Output:

```text
Reference[]
```

---

## 3.4 Related File Finder

Responsibility:

* 查找相关测试文件
* 检测缺失测试

Example:

```text
pricing.py
↓
tests/test_pricing.py
```

---

## 3.5 Evidence Builder

Responsibility:

将：

* 修改实体
* 引用关系
* 测试情况

组织为：

```text
Evidence
```

---

## 3.6 Risk Scorer

Responsibility:

根据：

* 影响范围
* 测试覆盖
* 核心模块

计算：

```text
Risk Score
Risk Level
```

---

## 3.7 Markdown Renderer

Responsibility:

输出：

```text
Impact-Aware PR Review Report
```

---

## 3.8 Call Graph Builder

Path:

```text
impact/call_graph_builder.py
```

Responsibility:

* 扫描 Python 函数和方法定义
* 提取函数体内的直接调用关系
* 建立 caller -> callee 边
* 为 changed entity 查询直接 callers 和 callees

Current:

```text
Python AST direct call graph
```

Limitations:

* 不做跨模块 import 绑定解析
* 不做复杂对象类型推断
* 暂不构建跨层级传播路径

---

# 4. Data Flow（数据流）

```text
Diff
↓
Changed Files
↓
Changed Entities
↓
References
↓
Evidence
↓
Risk
↓
Review Report
```

---

# 5. Evidence-Based Review（证据驱动 Review）

核心思想：

不直接让 LLM 幻想风险。

而是：

```text
Code Evidence
↓
Structured Context
↓
Review
```

Example:

```text
calculate_price()

Referenced by:

- checkout.py:88
- order_service.py:43

Missing test:

tests/test_pricing.py

Risk:

HIGH
```

---

# 6. Current Limitations（当前局限）

Current MVP:

* 使用 Python AST 提取 Python 函数、类和方法
* 使用 Python AST 构建最小直接调用图
* 文本搜索引用
* 无完整调用图传播分析
* 无 GitHub API
* 无 LangGraph
* 无 LLM
* 无长期记忆

---

# 7. Roadmap（路线图）

## V1 MVP

* Local Diff
* Regex entity extraction
* Impact Analysis
* Risk Scoring
* Markdown Report

Status:

```text
DONE
```

---

## V1.1 AST-based Analysis

* Python AST
* function/class/method extraction
* changed-line-to-entity range matching

Status:

```text
DONE
```

---

## V2 Multi-language Analysis

Planned:

* Tree-sitter
* 多语言实体提取
* 更准确的结构化解析

---

## V3 Call Graph

Status:

```text
DONE
```

* 构建调用图
* 查询 changed entity 的直接 callers
* 查询 changed entity 内部直接 callees

---

## V3.1 Impact Propagation

Planned:

* 多跳影响传播分析
* 更准确的 import 和对象类型解析

---

## V4 GitHub Integration

Planned:

* GitHub API
* 自动读取 PR

---

## V5 LangGraph Agent

Planned:

* 多阶段 Agent
* Reflection
* Tool Calling

---

## V6 LLM Review

Planned:

* Claude / GPT
* Evidence-based Review

---

# 8. Key Innovation（核心创新）

传统 PR Review：

```text
What changed?
```

Impact-Aware Review：

```text
What changed?
↓
What is impacted?
↓
Why is it risky?
```

---

# 9. Future Evaluation（未来评估）

Evaluation Dataset:

* Real PRs
* Historical Bugs

Metrics:

* Precision
* Recall
* Risk Detection Rate
* Token Cost
* Runtime

Baseline:

```text
Diff Only
VS
Diff + Impact Analysis
```
