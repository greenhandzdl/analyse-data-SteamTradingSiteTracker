# CS2饰品交易数据可视化

本脚本用于从CS2饰品交易数据生成可视化图表。

## 项目结构

```
.
├── core
│   ├── data_processor.py
│   └── plotting.py
├── main.py
├── requirements.txt
└── .env
```

## 依赖管理

本项目使用`uv`进行依赖管理。

### 安装依赖

```bash
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

### 运行脚本

```bash
python main.py
```

## 配置

通过`.env`文件配置脚本：

- `DATA_SOURCE_DIR`: 数据来源地址
- `CACHE_DIR`: 处理数据缓存地址
- `OUTPUT_DIR`: 数据处理图片输出地址
- `MAX_THREADS`: 处理数据最大线程数
- `LOCAL_START_DATE`: 局部汇总图表的开始日期
- `LOCAL_END_DATE`: 局部汇总图表的结束日期

## 输出

脚本会生成以下目录和文件：

- `output/`
    - `individual/`: 包含每个饰品的价格走势图。
    - `summary/`: 包含所有饰品的最高价、最低价和平均价的汇总图。
    - `local_summary/`: 包含指定日期范围内的汇总图。
    - `steam_market_volume_trend.png`: Steam市场交易量趋势图。
- `cache/`: 包含处理后的数据缓存，用于断点续传。
