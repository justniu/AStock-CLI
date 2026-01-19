# 📈 AStock-CLI: 智能股票分析与监控系统

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/downloads/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](http://makeapullrequest.com)

[English](README_EN.md) | [中文](README.md)

**AStock-CLI** 是一个基于 Python 的命令行股票分析工具，集成了实时行情监控、技术指标分析、智能选股策略以及盈亏实时提醒等功能。旨在为个人投资者提供轻量、高效的辅助决策工具。

## ✨ 主要特性

*   **📊 实时行情看板**: 终端内实时查看大盘指数及个股行情。
*   **📈 专业 K 线图**: 支持日 K、周 K、月 K 及分时图，内置 MACD, RSI, KDJ 等技术指标。
*   **🎯 智能选股**: 基于多因子模型（趋势、动量、成交量等）自动筛选潜力个股。
*   **⚡ 快速筛选**: 提供快速选股模式，基于核心指标快速定位目标。
*   **🔔 盈亏监控**: 实时监控持仓盈亏，支持 **PushPlus**, **钉钉**, **飞书**, **企业微信** 等多渠道消息推送。
*   **📝 策略回测**: 内置简单的回测框架，验证策略的历史表现。

## � 运行截图

### 📈 K 线模式 (日线)
![K-Line Demo](docs/images/kline_demo.png)

### 📉 分时图模式 (包含趋势)
![Trend Demo](docs/images/trend_demo.png)

## �🚀 快速开始

### 1. 环境要求

*   Python 3.8 或更高版本
*   pip 包管理器

### 2. 安装

```bash
git clone https://github.com/yourusername/AStock-CLI.git
cd AStock-CLI
pip install -r requirements.txt
```

### 3. 配置

复制示例配置文件并进行修改：

```bash
cp config.example.json config.json
```

编辑 `config.json`，配置你的关注股票池和消息推送渠道：

```json
{
    "stocks": [
        {
            "code": "sh600519",
            "name": "贵州茅台",
            "cost": 1800.00
        }
    ],
    "push": {
        "pushplus": {
            "enabled": true,
            "token": "YOUR_PUSHPLUS_TOKEN"
        }
    }
}
```
> ⚠️ **注意**: `config.json` 包含敏感信息，请勿将其提交到公共仓库。

### 4. 使用方法

#### 交互模式 (推荐)

直接运行 `main.py` 进入交互式菜单：

```bash
python main.py
```

根据提示选择功能：
1. 📊 实时行情看板
2. 📈 个股 K 线/分时图
3. 🎯 智能选股推荐
4. ⚡ 快速选股
5. 🔔 实时盈亏监控
6. 📝 运行分析报告

#### 命令行模式

支持直接通过参数运行特定功能：

```bash
# 查看实时行情
python main.py market

# 查看个股日 K 线
python main.py kline sh600519

# 查看个股分时图 (包含趋势)
python main.py kline sh600519 --trend

# 快速选股 (返回前 5 名)
python main.py select -n 5

# 启动盈亏监控
python main.py monitor
```

## 📂 项目结构

```
AStock-CLI/
├── src/
│   ├── analysis/          # 分析与回测核心逻辑
│   ├── libs/              # 第三方库封装 (Ashare, MyTT)
│   ├── monitoring/        # 实时监控模块
│   ├── selection/         # 选股策略模块
│   ├── visualization/     # 终端可视化模块
│   └── utils/             # 工具函数 (消息推送等)
├── data/                  # 数据存储目录
├── tests/                 # 测试用例
├── main.py                # 程序统一入口
├── config.json            # 配置文件 (需自行创建)
└── requirements.txt       # 项目依赖
```

## 🤝 致谢

本项目引用了以下优秀的开源项目，特此感谢：

*   **[Ashare](https://github.com/mpquant/Ashare)**: 极简股票行情数据获取库。
*   **[MyTT](https://github.com/mpquant/MyTT)**: 极简 Python 版通达信/同花顺技术指标库。

## 📄 许可证

本项目采用 [MIT License](LICENSE) 开源许可证。

## ⚠️ 免责声明

*   本工具仅供技术研究和学习使用，**不构成任何投资建议**。
*   股市有风险，入市需谨慎。作者不对使用本工具产生的任何投资损益负责。
