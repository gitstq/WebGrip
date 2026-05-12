# 🕷️ WebGrip

**Lightweight Adaptive Web Scraping Engine** | 轻量级自适应网络爬虫引擎 | 輕量級自適應網路爬蟲引擎

[中文](#中文) | [繁體中文](#繁體中文) | [English](#english)

---

<a href="https://github.com/gitstq/WebGrip"><img src="https://img.shields.io/badge/Python-3.9+-blue.svg" alt="Python"></a>
<a href="https://github.com/gitstq/WebGrip"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License"></a>
<a href="https://github.com/gitstq/WebGrip"><img src="https://img.shields.io/badge/Tests-56%20Passed-success.svg" alt="Tests"></a>
<a href="https://github.com/gitstq/WebGrip"><img src="https://img.shields.io/badge/Zero_Dependencies_Core-✓-orange.svg" alt="Zero Deps Core"></a>

---

## 中文

### 🎉 项目介绍

**WebGrip** 是一款轻量级自适应网络爬虫引擎，专为解决爬虫开发中最头疼的问题——**网站改版导致爬虫失效**——而设计。

灵感来源于对现代Web爬虫痛点的深入分析：开发者花费大量时间编写的爬虫代码，往往因为目标网站一次前端改版就全部失效。WebGrip 通过创新的**元素指纹系统**，为每个目标元素生成多维度的唯一标识，当页面结构发生变化时，能够自动重新定位和匹配元素，大幅降低爬虫维护成本。

#### 🌟 自研差异化亮点

- **元素指纹系统**：为每个目标元素生成5维指纹（标签路径+文本特征+CSS属性+位置关系+子结构模式），网站改版后自动重新匹配
- **智能反检测引擎**：内置14+真实浏览器UA池、请求指纹轮换、Referer链伪造、人类行为模拟延迟
- **结构变化感知**：自动检测页面结构变化并告警，支持指纹自动迁移与模糊匹配
- **链式数据管道**：内置文本清洗、去重、字段重命名、正则过滤、格式转换等数据处理管道
- **多格式导出**：支持JSON、CSV、HTML表格、Markdown表格等多种输出格式

---

### ✨ 核心特性

| 特性 | 说明 |
|---|---|
| 🧬 **元素指纹** | 5维度指纹生成，支持模糊匹配与自动迁移 |
| 🛡️ **反检测引擎** | UA轮换、Referer伪造、请求时序模拟、sec-ch-ua头 |
| 🔍 **多模式提取** | CSS选择器、容器选择、链接提取、元数据提取 |
| 🔄 **备用选择器** | 主选择器失败时自动切换备用方案 |
| 🔗 **数据管道** | 清洗、去重、过滤、排序、字段计算、格式转换 |
| 📊 **多格式输出** | JSON、CSV、HTML表格、Markdown表格 |
| ⚡ **三模式抓取** | 静态抓取、隐身抓取、自适应抓取 |
| 🧪 **完整测试** | 56个单元测试，覆盖所有核心模块 |

---

### 🚀 快速开始

#### 环境要求

- Python 3.9+
- pip

#### 安装

```bash
pip install webgrip
```

#### 从源码安装

```bash
git clone https://github.com/gitstq/WebGrip.git
cd WebGrip
pip install -e .
```

#### 基本使用

**1. 抓取网页**

```bash
webgrip fetch https://example.com --stealth
```

**2. 提取数据**

```bash
webgrip extract https://example.com \
  --selector "title:h1.title" \
  --selector "price:span.price" \
  --container "div.product-item" \
  --format json \
  --output products.json
```

**3. 提取所有链接**

```bash
webgrip links https://example.com --pattern "example\.com" --limit 50
```

**4. 提取页面元数据**

```bash
webgrip meta https://example.com --stealth
```

**5. 数据管道处理**

```bash
webgrip pipe data.json \
  --clean --dedup \
  --filter-field "price" --filter-pattern "\d+" \
  --sort "price" --sort-reverse \
  --format csv --output cleaned.csv
```

---

### 📖 详细使用指南

#### Python API 使用

**基础抓取**

```python
from webgrip.fetcher import StaticFetcher, StealthFetcher, AdaptiveFetcher

# 静态抓取（最快）
fetcher = StaticFetcher(timeout=30.0)
result = fetcher.fetch("https://example.com")
print(result.status_code)

# 隐身抓取（带反检测）
stealth = StealthFetcher(timeout=30.0, delay_range=(1.0, 3.0))
result = stealth.fetch("https://example.com")
```

**自适应数据提取**

```python
fetcher = AdaptiveFetcher(timeout=30.0)

# 抓取并提取
result = fetcher.fetch("https://example.com/products")
ext = fetcher.extract(
    result,
    selectors={
        "name": "h2.product-title",
        "price": "span.price",
        "rating": "div.star-rating",
    },
    container_selector="div.product-card",
    label="products",
)

for item in ext.data:
    print(f"{item['name']}: {item['price']}")

# 导出指纹（用于后续自动匹配）
fingerprints = fetcher.export_fingerprints("products")
```

**带备用选择器的提取**

```python
ext = fetcher.extract_with_fallback(
    result,
    selectors={"title": "h1.main-title", "desc": "p.description"},
    container_selector="article.post",
    label="posts",
    fallback_selectors={
        "title": ["h1.entry-title", "h2.title"],
        "desc": ["div.content", "div.entry-content"],
    },
)
```

**链接提取与过滤**

```python
links = fetcher.extract_links(
    result,
    pattern=r"/blog/\d+",  # 只匹配博客文章链接
)
for link in links:
    print(f"{link['text']}: {link['absolute_url']}")
```

**数据管道处理**

```python
from webgrip.pipeline import DataPipeline

pipeline = (
    DataPipeline()
    .input(ext.data)
    .clean_text()
    .deduplicate(by_fields=["name"])
    .filter_by("price", lambda x: float(x.replace("$", "")) > 10)
    .extract_field("price", r"\$(\d+\.\d+)", "price_num", group=1)
    .add_computed_field("currency", lambda x: "USD")
    .sort_by("price_num", reverse=True)
    .limit(20)
)

# 多格式导出
json_output = pipeline.to_json()
csv_output = pipeline.to_csv()
md_output = pipeline.to_markdown_table()
html_output = pipeline.to_html_table()
```

**反检测引擎**

```python
from webgrip.antidetect import AntiDetectionEngine

engine = AntiDetectionEngine(
    rotate_ua=True,        # 每次请求轮换UA
    simulate_delay=True,   # 模拟人类延迟
    delay_range=(1.0, 3.0),
    forge_referer=True,    # 伪造Referer
)

# 获取反检测请求头
headers = engine.get_request_headers("https://example.com")

# 模拟人类延迟
engine.wait()  # 1-3秒随机延迟

# 查看统计
print(engine.stats)
```

---

### 💡 设计思路与迭代规划

#### 设计理念

WebGrip 的核心设计理念是**让爬虫代码像指纹一样持久**。传统爬虫依赖CSS选择器或XPath定位元素，一旦网站改版就需要手动修复。WebGrip 的元素指纹系统通过多维度特征组合，即使页面结构变化，仍能通过文本内容、属性特征等维度重新定位目标元素。

#### 技术选型

- **httpx**：现代异步HTTP客户端，支持HTTP/2
- **BeautifulSoup + lxml**：成熟的HTML解析组合
- **Rich**：终端美化与进度展示
- **Click**：优雅的CLI框架

#### 后续迭代计划

- [ ] 异步并发抓取支持（async/await）
- [ ] JavaScript渲染模式（集成Playwright）
- [ ] 代理池管理与自动轮换
- [ ] 爬虫任务调度与定时执行
- [ ] 指纹数据库持久化存储
- [ ] Web UI 管理面板
- [ ] 更多导出格式（Excel、SQLite）

---

### 🤝 贡献指南

欢迎贡献代码！请遵循以下规范：

1. Fork 本仓库
2. 创建功能分支 (`git checkout -b feat/amazing-feature`)
3. 提交更改 (`git commit -m 'feat: add amazing feature'`)
4. 推送分支 (`git push origin feat/amazing-feature`)
5. 发起 Pull Request

**提交规范**：遵循 Angular 提交规范
- `feat:` 新增功能
- `fix:` 修复问题
- `docs:` 文档更新
- `refactor:` 代码重构
- `test:` 测试相关
- `chore:` 构建/工具相关

---

### 📄 开源协议

本项目基于 [MIT License](LICENSE) 开源。

---

## 繁體中文

### 🎉 專案介紹

**WebGrip** 是一款輕量級自適應網路爬蟲引擎，專為解決爬蟲開發中最令人頭痛的問題——**網站改版導致爬蟲失效**——而設計。

靈感來自於對現代Web爬蟲痛點的深入分析：開發者花費大量時間編寫的爬蟲程式碼，往往因為目標網站一次前端改版就全部失效。WebGrip 透過創新的**元素指紋系統**，為每個目標元素生成多維度的唯一標識，當頁面結構發生變化時，能夠自動重新定位和匹配元素，大幅降低爬蟲維護成本。

#### 🌟 自研差異化亮點

- **元素指紋系統**：為每個目標元素生成5維指紋（標籤路徑+文字特徵+CSS屬性+位置關係+子結構模式），網站改版後自動重新匹配
- **智慧反偵測引擎**：內建14+真實瀏覽器UA池、請求指紋輪換、Referer鏈偽造、人類行為模擬延遲
- **結構變化感知**：自動偵測頁面結構變化並告警，支援指紋自動遷移與模糊匹配
- **鏈式資料管道**：內建文字清洗、去重、欄位重新命名、正則過濾、格式轉換等資料處理管道
- **多格式匯出**：支援JSON、CSV、HTML表格、Markdown表格等多種輸出格式

---

### ✨ 核心特性

| 特性 | 說明 |
|---|---|
| 🧬 **元素指紋** | 5維度指紋生成，支援模糊匹配與自動遷移 |
| 🛡️ **反偵測引擎** | UA輪換、Referer偽造、請求時序模擬、sec-ch-ua頭 |
| 🔍 **多模式提取** | CSS選擇器、容器選擇、連結提取、元資料提取 |
| 🔄 **備用選擇器** | 主選擇器失敗時自動切換備用方案 |
| 🔗 **資料管道** | 清洗、去重、過濾、排序、欄位計算、格式轉換 |
| 📊 **多格式輸出** | JSON、CSV、HTML表格、Markdown表格 |
| ⚡ **三模式抓取** | 靜態抓取、隱身抓取、自適應抓取 |
| 🧪 **完整測試** | 56個單元測試，覆蓋所有核心模組 |

---

### 🚀 快速開始

#### 環境需求

- Python 3.9+
- pip

#### 安裝

```bash
pip install webgrip
```

#### 從原始碼安裝

```bash
git clone https://github.com/gitstq/WebGrip.git
cd WebGrip
pip install -e .
```

#### 基本使用

**1. 抓取網頁**

```bash
webgrip fetch https://example.com --stealth
```

**2. 提取資料**

```bash
webgrip extract https://example.com \
  --selector "title:h1.title" \
  --selector "price:span.price" \
  --container "div.product-item" \
  --format json \
  --output products.json
```

**3. 提取所有連結**

```bash
webgrip links https://example.com --pattern "example\.com" --limit 50
```

**4. 提取頁面元資料**

```bash
webgrip meta https://example.com --stealth
```

**5. 資料管道處理**

```bash
webgrip pipe data.json \
  --clean --dedup \
  --filter-field "price" --filter-pattern "\d+" \
  --sort "price" --sort-reverse \
  --format csv --output cleaned.csv
```

---

### 📖 詳細使用指南

#### Python API 使用

**基礎抓取**

```python
from webgrip.fetcher import StaticFetcher, StealthFetcher, AdaptiveFetcher

# 靜態抓取（最快）
fetcher = StaticFetcher(timeout=30.0)
result = fetcher.fetch("https://example.com")
print(result.status_code)

# 隱身抓取（帶反偵測）
stealth = StealthFetcher(timeout=30.0, delay_range=(1.0, 3.0))
result = stealth.fetch("https://example.com")
```

**自適應資料提取**

```python
fetcher = AdaptiveFetcher(timeout=30.0)

result = fetcher.fetch("https://example.com/products")
ext = fetcher.extract(
    result,
    selectors={
        "name": "h2.product-title",
        "price": "span.price",
        "rating": "div.star-rating",
    },
    container_selector="div.product-card",
    label="products",
)

for item in ext.data:
    print(f"{item['name']}: {item['price']}")
```

**資料管道處理**

```python
from webgrip.pipeline import DataPipeline

pipeline = (
    DataPipeline()
    .input(ext.data)
    .clean_text()
    .deduplicate(by_fields=["name"])
    .filter_by("price", lambda x: float(x.replace("$", "")) > 10)
    .sort_by("price", reverse=True)
    .limit(20)
)

json_output = pipeline.to_json()
csv_output = pipeline.to_csv()
```

---

### 💡 設計思路與迭代規劃

#### 設計理念

WebGrip 的核心設計理念是**讓爬蟲程式碼像指紋一樣持久**。傳統爬蟲依賴CSS選擇器或XPath定位元素，一旦網站改版就需要手動修復。WebGrip 的元素指紋系統透過多維度特徵組合，即使頁面結構變化，仍能透過文字內容、屬性特徵等維度重新定位目標元素。

#### 後續迭代計劃

- [ ] 非同步並發抓取支援
- [ ] JavaScript渲染模式
- [ ] 代理池管理與自動輪換
- [ ] 爬蟲任務排程與定時執行
- [ ] 指紋資料庫持久化儲存
- [ ] Web UI 管理面板

---

### 🤝 貢獻指南

歡迎貢獻程式碼！請遵循 Angular 提交規範：
- `feat:` 新增功能
- `fix:` 修復問題
- `docs:` 文件更新
- `refactor:` 程式碼重構
- `test:` 測試相關

---

### 📄 開源協議

本專案基於 [MIT License](LICENSE) 開源。

---

## English

### 🎉 Introduction

**WebGrip** is a lightweight adaptive web scraping engine designed to solve the most painful problem in web scraping — **scrapers breaking when websites change their layout**.

Inspired by deep analysis of modern web scraping pain points: developers spend significant time writing scraper code, only to have it completely break after a single frontend redesign. WebGrip introduces an innovative **Element Fingerprinting System** that generates multi-dimensional unique identifiers for each target element. When page structure changes, it can automatically relocate and match elements, dramatically reducing scraper maintenance costs.

#### 🌟 Differentiation Highlights

- **Element Fingerprinting**: Generates 5-dimensional fingerprints (tag path + text features + CSS attributes + positional relationships + child structure patterns) for automatic re-matching after site changes
- **Anti-Detection Engine**: Built-in 14+ real browser UA pool, request fingerprint rotation, Referer chain forging, human behavior delay simulation
- **Structure Change Awareness**: Automatically detects page structure changes, supports fingerprint migration and fuzzy matching
- **Chainable Data Pipeline**: Built-in text cleaning, deduplication, field renaming, regex filtering, format conversion
- **Multi-format Export**: JSON, CSV, HTML table, Markdown table

---

### ✨ Core Features

| Feature | Description |
|---|---|
| 🧬 **Element Fingerprinting** | 5-dimensional fingerprint generation with fuzzy matching |
| 🛡️ **Anti-Detection Engine** | UA rotation, Referer forging, timing simulation, sec-ch-ua headers |
| 🔍 **Multi-mode Extraction** | CSS selectors, container selection, link extraction, metadata extraction |
| 🔄 **Fallback Selectors** | Auto-switch to backup selectors when primary ones fail |
| 🔗 **Data Pipeline** | Clean, dedup, filter, sort, compute fields, format conversion |
| 📊 **Multi-format Output** | JSON, CSV, HTML table, Markdown table |
| ⚡ **Three Fetch Modes** | Static, Stealth, Adaptive |
| 🧪 **Full Test Coverage** | 56 unit tests covering all core modules |

---

### 🚀 Quick Start

#### Requirements

- Python 3.9+
- pip

#### Installation

```bash
pip install webgrip
```

#### Install from source

```bash
git clone https://github.com/gitstq/WebGrip.git
cd WebGrip
pip install -e .
```

#### Basic Usage

**1. Fetch a webpage**

```bash
webgrip fetch https://example.com --stealth
```

**2. Extract data**

```bash
webgrip extract https://example.com \
  --selector "title:h1.title" \
  --selector "price:span.price" \
  --container "div.product-item" \
  --format json \
  --output products.json
```

**3. Extract all links**

```bash
webgrip links https://example.com --pattern "example\.com" --limit 50
```

**4. Extract page metadata**

```bash
webgrip meta https://example.com --stealth
```

**5. Pipeline processing**

```bash
webgrip pipe data.json \
  --clean --dedup \
  --filter-field "price" --filter-pattern "\d+" \
  --sort "price" --sort-reverse \
  --format csv --output cleaned.csv
```

---

### 📖 Detailed Usage Guide

#### Python API

**Basic Fetching**

```python
from webgrip.fetcher import StaticFetcher, StealthFetcher, AdaptiveFetcher

# Static fetch (fastest)
fetcher = StaticFetcher(timeout=30.0)
result = fetcher.fetch("https://example.com")
print(result.status_code)

# Stealth fetch (with anti-detection)
stealth = StealthFetcher(timeout=30.0, delay_range=(1.0, 3.0))
result = stealth.fetch("https://example.com")
```

**Adaptive Data Extraction**

```python
fetcher = AdaptiveFetcher(timeout=30.0)

result = fetcher.fetch("https://example.com/products")
ext = fetcher.extract(
    result,
    selectors={
        "name": "h2.product-title",
        "price": "span.price",
        "rating": "div.star-rating",
    },
    container_selector="div.product-card",
    label="products",
)

for item in ext.data:
    print(f"{item['name']}: {item['price']}")

# Export fingerprints for future auto-matching
fingerprints = fetcher.export_fingerprints("products")
```

**Extraction with Fallback Selectors**

```python
ext = fetcher.extract_with_fallback(
    result,
    selectors={"title": "h1.main-title", "desc": "p.description"},
    container_selector="article.post",
    label="posts",
    fallback_selectors={
        "title": ["h1.entry-title", "h2.title"],
        "desc": ["div.content", "div.entry-content"],
    },
)
```

**Data Pipeline Processing**

```python
from webgrip.pipeline import DataPipeline

pipeline = (
    DataPipeline()
    .input(ext.data)
    .clean_text()
    .deduplicate(by_fields=["name"])
    .filter_by("price", lambda x: float(x.replace("$", "")) > 10)
    .extract_field("price", r"\$(\d+\.\d+)", "price_num", group=1)
    .add_computed_field("currency", lambda x: "USD")
    .sort_by("price_num", reverse=True)
    .limit(20)
)

# Multi-format export
json_output = pipeline.to_json()
csv_output = pipeline.to_csv()
md_output = pipeline.to_markdown_table()
html_output = pipeline.to_html_table()
```

**Anti-Detection Engine**

```python
from webgrip.antidetect import AntiDetectionEngine

engine = AntiDetectionEngine(
    rotate_ua=True,
    simulate_delay=True,
    delay_range=(1.0, 3.0),
    forge_referer=True,
)

headers = engine.get_request_headers("https://example.com")
engine.wait()  # 1-3s random delay
print(engine.stats)
```

---

### 💡 Design Philosophy & Roadmap

#### Design Philosophy

WebGrip's core philosophy is to **make scraper code as persistent as fingerprints**. Traditional scrapers rely on CSS selectors or XPath to locate elements, requiring manual fixes when websites redesign. WebGrip's element fingerprinting system uses multi-dimensional feature combinations — even when page structure changes, it can relocate target elements through text content, attribute features, and other dimensions.

#### Tech Stack

- **httpx**: Modern async HTTP client with HTTP/2 support
- **BeautifulSoup + lxml**: Mature HTML parsing combination
- **Rich**: Terminal beautification and progress display
- **Click**: Elegant CLI framework

#### Roadmap

- [ ] Async concurrent fetching support
- [ ] JavaScript rendering mode (Playwright integration)
- [ ] Proxy pool management with auto-rotation
- [ ] Task scheduling and cron execution
- [ ] Fingerprint database persistent storage
- [ ] Web UI management dashboard
- [ ] More export formats (Excel, SQLite)

---

### 🤝 Contributing

Contributions are welcome! Please follow these guidelines:

1. Fork this repository
2. Create a feature branch (`git checkout -b feat/amazing-feature`)
3. Commit your changes (`git commit -m 'feat: add amazing feature'`)
4. Push to the branch (`git push origin feat/amazing-feature`)
5. Open a Pull Request

**Commit Convention**: Follow Angular commit convention
- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation update
- `refactor:` Code refactoring
- `test:` Test related
- `chore:` Build/tooling related

---

### 📄 License

This project is licensed under the [MIT License](LICENSE).
