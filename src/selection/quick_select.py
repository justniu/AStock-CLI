#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎯 快速选股脚本 - 直接给出最佳建议
适合想要快速获取推荐的用户
"""

import os
import sys
from datetime import datetime

# 确保项目根目录在 sys.path 中
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.selection.stock_selector import StockSelector

def quick_select(top_n: int = 3):
    """快速选股，直接返回最佳推荐"""
    print("🚀 快速选股系统启动...")
    print("-" * 50)
    
    try:
        # 创建选股器
        selector = StockSelector()
        
        # 检查报告文件
        missing_reports = []
        if not os.path.exists(selector.original_report):
            missing_reports.append("src/analysis/stock_analyzer.py")
        if not os.path.exists(selector.improved_report):
            missing_reports.append("src/analysis/stock_analyzer_improved.py")
            
        if missing_reports:
            print("⚠️ 未找到最新的分析报告，正在自动运行分析脚本...")
            import subprocess
            
            for script in missing_reports:
                print(f"📊 正在运行 {script} ...")
                script_path = os.path.join(project_root, script)
                try:
                    result = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
                    if result.returncode != 0:
                        print(f"❌ 运行失败: {result.stderr}")
                        return False
                    print("✅ 分析完成")
                except Exception as e:
                    print(f"❌ 执行异常: {e}")
                    return False
            print("-" * 50)
        
        # 获取最佳推荐
        top_stocks = selector.get_top_recommendations(top_n)
        
        if not top_stocks:
            print("⚠️ 暂无可推荐的股票")
            return False
        
        print(f"🏆 今日最佳推荐 (TOP {len(top_stocks)}):")
        print()
        
        for i, stock in enumerate(top_stocks, 1):
            confidence_icon = "🚀" if stock['confidence_level'] == 'HIGH' else "📈"
            
            print(f"{i}. {confidence_icon} {stock['name']} ({stock['code']})")
            print(f"   💰 当前价格: {stock['current_price']:.2f}元")
            print(f"   ⭐ 综合评分: {stock['avg_score']:.1f}/10")
            print(f"   📊 原始评分: {stock['orig_score']} | 改进评分: {stock['impr_score']}")
            print(f"   🎯 买入区间: {stock['buy_range']}")
            print(f"   ⚠️ 止损价格: {stock['stop_loss']:.2f}元")
            
            # 计算预期收益和风险
            buy_low, buy_high = map(float, stock['buy_range'].split(' ~ '))
            # 预期收益计算逻辑优化：
            # 如果当前价格高于买入区间上限，说明已经涨上去了，短期追高风险大，显示负收益是合理的，提示回撤空间
            # 如果当前价格在区间内，预期收益是到区间上限的空间
            # 如果当前价格低于区间下限，预期收益是到区间下限的空间（补涨）
            
            if stock['current_price'] > buy_high:
                 # 当前价 > 建议买入上限：显示偏离度
                 deviation = (stock['current_price'] - buy_high) / buy_high * 100
                 expected_return_desc = f"当前价格高于买入上限 {deviation:.1f}%，建议等待回调"
            else:
                 # 计算到目标价（假设以买入上限为短线目标）的收益
                 # 这里简单以买入区间上限作为第一止盈目标位来展示空间
                 potential = (buy_high - stock['current_price']) / stock['current_price'] * 100
                 expected_return_desc = f"{potential:.1f}% (若回升至买入上限)"

            risk = (stock['current_price'] - stock['stop_loss']) / stock['current_price'] * 100
            
            risk_desc = f"{risk:.1f}% (若触及止损线)"
            if risk > 10:
                risk_desc += " ⚠️ 风险偏高，请轻仓"
            
            print(f"   📈 预期空间: {expected_return_desc}")
            print(f"   🛡️ 止损风险: {risk_desc}")
            print()
        
        # 生成精简版报告
        print("� 正在生成精简版报告...")
        report_file = os.path.join(project_root, "quick_select_report.md")
        
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(f"# 🏆 快速选股报告 (TOP {len(top_stocks)})\n\n")
            f.write(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"**筛选标准**: 综合评分前 {len(top_stocks)} 名\n\n")
            f.write("---\n\n")
            
            for i, stock in enumerate(top_stocks, 1):
                confidence_icon = "🚀" if stock['confidence_level'] == 'HIGH' else "📈"
                f.write(f"## {i}. {confidence_icon} {stock['name']} ({stock['code']})\n\n")
                f.write(f"- **当前价格**: {stock['current_price']:.2f}\n")
                f.write(f"- **综合评分**: {stock['avg_score']:.1f} (原始:{stock['orig_score']}, 改进:{stock['impr_score']})\n")
                f.write(f"- **买入区间**: {stock['buy_range']}\n")
                f.write(f"- **止损价格**: {stock['stop_loss']:.2f}\n\n")
                
                # 计算收益风险
                buy_low, buy_high = map(float, stock['buy_range'].split(' ~ '))
                
                if stock['current_price'] > buy_high:
                     deviation = (stock['current_price'] - buy_high) / buy_high * 100
                     expected_return_desc = f"当前价格高于买入上限 {deviation:.1f}%，建议等待回调"
                else:
                     potential = (buy_high - stock['current_price']) / stock['current_price'] * 100
                     expected_return_desc = f"{potential:.1f}% (若回升至买入上限)"

                risk = (stock['current_price'] - stock['stop_loss']) / stock['current_price'] * 100
                
                risk_desc = f"{risk:.1f}% (若触及止损线)"
                if risk > 10:
                    risk_desc += " ⚠️ 风险偏高，请轻仓"
                
                f.write(f"### 📊 盈亏分析\n")
                f.write(f"- 📈 **预期空间**: {expected_return_desc}\n")
                f.write(f"- 🛡️ **止损风险**: {risk_desc}\n\n")
                
                # 添加推荐理由摘要
                f.write(f"### 💡 推荐理由\n")
                if stock['confidence_level'] == 'HIGH':
                    f.write("- **双重确认**: 原始策略与改进策略均给出高评分\n")
                else:
                    f.write("- **趋势向好**: 综合技术指标表现优秀\n")
                f.write("---\n\n")
            
            f.write("## 💡 操作建议\n\n")
            f.write("1. 优先考虑 🚀 标记的股票\n")
            f.write("2. 严格执行止损策略\n")
            f.write("3. 仅供参考，不构成投资建议\n")

        print(f"✅ 精简报告已生成: {report_file}")
        
        return True
        
    except Exception as e:
        print(f"❌ 选股失败: {e}")
        return False

def show_usage():
    """显示使用方法"""
    print("""
🎯 快速选股脚本使用方法:

1. 基本用法:
   python3 quick_select.py
   
2. 指定推荐数量:
   python3 quick_select.py 5
   
3. 如果报告不存在，先运行:
   python3 stock_analyzer.py
   python3 stock_analyzer_improved.py
   
📋 注意事项:
   • 确保两个分析脚本都已运行并生成报告
   • 推荐在交易时间内运行以获得最新价格
   • 仅供参考，投资有风险，决策需谨慎
""")

if __name__ == "__main__":
    # 解析命令行参数
    if len(sys.argv) > 1:
        if sys.argv[1] in ['-h', '--help', 'help']:
            show_usage()
            sys.exit(0)
        
        try:
            top_n = int(sys.argv[1])
            if top_n <= 0 or top_n > 10:
                print("❌ 推荐数量应在1-10之间")
                sys.exit(1)
        except ValueError:
            print("❌ 无效的推荐数量")
            sys.exit(1)
    else:
        top_n = 3  # 默认推荐3只
    
    # 运行快速选股
    success = quick_select(top_n)
    
    if not success:
        print("\n💡 建议:")
        print("   1. 先运行: python3 stock_analyzer.py")
        print("   2. 再运行: python3 stock_analyzer_improved.py")
        print("   3. 最后运行: python3 quick_select.py")
        sys.exit(1)
    
    sys.exit(0)