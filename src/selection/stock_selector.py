#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能选股脚本 - 综合两个分析脚本的结果
对比原始脚本和改进脚本的推荐，找出最佳投资机会
"""

import json
import re
import os
from datetime import datetime
from typing import Dict, List, Tuple

class StockSelector:
    def __init__(self):
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.original_report = os.path.join(project_root, "analysis_report.md")
        self.improved_report = os.path.join(project_root, "analysis_report_improved.md")
        
    def parse_report(self, report_path: str, is_improved: bool = False) -> Dict:
        """解析报告文件，提取股票推荐信息"""
        stocks = {}
        try:
            with open(report_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 分割股票区块
            stock_blocks = re.split(r'---+', content)
            
            for block in stock_blocks:
                if not block.strip():
                    continue
                    
                # 提取股票名称和代码
                name_match = re.search(r'##\s+(.+?)\s+\((.+?)\)', block)
                if not name_match:
                    continue
                    
                name = name_match.group(1).strip()
                code = name_match.group(2).strip()
                
                # 提取评分
                score_match = re.search(r'综合评分.*?[:：]\s*([\d.]+)', block)
                score = float(score_match.group(1)) if score_match else 0.0
                
                # 提取推荐建议
                if is_improved:
                    # 改进脚本的推荐格式
                    rec_match = re.search(r'(?:建议|推荐等级).*?[:：]\s*\*\*(.+?)\*\*', block)
                    recommendation = rec_match.group(1).strip() if rec_match else "观望"
                else:
                    # 原始脚本的推荐格式
                    rec_match = re.search(r'(?:建议|推荐等级).*?[:：]\s*\*\*(.+?)\*\*', block)
                    recommendation = rec_match.group(1).strip() if rec_match else "观望"
                
                # 提取当前价格
                price_match = re.search(r'当前价格.*?[:：]\s*[¥￥]?\s*([\d.]+)', block)
                price = float(price_match.group(1)) if price_match else 0.0
                
                # 提取买入区间
                buy_range_match = re.search(r'建议买入区间.*?[:：]\s*[¥￥]?\s*([\d.]+)\s*~\s*[¥￥]?\s*([\d.]+)', block)
                if buy_range_match:
                    buy_low = float(buy_range_match.group(1))
                    buy_high = float(buy_range_match.group(2))
                else:
                    buy_low = buy_high = 0.0
                
                # 提取止损价
                stop_loss_match = re.search(r'(?:止损价|趋势防守线|止损价格).*?[:：]\s*[¥￥]?\s*([\d.]+)', block)
                stop_loss = float(stop_loss_match.group(1)) if stop_loss_match else 0.0
                
                stocks[code] = {
                    'name': name,
                    'code': code,
                    'score': score,
                    'recommendation': recommendation,
                    'price': price,
                    'buy_low': buy_low,
                    'buy_high': buy_high,
                    'stop_loss': stop_loss,
                    'is_improved': is_improved
                }
                
        except Exception as e:
            print(f"解析报告失败 {report_path}: {e}")
            
        return stocks
    
    def get_recommendation_level(self, recommendation: str) -> int:
        """将推荐建议转换为等级分数"""
        rec_map = {
            "强烈推荐买入": 5,
            "建议关注/买入": 4,
            "建议关注": 4,
            "谨慎持有/观望": 3,
            "观望": 3,
            "风险较大，建议回避": 2,
            "不建议介入": 1,
            "风险过大，强烈回避": 0
        }
        return rec_map.get(recommendation, 0)
    
    def analyze_stocks(self) -> Tuple[List[Dict], List[Dict], List[Dict]]:
        """分析股票，返回三类推荐结果"""
        
        # 解析两个报告
        original_stocks = self.parse_report(self.original_report, False)
        improved_stocks = self.parse_report(self.improved_report, True)
        
        # 找出同时被两个脚本分析的股票
        common_stocks = set(original_stocks.keys()) & set(improved_stocks.keys())
        
        high_confidence = []  # 两个脚本都强烈推荐
        medium_confidence = []  # 一个强烈推荐，一个建议买入
        watch_list = []  # 分歧较大，需要关注
        
        for code in common_stocks:
            orig = original_stocks[code]
            impr = improved_stocks[code]
            
            # 计算推荐等级
            orig_level = self.get_recommendation_level(orig['recommendation'])
            impr_level = self.get_recommendation_level(impr['recommendation'])
            
            # 计算平均评分
            avg_score = (orig['score'] + impr['score']) / 2
            
            # 综合股票信息
            combined_info = {
                'code': code,
                'name': orig['name'],
                'current_price': impr['price'],  # 使用改进脚本的实时价格
                'avg_score': avg_score,
                'orig_score': orig['score'],
                'impr_score': impr['score'],
                'orig_recommendation': orig['recommendation'],
                'impr_recommendation': impr['recommendation'],
                'orig_level': orig_level,
                'impr_level': impr_level,
                'buy_range': f"{impr['buy_low']:.2f} ~ {impr['buy_high']:.2f}",
                'stop_loss': impr['stop_loss'],
                'confidence_level': ''
            }
            
            # 分类推荐
            if orig_level >= 4 and impr_level >= 4:  # 都推荐买入
                if orig_level == 5 and impr_level == 5:  # 都强烈推荐
                    combined_info['confidence_level'] = 'HIGH'
                    high_confidence.append(combined_info)
                else:
                    combined_info['confidence_level'] = 'MEDIUM'
                    medium_confidence.append(combined_info)
            elif orig_level >= 3 and impr_level >= 3:  # 都建议持有/观望
                combined_info['confidence_level'] = 'WATCH'
                watch_list.append(combined_info)
            else:
                combined_info['confidence_level'] = 'WATCH'
                watch_list.append(combined_info)
        
        # 按平均评分排序
        high_confidence.sort(key=lambda x: x['avg_score'], reverse=True)
        medium_confidence.sort(key=lambda x: x['avg_score'], reverse=True)
        watch_list.sort(key=lambda x: x['avg_score'], reverse=True)
        
        return high_confidence, medium_confidence, watch_list
    
    def generate_report(self):
        """生成综合选股报告"""
        high, medium, watch = self.analyze_stocks()
        
        report = []
        report.append("# 🎯 智能选股综合报告")
        report.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"**分析策略**: 综合原始脚本和改进脚本结果")
        report.append("")
        
        # 高置信度推荐
        if high:
            report.append("## 🚀 强烈推荐 (双脚本一致看好)")
            report.append("")
            for stock in high:
                report.append(f"### {stock['name']} ({stock['code']}) ⭐⭐⭐⭐⭐")
                report.append(f"- **当前价格**: {stock['current_price']:.2f}")
                report.append(f"- **平均评分**: {stock['avg_score']:.1f} (原始:{stock['orig_score']}, 改进:{stock['impr_score']})")
                report.append(f"- **原始推荐**: {stock['orig_recommendation']}")
                report.append(f"- **改进推荐**: {stock['impr_recommendation']}")
                report.append(f"- **买入区间**: {stock['buy_range']}")
                report.append(f"- **止损价**: {stock['stop_loss']:.2f}")
                report.append("")
        
        # 中等置信度推荐
        if medium:
            report.append("## 📈 建议关注 (一个强烈推荐，一个建议买入)")
            report.append("")
            for stock in medium:
                report.append(f"### {stock['name']} ({stock['code']}) ⭐⭐⭐⭐")
                report.append(f"- **当前价格**: {stock['current_price']:.2f}")
                report.append(f"- **平均评分**: {stock['avg_score']:.1f} (原始:{stock['orig_score']}, 改进:{stock['impr_score']})")
                report.append(f"- **原始推荐**: {stock['orig_recommendation']}")
                report.append(f"- **改进推荐**: {stock['impr_recommendation']}")
                report.append(f"- **买入区间**: {stock['buy_range']}")
                report.append(f"- **止损价**: {stock['stop_loss']:.2f}")
                report.append("")
        
        # 观望列表
        if watch:
            report.append("## ⏳ 谨慎观望 (两个脚本分歧较大)")
            report.append("")
            for stock in watch:
                report.append(f"### {stock['name']} ({stock['code']}) ⭐⭐")
                report.append(f"- **当前价格**: {stock['current_price']:.2f}")
                report.append(f"- **平均评分**: {stock['avg_score']:.1f} (原始:{stock['orig_score']}, 改进:{stock['impr_score']})")
                report.append(f"- **原始推荐**: {stock['orig_recommendation']}")
                report.append(f"- **改进推荐**: {stock['impr_recommendation']}")
                report.append(f"- **买入区间**: {stock['buy_range']}")
                report.append(f"- **止损价**: {stock['stop_loss']:.2f}")
                report.append("")
        
        # 投资建议
        report.append("## 💡 投资建议")
        report.append("")
        report.append("### 🎯 操作策略")
        report.append("1. **高置信度股票**: 优先考虑，可分配较大仓位")
        report.append("2. **中等置信度股票**: 适度关注，等待更好买点")
        report.append("3. **分歧较大股票**: 谨慎观望，等待技术面进一步确认")
        report.append("")
        report.append("### ⚠️ 风险控制")
        report.append("- 单只股票仓位不超过总资金的20%")
        report.append("- 严格设置止损位，跌破止损立即卖出")
        report.append("- 分批建仓，避免一次性满仓")
        report.append("- 关注大盘环境，系统性风险时降低仓位")
        report.append("")
        report.append("### 📊 注意事项")
        report.append("- 买入价格应在建议区间内，不要追高")
        report.append("- 关注成交量变化，放量突破更可靠")
        report.append("- 结合基本面分析，避免纯技术面操作")
        report.append("- 定期复盘，及时调整策略")
        
        return "\n".join(report)
    
    def save_report(self, filename: str = "stock_selection_report.md"):
        """保存报告到文件"""
        report_content = self.generate_report()
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        filepath = os.path.join(project_root, filename)
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(report_content)
            print(f"✅ 选股报告已保存到: {filepath}")
            return filepath
        except Exception as e:
            print(f"❌ 保存报告失败: {e}")
            return None
    
    def get_top_recommendations(self, count: int = 3) -> List[Dict]:
        """获取最佳推荐股票"""
        high, medium, watch = self.analyze_stocks()
        
        # 合并高置信度和中等置信度
        all_recommendations = high + medium
        
        # 按平均评分排序，取前N个
        all_recommendations.sort(key=lambda x: x['avg_score'], reverse=True)
        
        return all_recommendations[:count]

def main():
    """主函数"""
    print("🚀 启动智能选股系统...")
    print("=" * 50)
    
    # 创建选股器
    selector = StockSelector()
    
    # 检查报告文件是否存在
    if not os.path.exists(selector.original_report):
        print(f"❌ 找不到原始报告: {selector.original_report}")
        print("请先运行原始分析脚本生成报告")
        return
        
    if not os.path.exists(selector.improved_report):
        print(f"❌ 找不到改进报告: {selector.improved_report}")
        print("请先运行改进分析脚本生成报告")
        return
    
    # 分析股票
    print("📊 正在对比分析两个脚本的结果...")
    high, medium, watch = selector.analyze_stocks()
    
    # 显示统计信息
    print(f"📈 分析完成:")
    print(f"   ✅ 强烈推荐 (双脚本一致): {len(high)} 只")
    print(f"   📊 建议关注 (一个推荐): {len(medium)} 只")
    print(f"   ⚠️ 谨慎观望 (分歧较大): {len(watch)} 只")
    print()
    
    # 显示最佳推荐
    top_stocks = selector.get_top_recommendations(5)
    if top_stocks:
        print("🏆 最佳推荐股票 (TOP 5):")
        for i, stock in enumerate(top_stocks, 1):
            confidence = "🚀" if stock['confidence_level'] == 'HIGH' else "📈"
            print(f"   {i}. {confidence} {stock['name']} ({stock['code']})")
            print(f"      评分: {stock['avg_score']:.1f} | 当前价: {stock['current_price']:.2f}")
            print(f"      买入区间: {stock['buy_range']}")
            print()
    
    # 生成并保存完整报告
    print("📝 正在生成详细选股报告...")
    report_file = selector.save_report()
    
    if report_file:
        print("✅ 选股分析完成！")
        print(f"📄 详细报告请查看: {report_file}")
        print()
        print("💡 操作建议:")
        print("   1. 优先考虑强烈推荐的股票")
        print("   2. 在建议买入区间内分批建仓")
        print("   3. 严格设置止损，控制风险")
        print("   4. 关注大盘环境，系统性风险时谨慎操作")

if __name__ == "__main__":
    main()