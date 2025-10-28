项目：analyse-data-SteamTradingSiteTracker

说明（精简版）

用途
- 将 `crawl-SteamTradingSiteTracker/output/` 下按时间快照的 JSON 文件，导入为按快照独立的 DuckDB 文件，并在 `DB_OUTPUT/time.db` 保存文件名⇄时间的映射，便于后续按时间或跨表查询。

必需配置（项目根 `.env`，均为必填）
- OUTPUT_DIR: JSON 快照目录（示例：crawl-SteamTradingSiteTracker/output）
- DB_OUTPUT: 生成的 DB 存放目录（示例：./db）
- MAX_WORKERS: 并发 worker 数（整数，控制并行文件导入数）
- CREATE_VIEW: 是否创建跨表视图（true/false）
- TMP_DIR: 临时文件目录（示例：./tmp，用于写入临时 db 再原子替换）
- CLEAN_TMP_ON_START: 启动时是否清理 `TMP_DIR`（true/false）
- INTERNAL_BATCH: 每个 worker 本地写入批次大小（整数，控制内存与插入速率）

示例 `.env`
```
OUTPUT_DIR=crawl-SteamTradingSiteTracker/output
DB_OUTPUT=./db
MAX_WORKERS=8
CREATE_VIEW=true
TMP_DIR=./tmp
CLEAN_TMP_ON_START=true
INTERNAL_BATCH=1000
```

快速运行（使用 `uv` 管理虚拟环境）
1) 建立并进入虚拟环境、安装依赖：
```bash
uv venv --python python3
uv pip install -r crawl-SteamTradingSiteTracker/requirements.txt
uv run pip list
```

2) 运行烟雾测试（在 `TMP_DIR` 创建临时 DB，写入少量记录并打印映射与表结构）：
```bash
uv run python3 scripts/smoke_db.py
```

3) 全量导入（当你确认配置无误并希望导入全部文件时）：
```bash
uv run python3 main.py
```

参数调优建议
- `INTERNAL_BATCH`：单 worker 在执行批量插入前累积的记录数。默认 1000 是稳妥起点。记录较大或内存受限时调小（200–800）；记录较小且 IO 好时可适当调大（几千）。
- `MAX_WORKERS` 与 `INTERNAL_BATCH` 需要结合磁盘 I/O 与内存容量一起调优。

脚本说明
- `main.py`：主程序，按文件并发导入所有 JSON 快照（受 `.env` 控制）。
- `scripts/smoke_db.py`：单一 smoke 测试脚本，便于快速验证环境与 DB 写入逻辑。

最小架构图（Mermaid）
```mermaid
flowchart LR
  A[OUTPUT_DIR: JSON files] -->|每个文件并发导入| B[DB_OUTPUT/time_<digits>.db: records 表]
  B --> C[DB_OUTPUT/time.db: mapping 表(snapshot_table, snapshot_time)]
  subgraph DB_OUTPUT
    B
    C
  end
  D[分析/查询客户端] --> C
  D --> B
```

简短提示
- 请确保通过 `uv` 或虚拟环境正确安装了 `duckdb`、`python-dotenv` 等依赖；否则脚本运行会提示缺少模块。
- 若遇到单文件过大导致读取失败（File too large），可把 `src/utils/io.py` 改为流式解析（按行或使用 ijson），我可以为你自动化改造并做小样本验证。

完毕。
