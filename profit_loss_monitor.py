# -*- coding: utf-8 -*-
"""
股票监控脚本入口
功能：
1. 监控股票盈亏
2. 监控技术指标 (MACD, RSI, MA)
3. 多渠道推送 (PushPlus, 钉钉, 飞书, 企业微信)
"""
import os
import sys
import argparse

# 确保项目根目录在 sys.path 中
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.monitoring.stock_watcher import StockMonitor

def main():
    parser = argparse.ArgumentParser(description='股票盈亏监控')
    parser.add_argument('-c', '--config', help='指定配置文件路径')
    args = parser.parse_args()

    try:
        # 实例化监控器并运行
        # 指向根目录下的 config.json 或用户指定的配置
        if args.config:
            config_path = args.config
        else:
            config_path = os.path.join(project_root, 'config.json')
            
        monitor = StockMonitor(config_path=config_path)
        monitor.run()
    except Exception as e:
        print(f"[error] Program run error: {e}")

if __name__ == '__main__':
    main()
