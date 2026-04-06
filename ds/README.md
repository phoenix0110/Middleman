# DS Module Guide

`ds/` 是本项目的数据采集与数据分析目录，包含一个可独立运行的闲鱼采集器（`collector`）和分析用 notebook。

## 目录结构与职责

```text
ds/
├─ collector/
│  ├─ __main__.py      # CLI 入口（python -m collector）
│  ├─ config.py        # 环境变量与路径配置（数据库、state目录、延迟等）
│  ├─ cookies.py       # 登录态解析/读取/保存
│  ├─ scraper.py       # Playwright 抓取逻辑（搜索页、详情页、字段提取）
│  ├─ db.py            # SQLite 建表、upsert、运行统计
│  └─ __init__.py      # 包标记文件
├─ notebooks/
│  ├─ 01_data_overview.ipynb
│  ├─ 02_category_exploration.ipynb
│  ├─ 03_arbitrage_scoring.ipynb
│  └─ 04_lead_rules.ipynb
├─ requirements.txt    # DS 依赖（含 playwright、pandas、jupyter 等）
├─ .env                # 本地配置（可选，按需创建）
├─ data/               # 运行后自动生成（SQLite 数据库）
└─ state/              # 运行后自动生成（账号登录态 JSON）
```

## collector 子模块说明

- `collector/__main__.py`
  - 命令入口，支持：
  - `collect`：按关键词抓取
  - `import-cookies`：导入登录态
  - `accounts`：查看已导入账号
  - `stats`：查看采集统计

- `collector/config.py`
  - 从 `ds/.env` 读取配置：
  - `DATABASE_PATH`（默认 `data/xianyu.db`）
  - `STATE_DIR`（默认 `state`）
  - `HEADLESS`（默认 `true`）
  - `DELAY_MIN` / `DELAY_MAX`

- `collector/cookies.py`
  - 登录态读取路径：`ds/state/<account>.json`
  - 文件格式支持两类：
  - 纯 cookies 数组（推荐）：`[{"name": "...", ...}]`
  - 带 `cookies` 字段对象：`{"cookies":[...]}`

- `collector/scraper.py`
  - 启动 Chromium，注入 cookies 后访问闲鱼搜索页面抓取商品信息。
  - 输出字段包含：`xianyu_id`、`title`、`price`、`seller_name`、`location`、`url`、`want_count` 等。

- `collector/db.py`
  - SQLite 三张核心表：
  - `products`：商品当前快照
  - `price_history`：价格变化历史
  - `scrape_runs`：每次抓取任务运行记录

## 运行前准备

1. 安装 Python（建议 3.10+）。
2. 在项目根目录安装依赖（仅第一次）：

```bash
cd ds
python -m pip install -r requirements.txt
python -m playwright install chromium
```

3. （可选）创建 `ds/.env`：

```env
DATABASE_PATH=data/xianyu.db
STATE_DIR=state
HEADLESS=true
DELAY_MIN=3
DELAY_MAX=8
```

## 登录态文件放哪里

你当前账号文件放在：

- `ds/state/acc_1.json`

> 建议内容是纯 cookies 数组（即 JSON 顶层是 `[]`）。

## 如何运行数据收集

### 1) 检查账号是否可见

```bash
cd ds
python -m collector accounts
```

### 2) 采集一个关键词（你的测试词：星星人）

```bash
cd ds
python -m collector collect 星星人 --account acc_1 --pages 1 --no-headless
```

参数说明：

- `--account`：使用哪个登录态文件（对应 `state/<account>.json`）
- `--pages`：每个关键词抓几页
- `--no-headless`：显示浏览器窗口，便于调试登录态是否有效
- `--min-price` / `--max-price`：价格过滤

### 3) 查看采集统计

```bash
cd ds
python -m collector stats
```

## 采集结果在哪里

- 数据库文件：`ds/data/xianyu.db`
- 你可以用 SQLite 工具查看：
  - `products`
  - `price_history`
  - `scrape_runs`

## 常见问题排查

- `No cookies for account 'acc_1'`：
  - 检查 `ds/state/acc_1.json` 是否存在且为有效 JSON。

- 运行时报 `python` 找不到：
  - 先确认 Python 已安装并加入 PATH，或用解释器绝对路径运行。

- 页面打开但抓不到数据：
  - 先用 `--no-headless` 观察是否跳登录/风控。
  - 重新导出闲鱼登录态并覆盖 `ds/state/acc_1.json` 后再试。
