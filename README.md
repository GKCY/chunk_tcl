# chunk_tcl

基于 tree-sitter 的 EDA TCL 代码片段提取工具。从原始 TCL 语料中提取语义完整、粒度合理的代码片段，附加 EDA 领域元数据标签，输出结构化 JSONL，供下游 self-instruct 等流程构建后训练数据集。

## 提取策略

工具采用 4 种按优先级执行的提取策略，通过行覆盖跟踪避免片段重叠：

| 优先级 | 策略 | 说明 |
|--------|------|------|
| P0 | Procedure | 完整 `proc` 定义 + 前置注释 |
| P0 | Namespace | `namespace eval` 块整体提取 |
| P1 | 控制流 | 顶层 `if`/`while`/`foreach`/`try` + 上下文变量 |
| P1 | 命令组 | 注释锚定 + EDA 阶段聚合 + 滑动窗口兜底 |

每个片段自动标注元数据：

- **eda_tool** — `synopsys` / `cadence` / `general` / `unknown`
- **eda_stage** — `synthesis` / `pnr` / `timing` / `constraint` / `floorplan` / `power` / `utility` / `unknown`
- **complexity** — 基于 AST 节点数和嵌套深度的整数评分 (1-10)
- **has_comment** — 是否包含注释

## 安装

```bash
# 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 安装基础依赖
pip install -r requirements.txt

# tree-sitter-tcl 未发布到 PyPI，需从源码构建
git clone https://github.com/tree-sitter-grammars/tree-sitter-tcl.git vendor/tree-sitter-tcl
```

安装前需要修复 `vendor/tree-sitter-tcl/setup.py`，在 `ext_modules` 的 `sources` 列表中添加 `"src/scanner.c"`：

```python
sources=[
    "bindings/python/tree_sitter_tcl/binding.c",
    "src/parser.c",
    "src/scanner.c",  # 添加此行
],
```

然后安装：

```bash
pip install vendor/tree-sitter-tcl
```

## 使用

将 TCL 语料文件放入 `corpus/` 目录（支持 `.tcl`、`.sdc`、`.xdc`），然后运行：

```bash
python main.py
```

提取结果输出到 `output/chunks.jsonl`。

### 命令行参数

```bash
python main.py                          # 使用默认 config.yaml
python main.py --config my_config.yaml  # 指定配置文件
python main.py --corpus /path/to/tcl    # 覆盖语料目录
python main.py --output result.jsonl    # 覆盖输出路径
```

### 配置文件

`config.yaml` 中可调整的参数：

```yaml
corpus_dir: "./corpus"
output_path: "./output/chunks.jsonl"
file_extensions: [".tcl", ".sdc", ".xdc"]

chunking:
  min_lines: 3       # 最小有效代码行数（纯注释和空行不计）
  max_lines: 80      # 最大行数上限
  window_size: 10    # 滑动窗口大小（行）
  window_step: 5     # 滑动窗口步长（行）

filtering:
  dedup: true         # SHA256 去重
  remove_paths: true  # 将绝对路径替换为 <PATH>
```

## 输出格式

JSONL，每行一条记录：

```json
{
  "code": "proc set_all_clock_max_delay {delay} {\n  foreach clk [all_clocks] {\n    set_max_delay $delay -from $clk\n  }\n}",
  "metadata": {
    "chunk_type": "proc",
    "proc_name": "set_all_clock_max_delay",
    "eda_tool": "synopsys",
    "eda_stage": "constraint",
    "complexity": 3,
    "has_comment": false,
    "source_file": "scripts/timing.tcl",
    "line_range": [45, 52]
  }
}
```

## 测试

```bash
# 运行全部测试
make test
# 或
python -m pytest tests/ -v
```

测试覆盖 parser、eda_keywords、chunker、tagger 及 main 的核心功能，共 50+ 用例。

## 项目结构

```
chunk_tcl/
├── main.py           # CLI 入口，流程编排
├── parser.py         # tree-sitter TCL 解析引擎
├── chunker.py        # 多策略代码片段提取
├── tagger.py         # EDA 领域元数据标注
├── eda_keywords.py   # EDA 工具命令关键词库（200+ 条）
├── config.yaml       # 提取参数配置
├── requirements.txt  # Python 依赖
├── pytest.ini        # pytest 配置
├── Makefile          # 常用命令（test 等）
├── tests/            # 测试用例
│   ├── conftest.py   # 共享 fixtures
│   ├── test_parser.py
│   ├── test_eda_keywords.py
│   ├── test_chunker.py
│   ├── test_tagger.py
│   └── test_main.py
├── corpus/           # 放置 TCL 语料文件
├── output/           # 提取结果输出
└── vendor/           # tree-sitter-tcl 语法源码（构建用）
```

## 扩展关键词库

`eda_keywords.py` 中维护了 Synopsys、Cadence 和通用 TCL 的命令关键词到 EDA 阶段的映射表。添加新工具或命令只需在对应字典中追加条目：

```python
SYNOPSYS_COMMANDS: dict[str, str] = {
    "new_command": "synthesis",  # 新增条目
    ...
}
```
