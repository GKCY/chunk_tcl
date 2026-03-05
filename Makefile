# chunk_tcl Makefile
.PHONY: test test-verbose install

# 运行测试（默认）
test:
	python -m pytest tests/ -v

# 详细模式
test-verbose:
	python -m pytest tests/ -vv --tb=long

# 安装测试依赖
install:
	pip install -r requirements.txt
