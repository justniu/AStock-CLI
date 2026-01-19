# -*- coding: utf-8 -*-
import json
import os
import sys
import pandas as pd
import time
import requests
from datetime import datetime
# 确保项目根目录在 sys.path 中
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.libs.Ashare import get_price
from src.libs.MyTT import *

class StockAnalyzer:
    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(project_root, 'config.json')
        
        self.config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
        else:
            print(f"[error] Config file not found: {config_path}")

    @property
    def candidates(self):
        return self.config.get('candidates', [])

    def get_realtime_data(self, code):
        try:
            url = f'http://qt.gtimg.cn/q={code}'
            res = requests.get(url, timeout=3)
            if res.status_code != 200:
                return None
            
            content = res.text
            if not content or '=' not in content:
                return None
            
            data_str = content.split('=')[1].strip('"').strip(';')
            data = data_str.split('~')
            
            if len(data) < 35:
                return None
                
            return {
                'name': data[1],
                'code': code,
                'close': float(data[3]),
                'prev_close': float(data[4]),
                'open': float(data[5]),
                'volume': float(data[6]) * 100,
                'high': float(data[33]),
                'low': float(data[34]),
                'date': data[30][:8],
                'time': data[30]
            }
        except Exception as e:
            print(f"[warning] Get realtime data failed for {code}: {e}")
            return None

    def calculate_indicators(self, df):
        try:
            required_cols = {"close", "open", "high", "low", "volume"}
            if not required_cols.issubset(set(df.columns)):
                return {}

            CLOSE = df.close.values
            OPEN = df.open.values
            HIGH = df.high.values
            LOW = df.low.values
            VOL = df.volume.values

            # MA
            MA5 = MA(CLOSE, 5)
            MA10 = MA(CLOSE, 10)
            MA20 = MA(CLOSE, 20)
            MA60 = MA(CLOSE, 60)

            # MACD
            DIF, DEA, MACD_VAL = MACD(CLOSE)

            # KDJ
            K, D, J = KDJ(CLOSE, HIGH, LOW)

            # RSI
            RSI_VAL = RSI(CLOSE, 12)
            if isinstance(RSI_VAL, pd.Series):
                RSI_VAL = RSI_VAL.values

            return {
                'CLOSE': CLOSE,
                'MA5': MA5, 'MA10': MA10, 'MA20': MA20, 'MA60': MA60,
                'DIF': DIF, 'DEA': DEA, 'MACD': MACD_VAL,
                'K': K, 'D': D, 'J': J,
                'RSI': RSI_VAL
            }
        except Exception as e:
            print(f"[error] Indicator calculation failed: {e}")
            return {}

    def _get_last_trading_date(self, df):
        date_col = None
        if "day" in df.columns:
            date_col = "day"
        elif "time" in df.columns:
            date_col = "time"

        if date_col is not None:
            try:
                return pd.to_datetime(df[date_col].iloc[-1])
            except Exception:
                return None

        try:
            idx = df.index[-1]
            if isinstance(idx, (pd.Timestamp, datetime)):
                return pd.to_datetime(idx)
            return pd.to_datetime(idx)
        except Exception:
            return None

    def _merge_realtime_to_df(self, df, rt_data):
        if not rt_data:
            return df

        rt_date_str = rt_data.get("date")
        if not rt_date_str:
            return df

        try:
            rt_day = pd.to_datetime(rt_date_str)
        except Exception:
            return df

        last_day = self._get_last_trading_date(df)
        if last_day is None:
            return df

        new_row = {
            "open": rt_data.get("open"),
            "close": rt_data.get("close"),
            "high": rt_data.get("high"),
            "low": rt_data.get("low"),
            "volume": rt_data.get("volume"),
        }

        date_col = None
        if "day" in df.columns:
            date_col = "day"
        elif "time" in df.columns:
            date_col = "time"

        if date_col is not None:
            rt_key = rt_day.strftime("%Y-%m-%d")
            last_key = pd.to_datetime(df[date_col].iloc[-1]).strftime("%Y-%m-%d")

            if last_key == rt_key:
                for col, val in new_row.items():
                    if col in df.columns and val is not None:
                        df.iloc[-1, df.columns.get_loc(col)] = val
                return df

            if last_key < rt_key:
                append_row = dict(new_row)
                append_row[date_col] = rt_day
                df = pd.concat([df, pd.DataFrame([append_row])], ignore_index=True)
                return df

            return df

        try:
            rt_key = rt_day.strftime("%Y-%m-%d")
            last_key = pd.to_datetime(last_day).strftime("%Y-%m-%d")
            if last_key == rt_key:
                for col, val in new_row.items():
                    if col in df.columns and val is not None:
                        df.iloc[-1, df.columns.get_loc(col)] = val
                return df

            if last_key < rt_key:
                append_df = pd.DataFrame([new_row], index=[rt_day])
                df = pd.concat([df, append_df])
                return df
        except Exception:
            return df

        return df

    def analyze_stock(self, stock):
        code = stock['code']
        name = stock['name']
        
        df = get_price(code, frequency='1d', count=120)
        if df.empty:
            return None

        rt_data = self.get_realtime_data(code)
        try:
            df = self._merge_realtime_to_df(df, rt_data)
        except Exception as e:
            print(f"[warning] Merge realtime data failed: {e}")

        ind = self.calculate_indicators(df)
        if not ind:
            return None
        if len(ind.get("CLOSE", [])) < 2:
            return None

        close = ind['CLOSE'][-1]
        ma5 = ind['MA5'][-1]
        ma10 = ind['MA10'][-1]
        ma20 = ind['MA20'][-1]
        ma60 = ind['MA60'][-1]
        
        prev_ma5 = ind['MA5'][-2]
        prev_ma10 = ind['MA10'][-2]
        prev_ma20 = ind['MA20'][-2]

        dif = ind['DIF'][-1]
        dea = ind['DEA'][-1]
        macd = ind['MACD'][-1]
        
        k = ind['K'][-1]
        d = ind['D'][-1]
        j = ind['J'][-1]
        
        rsi = ind['RSI'][-1]

        prev_dif = ind['DIF'][-2]
        prev_dea = ind['DEA'][-2]
        prev_k = ind['K'][-2]
        prev_d = ind['D'][-2]

        score = 0
        reasons = []
        risks = []

        if any(pd.isna(x) for x in [close, ma5, ma10, ma20, dif, dea, macd, k, d, j, rsi]):
            return None

        ma20_trend_up = ma20 > prev_ma20
        
        if close > ma20:
            score += 2
            if ma20_trend_up:
                reasons.append("股价站上20日均线且均线向上，中期趋势向好")
            else:
                reasons.append("股价站上20日均线，但均线走平或向下，需震荡消化")
        else:
            risks.append("股价位于20日均线下方，中期趋势偏弱")

        if ma5 > ma10 > ma20:
            score += 3
            reasons.append("均线呈多头排列 (MA5 > MA10 > MA20)")
        
        if dif > dea and macd > 0:
            score += 2
            reasons.append("MACD 处于红柱区域")
            if prev_dif < prev_dea:
                score += 3
                reasons.append("MACD 刚刚形成金叉")
        elif dif < dea:
            risks.append("MACD 处于死叉状态")

        if dif > 0 and dea > 0:
            score += 1
            reasons.append("MACD 运行在零轴上方，属于强势区域")

        if k > d:
            if prev_k < prev_d:
                score += 2
                reasons.append("KDJ 形成金叉")
        
        if j < 0:
            score += 2
            reasons.append("KDJ J值小于0，处于超卖区，可能反弹")
        elif j > 100:
            risks.append("KDJ J值大于100，处于超买区，注意回调")

        if rsi < 30:
            score += 2
            reasons.append(f"RSI ({rsi:.2f}) 处于低位超卖区")
        elif rsi > 80:
            risks.append(f"RSI ({rsi:.2f}) 处于高位超买区")
        elif 50 <= rsi <= 80:
            score += 1
            reasons.append("RSI 处于强势区间")

        bias_ma5 = (close - ma5) / ma5 * 100
        
        suggest_buy_high = 0
        suggest_buy_low = 0
        stop_loss_price = 0
        
        is_strong_trend = (ma5 > ma10 > ma20) and ma20_trend_up
        
        if is_strong_trend:
            stop_loss_price = ma20
            
            if bias_ma5 > 3:
                risks.append(f"股价偏离5日线 {bias_ma5:.2f}%，短线有回调需求，勿追高")
                suggest_buy_high = ma5 * 1.01
                suggest_buy_low = ma10
            else:
                reasons.append(f"股价贴近5日线 (偏离 {bias_ma5:.2f}%)，位置适中")
                suggest_buy_high = ma5 * 1.02
                suggest_buy_low = ma10 * 0.99
                  
            # 如果是强势趋势，允许稍微追高（防止踏空）
            if close < suggest_buy_high:
                if bias_ma5 <= 3:
                     # 未乖离，保持原判（允许高于当前价）
                     pass 
                else:
                     # 乖离过大，限制买入上限为当前价
                     suggest_buy_high = close
                
        else:
            stop_loss_price = ma20 * 0.95
            suggest_buy_high = ma20 * 1.01
            candidate_low_1 = ma60 if ma60 > 0 else ma20 * 0.9
            candidate_low_2 = ma20 * 0.92
            suggest_buy_low = min(candidate_low_1, candidate_low_2)
            
            if not ma20_trend_up:
                risks.append("20日均线走平或向下，支撑力度减弱，需谨慎")
        
        if suggest_buy_low > suggest_buy_high:
            suggest_buy_low, suggest_buy_high = suggest_buy_high, suggest_buy_low

        recommendation = "观望"
        star = "⭐"
        if score >= 8:
            recommendation = "强烈推荐买入"
            star = "⭐⭐⭐⭐⭐"
        elif score >= 5:
            recommendation = "建议关注/买入"
            star = "⭐⭐⭐⭐"
        elif score >= 3:
            recommendation = "谨慎持有/观望"
            star = "⭐⭐"
        else:
            recommendation = "不建议介入"
            star = "⭐"

        # 如果风险过多，降级
        if len(risks) >= 3:
            recommendation = "风险较大，建议回避"
            star = "⚠️"

        return {
            "code": code,
            "name": name,
            "price": close,
            "score": score,
            "recommendation": recommendation,
            "star": star,
            "reasons": reasons,
            "risks": risks,
            "suggested_buy_range": [suggest_buy_low, suggest_buy_high],
            "stop_loss_price": stop_loss_price,
            "indicators": {
                "MA20": ma20,
                "RSI": rsi,
                "DIF": dif,
                "DEA": dea,
                "MACD_BAR": macd,
                "MA5": ma5
            }
        }

    def generate_report(self):
        results = []
        print("开始分析候选股票...")
        for stock in self.candidates:
            print(f"正在分析: {stock['name']} ({stock['code']})...")
            res = self.analyze_stock(stock)
            if res:
                results.append(res)
        
        # 按分数排序
        results.sort(key=lambda x: x['score'], reverse=True)
        
        # 生成 Markdown 报告
        report_lines = []
        report_lines.append(f"# 股票投资分析报告")
        report_lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"**分析策略**: 综合均线、MACD、KDJ、RSI指标进行评分")
        report_lines.append("\n---")
        
        for res in results:
            report_lines.append(f"## {res['name']} ({res['code']}) {res['star']}")
            report_lines.append(f"- **当前价格**: {res['price']:.2f}")
            report_lines.append(f"- **综合评分**: {res['score']}")
            report_lines.append(f"- **建议**: **{res['recommendation']}**")
            
            buy_low, buy_high = res['suggested_buy_range']
            report_lines.append(f"- **建议买入区间**: {buy_low:.2f} ~ {buy_high:.2f}")
            report_lines.append(f"- **趋势防守线 (止损)**: {res['stop_loss_price']:.2f}")

            report_lines.append(f"\n### ✅ 推荐理由:")
            if res['reasons']:
                for r in res['reasons']:
                    report_lines.append(f"- {r}")
            else:
                report_lines.append("- 暂无明显技术面利好")

            report_lines.append(f"\n### ⚠️ 风险提示:")
            if res['risks']:
                for r in res['risks']:
                    report_lines.append(f"- {r}")
            else:
                report_lines.append("- 暂无明显技术面风险")
            
            report_lines.append(f"\n### 📊 关键指标:")
            report_lines.append(f"- MA20: {res['indicators']['MA20']:.2f}")
            report_lines.append(f"- RSI(12): {res['indicators']['RSI']:.2f}")
            report_lines.append(f"- DIF: {res['indicators']['DIF']:.3f}")
            report_lines.append(f"- DEA: {res['indicators']['DEA']:.3f}")
            report_lines.append(f"- MACD柱: {res['indicators']['MACD_BAR']:.3f}")
            report_lines.append("\n---")

        report_content = "\n".join(report_lines)
        
        # 保存文件
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        output_file = os.path.join(project_root, 'analysis_report.md')
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        print(f"\n分析完成！报告已生成: {output_file}")
        return report_content

if __name__ == "__main__":
    analyzer = StockAnalyzer()
    analyzer.generate_report()
