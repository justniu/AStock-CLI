# -*- coding: utf-8 -*-
import json
import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# 确保项目根目录在 sys.path 中
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.libs.Ashare import get_price
from src.libs.MyTT import *

class StockBacktest:
    """股票策略回测验证"""
    
    def __init__(self):
        self.results = []
        self.trades = []
        
    def backtest_strategy(self, code, start_date=None, end_date=None, initial_capital=100000):
        """
        回测单只股票策略
        """
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        try:
            # 获取历史数据 - 使用count参数而不是日期范围
            df = get_price(code, frequency='1d', count=250)
            
            if df.empty or len(df) < 60:
                return None
            
            # 计算技术指标
            CLOSE = df.close.values
            HIGH = df.high.values
            LOW = df.low.values
            
            MA5 = MA(CLOSE, 5)
            MA10 = MA(CLOSE, 10)
            MA20 = MA(CLOSE, 20)
            MA60 = MA(CLOSE, 60)
            
            DIF, DEA, MACD_VAL = MACD(CLOSE)
            K, D, J = KDJ(CLOSE, HIGH, LOW)
            RSI = self._safe_rsi(CLOSE, 12)
            
            # 回测逻辑
            position = 0
            cash = initial_capital
            portfolio_value = []
            signals = []
            
            for i in range(60, len(df)):
                current_price = CLOSE[i]
                current_date = df.index[i]
                
                # 计算评分 (使用改进的评分逻辑)
                score = self._calculate_backtest_score(
                    CLOSE[i], MA5[i], MA10[i], MA20[i], MA60[i],
                    DIF[i], DEA[i], MACD_VAL[i], K[i], D[i], J[i], RSI[i]
                )
                
                # 交易信号
                signal = self._generate_signal(score, position, current_price, MA20[i])
                
                if signal == 'BUY' and position == 0:
                    shares = int(cash / current_price / 100) * 100  # 整手买入
                    if shares > 0:
                        position = shares
                        cash -= shares * current_price
                        self.trades.append({
                            'code': code,
                            'date': current_date,
                            'action': 'BUY',
                            'price': current_price,
                            'shares': shares,
                            'value': shares * current_price,
                            'score': score
                        })
                        
                elif signal == 'SELL' and position > 0:
                    cash += position * current_price
                    self.trades.append({
                        'code': code,
                        'date': current_date,
                        'action': 'SELL',
                        'price': current_price,
                        'shares': position,
                        'value': position * current_price,
                        'score': score,
                        'profit': (current_price - self.trades[-1]['price']) * position
                    })
                    position = 0
                
                # 计算组合价值
                total_value = cash + position * current_price
                portfolio_value.append(total_value)
                signals.append({
                    'date': current_date,
                    'price': current_price,
                    'score': score,
                    'signal': signal,
                    'portfolio_value': total_value
                })
            
            # 计算回测指标
            final_value = portfolio_value[-1] if portfolio_value else initial_capital
            total_return = (final_value - initial_capital) / initial_capital * 100
            
            # 计算最大回撤
            max_drawdown = self._calculate_max_drawdown(portfolio_value)
            
            # 计算胜率
            win_rate = self._calculate_win_rate(code)
            
            return {
                'code': code,
                'start_date': start_date,
                'end_date': end_date,
                'initial_capital': initial_capital,
                'final_value': final_value,
                'total_return': total_return,
                'max_drawdown': max_drawdown,
                'win_rate': win_rate,
                'trade_count': len([t for t in self.trades if t['code'] == code]),
                'signals': signals
            }
            
        except Exception as e:
            print(f"回测失败 {code}: {e}")
            return None
    
    def _safe_rsi(self, data, period):
        """安全的RSI计算"""
        try:
            rsi = RSI(data, period)
            if isinstance(rsi, pd.Series):
                rsi = rsi.values
            return rsi
        except:
            return np.full(len(data), np.nan)
    
    def _calculate_backtest_score(self, close, ma5, ma10, ma20, ma60, dif, dea, macd, k, d, j, rsi):
        """回测用的评分逻辑"""
        score = 0
        
        # 趋势分析
        if close > ma20:
            score += 1
        if ma5 > ma10 > ma20:
            score += 2
        if ma20 > ma60:
            score += 1
            
        # 动量分析
        if dif > dea and macd > 0:
            score += 2
        if dif > 0 and dea > 0:
            score += 1
        if 30 <= rsi <= 70:
            score += 1
        if k > d:
            score += 1
            
        return min(score, 10)  # 限制最高10分
    
    def _generate_signal(self, score, position, current_price, ma20):
        """生成交易信号"""
        if score >= 7 and position == 0:
            return 'BUY'
        elif score <= 3 and position > 0:
            return 'SELL'
        else:
            return 'HOLD'
    
    def _calculate_max_drawdown(self, portfolio_values):
        """计算最大回撤"""
        if not portfolio_values:
            return 0
            
        peak = portfolio_values[0]
        max_drawdown = 0
        
        for value in portfolio_values:
            if value > peak:
                peak = value
            drawdown = (peak - value) / peak * 100
            max_drawdown = max(max_drawdown, drawdown)
            
        return max_drawdown
    
    def _calculate_win_rate(self, code):
        """计算胜率"""
        trades = [t for t in self.trades if t['code'] == code and t['action'] == 'SELL']
        if not trades:
            return 0
            
        wins = sum(1 for t in trades if t.get('profit', 0) > 0)
        return wins / len(trades) * 100
    
    def batch_backtest(self, stocks):
        """批量回测"""
        print("开始批量回测...")
        results = []
        
        for stock in stocks:
            code = stock['code']
            name = stock['name']
            print(f"回测 {name}({code})...")
            
            result = self.backtest_strategy(code)
            if result:
                results.append(result)
        
        return results
    
    def generate_backtest_report(self, results):
        """生成回测报告"""
        if not results:
            return "回测结果为空"
        
        # 计算总体指标
        total_return = np.mean([r['total_return'] for r in results])
        max_drawdown = np.mean([r['max_drawdown'] for r in results])
        win_rate = np.mean([r['win_rate'] for r in results])
        
        # 分组统计
        profitable_stocks = [r for r in results if r['total_return'] > 0]
        loss_stocks = [r for r in results if r['total_return'] <= 0]
        
        report_lines = []
        report_lines.append("# 📊 策略回测报告")
        report_lines.append(f"**回测时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"**回测股票数量**: {len(results)}")
        report_lines.append(f"**平均收益率**: {total_return:.2f}%")
        report_lines.append(f"**平均最大回撤**: {max_drawdown:.2f}%")
        report_lines.append(f"**平均胜率**: {win_rate:.1f}%")
        report_lines.append(f"**盈利股票数量**: {len(profitable_stocks)}")
        report_lines.append(f"**亏损股票数量**: {len(loss_stocks)}")
        
        # 最佳和最差表现
        best_stock = max(results, key=lambda x: x['total_return'])
        worst_stock = min(results, key=lambda x: x['total_return'])
        
        report_lines.append(f"\n## 🏆 最佳表现")
        report_lines.append(f"- **股票**: {best_stock['code']}")
        report_lines.append(f"- **收益率**: {best_stock['total_return']:.2f}%")
        report_lines.append(f"- **最大回撤**: {best_stock['max_drawdown']:.2f}%")
        report_lines.append(f"- **交易次数**: {best_stock['trade_count']}")
        
        report_lines.append(f"\n## ⚠️ 最差表现")
        report_lines.append(f"- **股票**: {worst_stock['code']}")
        report_lines.append(f"- **收益率**: {worst_stock['total_return']:.2f}%")
        report_lines.append(f"- **最大回撤**: {worst_stock['max_drawdown']:.2f}%")
        report_lines.append(f"- **交易次数**: {worst_stock['trade_count']}")
        
        # 详细结果
        report_lines.append("\n## 📈 详细回测结果")
        report_lines.append("| 股票代码 | 收益率(%) | 最大回撤(%) | 胜率(%) | 交易次数 |")
        report_lines.append("|----------|-----------|-------------|---------|----------|")
        
        for result in sorted(results, key=lambda x: x['total_return'], reverse=True):
            report_lines.append(f"| {result['code']} | {result['total_return']:.2f} | {result['max_drawdown']:.2f} | {result['win_rate']:.1f} | {result['trade_count']} |")
        
        # 策略评价
        report_lines.append("\n## 💡 策略评价")
        if total_return > 10:
            report_lines.append("- ✅ 策略表现优秀，收益率超过10%")
        elif total_return > 0:
            report_lines.append("- ⚠️ 策略表现一般，有正收益但不够理想")
        else:
            report_lines.append("- ❌ 策略表现不佳，需要优化")
            
        if max_drawdown < 10:
            report_lines.append("- ✅ 最大回撤控制良好，风险可控")
        elif max_drawdown < 20:
            report_lines.append("- ⚠️ 最大回撤适中，需要注意风险")
        else:
            report_lines.append("- ❌ 最大回撤过大，风险较高")
            
        if win_rate > 60:
            report_lines.append("- ✅ 胜率较高，策略稳定性好")
        elif win_rate > 40:
            report_lines.append("- ⚠️ 胜率一般，需要改进")
        else:
            report_lines.append("- ❌ 胜率偏低，策略需要重新设计")
        
        report_lines.append("\n## 📝 免责声明")
        report_lines.append("- 回测结果基于历史数据，不代表未来表现")
        report_lines.append("- 实际交易中可能存在滑点、手续费等因素")
        report_lines.append("- 建议结合其他分析方法综合判断")
        
        return "\n".join(report_lines)

if __name__ == "__main__":
    # 示例回测
    backtest = StockBacktest()
    
    # 回测几只股票
    test_stocks = [
        {'code': 'sh600519', 'name': '贵州茅台'},
        {'code': 'sz000858', 'name': '五粮液'},
        {'code': 'sz000034', 'name': '神州数码'}
    ]
    
    results = backtest.batch_backtest(test_stocks)
    report = backtest.generate_backtest_report(results)
    
    # 保存报告
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    output_file = os.path.join(project_root, 'backtest_report.md')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"回测完成！报告已保存: {output_file}")
    print(report)