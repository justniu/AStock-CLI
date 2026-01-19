# 📈 AStock-CLI: Intelligent Stock Analysis & Monitoring System

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/downloads/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](http://makeapullrequest.com)

[English](README_EN.md) | [中文](README.md)

**AStock-CLI** is a Python-based command-line tool for stock analysis, integrating real-time market monitoring, technical indicator analysis, intelligent stock selection strategies, and real-time profit/loss alerts. It aims to provide a lightweight and efficient decision-support tool for individual investors.

## ✨ Key Features

*   **📊 Real-time Market Dashboard**: View market indices and stock quotes directly in the terminal.
*   **📈 Professional K-Line Charts**: Supports Daily, Weekly, Monthly K-lines and Intraday charts, with built-in MACD, RSI, KDJ indicators.
*   **🎯 Intelligent Selection**: Automatically screens potential stocks based on multi-factor models (Trend, Momentum, Volume, etc.).
*   **⚡ Quick Screening**: Provides a quick selection mode to rapidly locate targets based on core indicators.
*   **🔔 Profit/Loss Monitoring**: Real-time monitoring of portfolio performance with support for **PushPlus**, **DingTalk**, **Feishu**, **WeCom** notifications.
*   **📝 Strategy Backtesting**: Built-in simple backtesting framework to verify historical performance of strategies.

## 📸 Screenshots

### 📈 K-Line Mode (Daily)
![K-Line Demo](docs/images/kline_demo.png)

### 📉 Intraday Trend Mode
![Trend Demo](docs/images/trend_demo.png)

## 🚀 Quick Start

### 1. Requirements

*   Python 3.8 or higher
*   pip package manager

### 2. Installation

```bash
git clone https://github.com/yourusername/AStock-CLI.git
cd AStock-CLI
pip install -r requirements.txt
```

### 3. Configuration

Copy the example configuration file and modify it:

```bash
cp config.example.json config.json
```

Edit `config.json` to configure your stock pool and notification channels:

```json
{
    "stocks": [
        {
            "code": "sh600519",
            "name": "Kweichow Moutai",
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
> ⚠️ **Note**: `config.json` contains sensitive information. Do not commit it to public repositories.

### 4. Usage

#### Interactive Mode (Recommended)

Run `main.py` directly to enter the interactive menu:

```bash
python main.py
```

Select features from the menu:
1. 📊 Real-time Market Overview
2. 📈 Stock K-Line/Trend
3. 🎯 Smart Selection
4. ⚡ Quick Select
5. 🔔 Profit Monitor
6. 📝 Run Analysis Report

#### Command Line Mode

Supports running specific functions via arguments:

```bash
# View real-time market
python main.py market

# View stock daily K-line
python main.py kline sh600519

# View stock intraday trend (with MACD)
python main.py kline sh600519 --trend

# Quick select (top 5)
python main.py select -n 5

# Start monitor
python main.py monitor
```

## 📂 Project Structure

```
AStock-CLI/
├── src/
│   ├── analysis/          # Core analysis & backtesting logic
│   ├── libs/              # Third-party libraries (Ashare, MyTT)
│   ├── monitoring/        # Real-time monitoring module
│   ├── selection/         # Stock selection strategy module
│   ├── visualization/     # Terminal visualization module
│   └── utils/             # Utilities (Notifier, etc.)
├── data/                  # Data storage
├── tests/                 # Test cases
├── main.py                # Unified entry point
├── config.json            # Configuration file (Create manually)
└── requirements.txt       # Project dependencies
```

## 🤝 Acknowledgements

This project makes use of the following excellent open-source projects:

*   **[Ashare](https://github.com/mpquant/Ashare)**: A minimalist stock market data fetching library.
*   **[MyTT](https://github.com/mpquant/MyTT)**: A minimalist Python implementation of Tongda/Flush technical indicators.

## 📄 License

This project is licensed under the [MIT License](LICENSE).

## ⚠️ Disclaimer

*   This tool is for technical research and learning purposes only. **It does not constitute any investment advice.**
*   The stock market involves risks. Investment should be made with caution. The author is not responsible for any investment losses incurred by using this tool.
