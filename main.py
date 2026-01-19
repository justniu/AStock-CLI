#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎯 智能股票分析系统 - 统一入口
集成选股、分析、监控、可视化等所有功能
"""

import os
import sys
import argparse
import subprocess

# 项目根目录
project_root = os.path.dirname(os.path.abspath(__file__))

def run_script(script_path: str, args: list = None):
    """运行指定脚本"""
    full_path = os.path.join(project_root, script_path)
    if not os.path.exists(full_path):
        print(f"❌ 脚本不存在: {full_path}")
        return
    
    cmd = [sys.executable]
    
    # 传递 -W ignore 参数，如果当前进程有设置
    if not sys.warnoptions:
        # 默认添加忽略警告，因为用户反馈有 warning
        # 或者检查 sys.argv 是否包含 -W
        pass
    else:
        for opt in sys.warnoptions:
            cmd.append(f"-W{opt}")
            
    # 如果用户在命令行显式传了 -W，sys.warnoptions 会有记录
    # 但如果是 alias python3 -W ignore main.py ...
    # sys.warnoptions 应该是 ['ignore']
    
    cmd.append(full_path)
    if args:
        cmd.extend(args)
        
    try:
        subprocess.run(cmd, cwd=project_root)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"❌ 运行出错: {e}")

def show_menu():
    """显示交互菜单"""
    print("\n" + "="*50)
    print("🚀 智能股票分析系统")
    print("="*50)
    print("1. 📊 实时行情看板 (Market Overview)")
    print("2. 📈 个股K线/分时图 (K-Line & Trend)")
    print("3. 🎯 智能选股推荐 (Smart Selection)")
    print("4. ⚡ 快速选股 (Quick Select)")
    print("5. 🔔 实时盈亏监控 (Profit Monitor)")
    print("6. 📝 运行分析报告 (Run Analysis)")
    print("0. ❌ 退出")
    print("="*50)

def interactive_mode():
    """交互模式"""
    while True:
        show_menu()
        choice = input("\n请输入选项 (0-6): ").strip()
        
        if choice == '0':
            print("👋 再见！")
            break
            
        elif choice == '1':
            run_script("src/visualization/market_overview.py")
            
        elif choice == '2':
            code = input("请输入股票代码 (如 sh600519): ").strip()
            if code:
                mode = input("查看模式 (1:日K线 2:分时图): ").strip()
                args = [code]
                if mode == '2':
                    args.append("--trend")
                run_script("src/visualization/stock_kline.py", args)
                
        elif choice == '3':
            # 调用原 stock_system.py 的逻辑，或者直接集成
            # 这里简单起见，如果 stock_system.py 还存在则调用，否则调用新的逻辑
            # 由于我们将逐步废弃 stock_system.py，这里直接调用选股脚本
            print("\n正在运行智能选股分析...")
            run_script("src/analysis/stock_analyzer_improved.py")
            run_script("src/selection/stock_selector.py")
            
        elif choice == '4':
            num = input("推荐数量 (默认3): ").strip()
            args = [num] if num else []
            run_script("src/selection/quick_select.py", args)
            
        elif choice == '5':
            run_script("profit_loss_monitor.py")
            
        elif choice == '6':
            print("正在运行全量分析...")
            run_script("src/analysis/stock_analyzer.py")
            run_script("src/analysis/stock_analyzer_improved.py")
            print("✅ 分析完成")
            
        else:
            print("❌ 无效选项")
        
        input("\n按回车键继续...")

def main():
    parser = argparse.ArgumentParser(description='智能股票分析系统统一入口')
    
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    # 子命令: market
    parser_market = subparsers.add_parser('market', help='实时行情看板')
    parser_market.add_argument('-c', '--config', help='指定配置文件路径')
    
    # 子命令: kline
    parser_kline = subparsers.add_parser('kline', help='个股K线/分时图')
    parser_kline.add_argument('code', help='股票代码')
    parser_kline.add_argument('-t', '--trend', action='store_true', help='查看分时图')
    parser_kline.add_argument('-f', '--freq', choices=['1d', '60m'], help='K线频率 (默认: 1d)')
    parser_kline.add_argument('-n', '--num', type=int, help='K线数量 (默认: 20)')
    parser_kline.add_argument('-w', '--width', type=int, help='绘图宽度')
    
    # 子命令: select
    parser_select = subparsers.add_parser('select', help='快速选股')
    parser_select.add_argument('-n', '--num', type=int, default=3, help='推荐数量')
    
    # 子命令: monitor
    parser_monitor = subparsers.add_parser('monitor', help='启动盈亏监控')
    parser_monitor.add_argument('-c', '--config', help='指定配置文件路径')
    
    args = parser.parse_args()
    
    if args.command == 'market':
        cmd_args = []
        if args.config:
            cmd_args.extend(['-c', args.config])
        run_script("src/visualization/market_overview.py", cmd_args)
    elif args.command == 'kline':
        cmd_args = [args.code]
        if args.trend:
            cmd_args.append("--trend")
        if args.freq:
            cmd_args.extend(['-f', args.freq])
        if args.num:
            cmd_args.extend(['-n', str(args.num)])
        if args.width:
            cmd_args.extend(['-w', str(args.width)])
            
        run_script("src/visualization/stock_kline.py", cmd_args)
    elif args.command == 'select':
        run_script("src/selection/quick_select.py", [str(args.num)])
    elif args.command == 'monitor':
        cmd_args = []
        if args.config:
            cmd_args.extend(['-c', args.config])
        run_script("profit_loss_monitor.py", cmd_args)
    else:
        # 无参数时进入交互模式
        interactive_mode()

if __name__ == '__main__':
    main()
