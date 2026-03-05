# TCL Chunker 测试说明文档

本文档描述 chunk_tcl 项目的测试设计、结构和用法。

---

## 1. 概述

测试套件用于验证 TCL 代码块提取流水线的正确性，覆盖以下模块：

| 模块 | 职责 | 测试文件 |
|------|------|----------|
| `chunker` | 多策略代码块提取（proc、namespace、control_flow、command_group） | `test_chunker.py` |
| `tagger` | EDA 元数据标注（工具、阶段、复杂度、注释） | `test_tagger.py` |
| `eda_keywords` | 命令关键词库和分类逻辑 | `test_eda_keywords.py` |
| `parser` | tree-sitter 解析 | `test_parser.py` |
| `main` | 流水线入口、配置加载、JSONL 输出 | `test_main.py` |

---

## 2. 设计思路

### 2.1 分层测试

- **单元测试**：针对单个函数或类（如 `_CoveredLines`、`classify_tool`）
- **集成测试**：跨模块流水线（extract → tag → JSONL）
- **质量属性测试**：基于属性校验输出（无重叠、覆盖率、去重、路径脱敏等）

### 2.2 策略覆盖

chunker 按优先级运行四种策略，测试确保：

- P0：**proc** 和 **namespace** 优先、正确提取
- P1：顶层 **control_flow**（if/while/foreach/try）及前置上下文
- P1：**command_group** 三路子策略（注释锚定、EDA 阶段聚合、滑动窗口兜底）
- 过滤与去重：min_lines、max_lines、dedup、remove_paths

### 2.3 边界与异常

- 空文件、纯注释、超大 proc/namespace
- Unicode、shebang 行
- 调用图内联：传递依赖、循环调用（cycle safe）

---

## 3. 测试结构

### 3.1 文件布局

```
tests/
├── README.md           # 本文档
├── conftest.py         # 共享 fixture 和样本数据
├── test_chunker.py     # chunker 模块测试（约 54 个用例）
├── test_tagger.py      # tagger 模块测试（约 11 个用例）
├── test_eda_keywords.py # eda_keywords 测试（约 12 个用例）
├── test_parser.py      # parser 测试
└── test_main.py       # main 与流水线测试
```

### 3.2 公共 Fixture（conftest.py）

| Fixture | 说明 | 用途 |
|---------|------|------|
| `tmp_corpus_dir` | 临时目录，含 simple.tcl、proc.tcl、synopsys.tcl | 流水线集成测试 |
| `sample_proc_bytes` | 简单 proc 定义 | proc 提取测试 |
| `sample_namespace_bytes` | namespace eval 块 | namespace 测试 |
| `sample_synopsys_bytes` | Synopsys 风格命令 | 综合场景 |
| `sample_cadence_bytes` | Cadence 风格命令 | 综合场景 |
| `sample_call_graph_bytes` | 调用关系 proc helper/caller | inline_callees 测试 |
| `sample_call_graph_transitive_bytes` | A→B→C 传递调用 | 传递内联测试 |
| `sample_call_graph_cycle_bytes` | ping↔pong 循环调用 | 循环安全测试 |
| `sample_control_flow_context_bytes` | if + 前置 set/注释 | control_flow 测试 |
| `sample_control_flow_in_proc_bytes` | proc 内 if | 跳过 proc 内 control_flow |
| `sample_foreach_context_bytes` | foreach + 前置上下文 | foreach 提取测试 |
| `sample_synopsys_file_bytes` | corpus/sample_synopsys.tcl | 质量属性测试 |
| `sample_cadence_file_bytes` | corpus/sample_cadence.tcl | 质量属性测试 |

---

## 4. 测试类详解

### 4.1 test_chunker.py

| 测试类 | 目的 | 主要用例 |
|--------|------|----------|
| `TestChunkDataclass` | Chunk 数据模型 | 必填字段、proc_name 可选 |
| `TestExtractChunksProcedures` | proc 提取 | 提取 proc、跳过过小 proc |
| `TestExtractChunksNamespaces` | namespace 提取 | 提取 namespace 块 |
| `TestExtractChunksCommandGroups` | command_group 提取 | 注释锚定、EDA 阶段聚合 |
| `TestExtractChunksFiltering` | 过滤与去重 | remove_paths、dedup、min/max_lines |
| `TestExtractChunksIntegration` | 综合集成 | Synopsys/Cadence 样本产出 chunks |
| **TestChunkQualityProperties** | 质量属性 | 行号单调、类型合法、所有 proc 被捕获、覆盖率≥70%、去重、路径脱敏、code 是源子串、proc 无重叠 |
| **TestExtractChunksControlFlow** | control_flow 提取 | 顶层 if/foreach、前置上下文、proc 内 if 不提取、与 proc 共存 |
| **TestInlineCallees** | 调用图内联 | 直接内联、传递内联、循环安全、inline_callees=false |
| **TestCoveredLines** | 行覆盖追踪 | mark/is_covered、overlap_ratio 计算 |
| **TestCommandGroupBoundaries** | 分组边界 | 两段注释分两组、同阶段聚合、不同阶段拆分 |
| **TestSlidingWindow** | 滑动窗口 | 产生 chunks、window_size=0 禁用 |
| **TestEdgeCases** | 边界情况 | 空文件、纯注释、Unicode、超大 proc/namespace、内部 proc 仍被捕获 |
| **TestLeadingComments** | 前置注释 | proc/namespace 包含前置注释 |

### 4.2 test_tagger.py

| 测试类 | 目的 | 主要用例 |
|--------|------|----------|
| `TestComputeComplexity` | 复杂度评分 | 1–10、简单/复杂代码 |
| `TestTagChunk` | 单 chunk 标注 | EDA 元数据、Synopsys 识别、注释检测、数据保留 |
| `TestTagChunks` | 批量标注 | 批处理正确性 |
| `TestTaggedChunkToDict` | 序列化 | to_dict 结构 |
| **TestTaggerGaps** | 补充覆盖 | Cadence 标注、未知工具、shebang 不计注释、复杂度随嵌套升高、最大 10 |

### 4.3 test_eda_keywords.py

| 测试类 | 目的 | 主要用例 |
|--------|------|----------|
| `TestCommandLookup` | COMMAND_LOOKUP 结构 | Synopsys/Cadence/General、未知命令 |
| `TestClassifyTool` | classify_tool | Synopsys/Cadence/general、混合、空、词边界 |
| `TestClassifyStage` | classify_stage | synthesis/constraint/timing/pnr/utility/power/floorplan |
| **TestEdaKeywordsExtended** | 扩展测试 | 混合时 dominant、lookup 数量≥100 |

### 4.4 test_main.py

| 测试类 | 目的 | 主要用例 |
|--------|------|----------|
| `TestLoadConfig` | 配置加载 | YAML 解析、Path 支持 |
| `TestPipelineIntegration` | 全流程 | extract → tag → to_dict、JSON 可序列化 |
| **TestJsonlOutput** | JSONL 输出 | 每行合法 JSON、metadata 字段完整 |

---

## 5. 如何使用

### 5.1 运行全部测试

```bash
# 使用 make
make test

# 或直接调用 pytest
python -m pytest tests/ -v

# 使用项目 venv
.venv/bin/python -m pytest tests/ -v
```

### 5.2 运行指定测试文件

```bash
python -m pytest tests/test_chunker.py -v
python -m pytest tests/test_tagger.py -v
```

### 5.3 运行指定测试类或用例

```bash
# 单个类
python -m pytest tests/test_chunker.py::TestChunkQualityProperties -v

# 单个用例
python -m pytest tests/test_chunker.py::TestChunkQualityProperties::test_source_coverage_ratio -v
```

### 5.4 常用选项

| 选项 | 说明 |
|------|------|
| `-v` | 详细输出（默认已在 pytest.ini 中） |
| `-vv` | 更详细 |
| `-k "关键词"` | 按名称筛选，如 `-k "proc"` |
| `--tb=long` | 完整回溯 |
| `-x` | 首个失败即停止 |

示例：

```bash
python -m pytest tests/ -v -k "quality or control_flow"
python -m pytest tests/test_chunker.py -x --tb=long
```

### 5.5 查看覆盖率（需安装 pytest-cov）

```bash
pip install pytest-cov
python -m pytest tests/ -v --cov=chunker --cov=tagger --cov=eda_keywords
```

---

## 6. 添加新测试

### 6.1 使用现有 fixture

在测试方法中通过参数注入：

```python
def test_my_feature(self, sample_synopsys_bytes):
    tree = parse_bytes(sample_synopsys_bytes)
    chunks = extract_chunks(tree, sample_synopsys_bytes, "syn.tcl")
    assert ...
```

### 6.2 在 conftest 中新增 fixture

```python
@pytest.fixture
def my_sample_bytes():
    return b"set x 1\nproc foo {} { return 1 }"
```

### 6.3 测试命名约定

- 类：`Test<功能描述>`，如 `TestExtractChunksProcedures`
- 方法：`test_<预期行为>`，如 `test_extracts_proc`、`test_skips_small_procs`

---

## 7. 依赖

- Python 3.10+
- pytest >= 7.0
- 项目依赖：tree-sitter、pyyaml、tqdm（见 `requirements.txt`）

