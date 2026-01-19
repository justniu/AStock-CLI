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
import numpy as np

class StockAnalyzerImproved:
    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(project_root, 'config.json')
        
        self.config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
        else:
            print(f"[error] Config file not found: {config_path}")
        
        # 评分标准配置
        self.score_config = {
            'trend_analysis': {
                'ma20_bullish': 1.0,    # 股价站上20日均线
                'ma20_upward': 1.0,     # 20日均线向上
                'ma_arrangement': 2.0,  # 多头排列
                'strong_trend': 1.0,    # 强势趋势
                'adx_strong': 1.0,      # ADX显示强趋势
                'boll_upward': 1.0      # 布林带开口向上
            },
            'momentum_analysis': {
                'macd_above_zero': 1.0, # MACD在零轴上方
                'macd_golden_cross': 2.0, # MACD金叉
                'macd_red_bar': 0.5,    # MACD红柱
                'rsi_healthy': 0.5,     # RSI健康区间
                'kdj_golden_cross': 1.0, # KDJ金叉
                'cci_bullish': 1.0,     # CCI强势
                'cci_reversal': 1.5     # CCI反转信号
            },
            'volume_analysis': {
                'vr_healthy': 1.0,      # VR在健康区间
                'volume_breakout': 1.5, # 放量突破
                'obv_upward': 1.0       # OBV向上
            },
            'risk_factors': {
                'overbought_rsi': -1.0, # RSI超买
                'overbought_kdj': -1.0, # KDJ超买
                'overbought_cci': -1.0, # CCI超买
                'deviation_high': -1.0, # 偏离均线过高
                'ma_bearish': -2.0,     # 均线压制
                'macd_death_cross': -2.0, # MACD死叉
                'adx_weak': -0.5,       # 趋势微弱
                'volatility_risk': -1.0 # 波动率过高
            },
            'recommendation_thresholds': {
                'strong_buy': 7.5,      # 提高门槛
                'buy': 5.0,
                'hold': 2.0,
                'avoid': 0.0
            }
        }

    @property
    def candidates(self):
        return self.config.get('candidates', [])

    def get_realtime_data(self, code):
        """增强的数据获取，增加容错性"""
        try:
            # 尝试多个数据源
            data_sources = [
                f'http://qt.gtimg.cn/q={code}',
                f'http://hq.sinajs.cn/list={code}',
            ]
            
            for url in data_sources:
                try:
                    res = requests.get(url, timeout=5)  # 增加超时时间
                    if res.status_code == 200:
                        return self._parse_realtime_data(res.text, code)
                except Exception as e:
                    print(f"[warning] 数据源 {url} 获取失败: {e}")
                    continue
            
            print(f"[error] 所有数据源都无法获取 {code} 的实时数据")
            return None
            
        except Exception as e:
            print(f"[error] 获取实时数据失败 {code}: {e}")
            return None
    
    def _parse_realtime_data(self, content, code):
        """解析实时数据，增加格式容错"""
        try:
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
        except (IndexError, ValueError) as e:
            print(f"[warning] 解析实时数据格式错误 {code}: {e}")
            return None

    def calculate_indicators(self, df):
        """增强的技术指标计算"""
        try:
            required_cols = {"close", "open", "high", "low", "volume"}
            if not required_cols.issubset(set(df.columns)):
                print(f"[error] 数据缺少必要字段: {required_cols - set(df.columns)}")
                return {}

            # 确保数据质量
            if len(df) < 60:  # 至少需要60天数据
                print(f"[error] 数据长度不足: {len(df)} < 60")
                return {}

            CLOSE = df.close.values
            OPEN = df.open.values
            HIGH = df.high.values
            LOW = df.low.values
            VOL = df.volume.values

            # 计算移动平均线
            MA5 = self._safe_ma(CLOSE, 5)
            MA10 = self._safe_ma(CLOSE, 10)
            MA20 = self._safe_ma(CLOSE, 20)
            MA60 = self._safe_ma(CLOSE, 60)

            # MACD
            DIF, DEA, MACD_VAL = MACD(CLOSE)
            # 确保MACD数据长度与CLOSE一致
            if len(DIF) < len(CLOSE):
                pad_len = len(CLOSE) - len(DIF)
                DIF   = np.concatenate([np.full(pad_len, np.nan), DIF])
                DEA   = np.concatenate([np.full(pad_len, np.nan), DEA])
                MACD_VAL = np.concatenate([np.full(pad_len, np.nan), MACD_VAL])

            # KDJ
            K, D, J = KDJ(CLOSE, HIGH, LOW)
            # 确保KDJ数据长度与CLOSE一致
            if len(K) < len(CLOSE):
                pad_len = len(CLOSE) - len(K)
                K = np.concatenate([np.full(pad_len, np.nan), K])
                D = np.concatenate([np.full(pad_len, np.nan), D])
                J = np.concatenate([np.full(pad_len, np.nan), J])

            # RSI
            RSI_VAL = self._safe_rsi(CLOSE, 12)

            # 波动率
            volatility = self._calculate_volatility(CLOSE)

            # 新增指标
            # CCI
            CCI_VAL = CCI(CLOSE, HIGH, LOW, 14)
            
            # BOLL
            BOLL_UP, BOLL_MID, BOLL_LOW = BOLL(CLOSE, 20, 2)
            
            # DMI (ADX)
            PDI, MDI, ADX_VAL, ADXR_VAL = DMI(CLOSE, HIGH, LOW, 14, 6)
            
            # VR
            VR_VAL = VR(CLOSE, VOL, 26)

            return {
                'CLOSE': CLOSE,
                'MA5': MA5, 'MA10': MA10, 'MA20': MA20, 'MA60': MA60,
                'DIF': DIF, 'DEA': DEA, 'MACD': MACD_VAL,
                'K': K, 'D': D, 'J': J,
                'RSI': RSI_VAL,
                'VOLATILITY': volatility,
                'CCI': CCI_VAL,
                'BOLL_UP': BOLL_UP, 'BOLL_MID': BOLL_MID, 'BOLL_LOW': BOLL_LOW,
                'PDI': PDI, 'MDI': MDI, 'ADX': ADX_VAL,
                'VR': VR_VAL
            }
        except Exception as e:
            print(f"[error] 指标计算失败: {e}")
            return {}
    
    def _safe_ma(self, data, period):
        """安全的移动平均计算"""
        if len(data) < period:
            return np.full(len(data), np.nan)
        return MA(data, period)
    
    def _safe_rsi(self, data, period):
        """安全的RSI计算"""
        if len(data) < period + 1:
            return np.full(len(data), np.nan)
        rsi = RSI(data, period)
        if isinstance(rsi, pd.Series):
            rsi = rsi.values
        return rsi
    
    def _calculate_volatility(self, data):
        """计算波动率"""
        if len(data) < 20:
            return np.nan
        returns = np.diff(data) / data[:-1]
        return np.std(returns) * np.sqrt(252)  # 年化波动率

    def _get_last_trading_date(self, df):
        """获取最后交易日期"""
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
        """合并实时数据到历史数据"""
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

        # 验证数据合理性
        if not all(new_row.values()):
            return df
        
        if new_row['high'] < new_row['low']:
            return df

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

    def _analyze_market_context(self):
        """分析市场环境"""
        try:
            # 获取上证指数作为市场基准
            sh000001 = get_price('sh000001', frequency='1d', count=20)
            if not sh000001.empty:
                market_ma5 = sh000001['close'].tail(5).mean()
                market_ma20 = sh000001['close'].tail(20).mean()
                market_trend = 1 if market_ma5 > market_ma20 else -1
                return {
                    'market_trend': market_trend,
                    'market_ma5': market_ma5,
                    'market_ma20': market_ma20
                }
        except Exception as e:
            print(f"[warning] 市场环境分析失败: {e}")
        
        return {'market_trend': 0, 'market_ma5': 0, 'market_ma20': 0}

    def analyze_stock(self, stock):
        """改进的股票分析，增加风险控制"""
        code = stock['code']
        name = stock['name']
        
        # 获取更长的历史数据用于准确计算
        df = get_price(code, frequency='1d', count=200)
        if df.empty or len(df) < 60:
            print(f"[error] {name}({code}) 历史数据不足")
            return None

        # 获取市场环境
        market_context = self._analyze_market_context()

        # 获取并合并实时数据
        rt_data = self.get_realtime_data(code)
        if rt_data:
            df = self._merge_realtime_to_df(df, rt_data)

        # 计算技术指标
        ind = self.calculate_indicators(df)
        if not ind or len(ind.get("CLOSE", [])) < 2:
            return None

        # 获取最新数据 - 安全的数据访问
        try:
            close = float(ind['CLOSE'][-1])
            ma5 = float(ind['MA5'][-1]) if not pd.isna(ind['MA5'][-1]) else 0
            ma10 = float(ind['MA10'][-1]) if not pd.isna(ind['MA10'][-1]) else 0
            ma20 = float(ind['MA20'][-1]) if not pd.isna(ind['MA20'][-1]) else 0
            ma60 = float(ind['MA60'][-1]) if not pd.isna(ind['MA60'][-1]) else 0
            
            # VOLATILITY 是标量
            vol_val = ind['VOLATILITY']
            if isinstance(vol_val, (np.ndarray, list, pd.Series)):
                volatility = float(vol_val[-1]) if not pd.isna(vol_val[-1]) else 0.2
            else:
                volatility = float(vol_val) if not pd.isna(vol_val) else 0.2
            
            prev_ma5 = float(ind['MA5'][-2]) if not pd.isna(ind['MA5'][-2]) else 0
            prev_ma10 = float(ind['MA10'][-2]) if not pd.isna(ind['MA10'][-2]) else 0
            prev_ma20 = float(ind['MA20'][-2]) if not pd.isna(ind['MA20'][-2]) else 0

            dif = float(ind['DIF'][-1]) if not pd.isna(ind['DIF'][-1]) else 0
            dea = float(ind['DEA'][-1]) if not pd.isna(ind['DEA'][-1]) else 0
            macd = float(ind['MACD'][-1]) if not pd.isna(ind['MACD'][-1]) else 0
            
            k = float(ind['K'][-1]) if not pd.isna(ind['K'][-1]) else 0
            d = float(ind['D'][-1]) if not pd.isna(ind['D'][-1]) else 0
            j = float(ind['J'][-1]) if not pd.isna(ind['J'][-1]) else 0
            
            rsi = float(ind['RSI'][-1]) if not pd.isna(ind['RSI'][-1]) else 0

            # 新指标
            cci = float(ind['CCI'][-1]) if not pd.isna(ind['CCI'][-1]) else 0
            prev_cci = float(ind['CCI'][-2]) if not pd.isna(ind['CCI'][-2]) else 0
            
            boll_up = float(ind['BOLL_UP'][-1]) if not pd.isna(ind['BOLL_UP'][-1]) else 0
            boll_mid = float(ind['BOLL_MID'][-1]) if not pd.isna(ind['BOLL_MID'][-1]) else 0
            boll_low = float(ind['BOLL_LOW'][-1]) if not pd.isna(ind['BOLL_LOW'][-1]) else 0
            prev_boll_up = float(ind['BOLL_UP'][-2]) if not pd.isna(ind['BOLL_UP'][-2]) else 0
            prev_boll_low = float(ind['BOLL_LOW'][-2]) if not pd.isna(ind['BOLL_LOW'][-2]) else 0
            
            pdi = float(ind['PDI'][-1]) if not pd.isna(ind['PDI'][-1]) else 0
            mdi = float(ind['MDI'][-1]) if not pd.isna(ind['MDI'][-1]) else 0
            adx = float(ind['ADX'][-1]) if not pd.isna(ind['ADX'][-1]) else 0
            
            vr = float(ind['VR'][-1]) if not pd.isna(ind['VR'][-1]) else 0

            prev_dif = float(ind['DIF'][-2]) if not pd.isna(ind['DIF'][-2]) else 0
            prev_dea = float(ind['DEA'][-2]) if not pd.isna(ind['DEA'][-2]) else 0
            prev_k = float(ind['K'][-2]) if not pd.isna(ind['K'][-2]) else 0
            prev_d = float(ind['D'][-2]) if not pd.isna(ind['D'][-2]) else 0
        except (IndexError, TypeError, ValueError) as e:
            import traceback
            traceback.print_exc()
            print(f"[error] {name}({code}) 数据访问错误: {e}")
            return None

        # 数据验证
        if any(pd.isna(x) for x in [close, ma5, ma10, ma20, dif, dea, macd, k, d, j, rsi, volatility]):
            print(f"[error] {name}({code}) 存在无效指标值")
            return None

        # 改进的评分系统
        score = 0
        reasons = []
        risks = []

        # 1. 趋势分析
        ma20_trend_up = ma20 > prev_ma20
        
        if close > ma20:
            score += self.score_config['trend_analysis']['ma20_bullish']
            if ma20_trend_up:
                score += self.score_config['trend_analysis']['ma20_upward']
                reasons.append("股价站上20日均线且均线向上，中期趋势向好")
            else:
                reasons.append("股价站上20日均线，但均线走平，需要观察")
        else:
            score += self.score_config['risk_factors']['ma_bearish']
            risks.append("股价位于20日均线下方，中期趋势偏弱")

        # 多头排列 (更严格的条件)
        if ma5 > ma10 > ma20 and ma20_trend_up and close > ma5:
            score += self.score_config['trend_analysis']['ma_arrangement']
            reasons.append("均线呈多头排列且趋势向上")
            
            # 强势趋势判断
            if ma20 > ma60 and volatility < 0.5:  # 波动率不过高
                score += self.score_config['trend_analysis']['strong_trend']
                reasons.append("趋势强劲且波动率适中")
        
        # ADX 趋势强度
        if adx > 25:
            if pdi > mdi:
                score += self.score_config['trend_analysis']['adx_strong']
                reasons.append(f"ADX({adx:.1f})显示上涨趋势强劲")
            else:
                score += self.score_config['risk_factors']['adx_weak']
                risks.append(f"ADX({adx:.1f})显示下跌趋势强劲")
        elif adx < 20:
            score += self.score_config['risk_factors']['adx_weak']
            risks.append("ADX显示当前无明显趋势")

        # 布林带分析
        boll_width = (boll_up - boll_low) / boll_mid
        prev_boll_width = (prev_boll_up - prev_boll_low) / boll_mid # 近似
        
        if close > boll_mid:
            if boll_up > prev_boll_up and boll_low < prev_boll_low: # 开口变大
                score += self.score_config['trend_analysis']['boll_upward']
                reasons.append("布林带开口扩大且股价在中轨上方，趋势加速")
            elif close > boll_up:
                reasons.append("股价突破布林带上轨，短期强势")

        # 2. 动量分析
        if dif > 0 and dea > 0:
            score += self.score_config['momentum_analysis']['macd_above_zero']
            reasons.append("MACD运行在零轴上方，属于强势区域")

        if dif > dea and macd > 0:
            score += self.score_config['momentum_analysis']['macd_red_bar']
            if prev_dif < prev_dea:
                score += self.score_config['momentum_analysis']['macd_golden_cross']
                reasons.append("MACD形成金叉且处于红柱区域")
        elif dif < dea:
            score += self.score_config['risk_factors']['macd_death_cross']
            risks.append("MACD处于死叉状态")

        # KDJ分析
        if k > d and prev_k < prev_d:
            score += self.score_config['momentum_analysis']['kdj_golden_cross']
            reasons.append("KDJ形成金叉")
        
        if j < 0:
            score += 1
            reasons.append("KDJ J值小于0，处于超卖区，可能反弹")
        elif j > 100:
            score += self.score_config['risk_factors']['overbought_kdj']
            risks.append("KDJ J值大于100，处于超买区，注意回调")

        # RSI分析
        if 40 <= rsi <= 70:
            score += self.score_config['momentum_analysis']['rsi_healthy']
            if 50 <= rsi <= 65:
                reasons.append(f"RSI ({rsi:.1f}) 处于健康区间")
        elif rsi < 30:
            score += 1
            reasons.append(f"RSI ({rsi:.1f}) 处于低位，可能反弹")
        elif rsi > 80:
            score += self.score_config['risk_factors']['overbought_rsi']
            risks.append(f"RSI ({rsi:.1f}) 处于高位超买区")
            
        # CCI 分析
        if cci > 100:
            score += self.score_config['momentum_analysis']['cci_bullish']
            if cci > 200:
                 score += self.score_config['risk_factors']['overbought_cci']
                 risks.append(f"CCI ({cci:.1f}) 进入极度超买区，注意回调")
            else:
                 reasons.append(f"CCI ({cci:.1f}) 突破100，进入强势拉升区")
        elif cci < -100:
            if cci > prev_cci: # 拐头向上
                score += self.score_config['momentum_analysis']['cci_reversal']
                reasons.append(f"CCI ({cci:.1f}) 在超卖区拐头向上，可能有反弹")
        
        # 3. 量能分析
        if 80 <= vr <= 150:
             score += self.score_config['volume_analysis']['vr_healthy']
             reasons.append(f"VR指标 ({vr:.1f}) 处于健康区间")
        elif vr > 250:
             risks.append(f"VR指标 ({vr:.1f}) 过高，警惕获利回吐")
        
        # 4. 风险分析
        bias_ma5 = (close - ma5) / ma5 * 100
        
        if bias_ma5 > 5:  # 降低阈值
            score += self.score_config['risk_factors']['deviation_high']
            risks.append(f"股价偏离5日线 {bias_ma5:.1f}%，短线有回调风险")
        elif bias_ma5 < -3:
            risks.append(f"股价低于5日线 {bias_ma5:.1f}%，短线偏弱")

        # 市场环境调整
        if market_context['market_trend'] < 0:
            score -= 1  # 熊市中降低评分
            risks.append("当前市场环境偏弱，需谨慎操作")
        elif market_context['market_trend'] > 0:
            score += 0.5  # 牛市中适当加分
            reasons.append("市场环境向好，有利于个股表现")

        # 波动率风险
        if volatility > 0.6:
            score += self.score_config['risk_factors']['volatility_risk']
            risks.append(f"波动率较高 ({volatility:.1f}%)，注意风险控制")
        elif volatility < 0.1:
            risks.append("波动率过低，可能缺乏活跃度")

        # 改进的推荐逻辑
        thresholds = self.score_config['recommendation_thresholds']
        
        if score >= thresholds['strong_buy'] and len(risks) <= 2:
            recommendation = "强烈推荐买入"
            star = "⭐⭐⭐⭐⭐"
        elif score >= thresholds['buy'] and len(risks) <= 3:
            recommendation = "建议关注/买入"
            star = "⭐⭐⭐⭐"
        elif score >= thresholds['hold']:
            recommendation = "谨慎持有/观望"
            star = "⭐⭐"
        elif score >= thresholds['avoid']:
            recommendation = "风险较大，建议回避"
            star = "⚠️"
        else:
            recommendation = "不建议介入"
            star = "❌"

        # 风险过多强制降级
        if len(risks) >= 4:
            recommendation = "风险过大，强烈回避"
            star = "🚫"

        # 计算建议买入区间和止损价
        suggest_buy_high, suggest_buy_low, stop_loss_price = self._calculate_buy_range(
            close, ma5, ma10, ma20, ma60, score, volatility
        )

        return {
            "code": code,
            "name": name,
            "price": close,
            "score": round(score, 1),
            "recommendation": recommendation,
            "star": star,
            "reasons": reasons,
            "risks": risks,
            "suggested_buy_range": [suggest_buy_low, suggest_buy_high],
            "stop_loss_price": stop_loss_price,
            "indicators": {
                "MA20": ma20,
                "RSI": rsi,
                "CCI": cci,
                "DIF": dif,
                "DEA": dea,
                "MACD_BAR": macd,
                "MA5": ma5,
                "VOLATILITY": volatility,
                "MARKET_TREND": market_context['market_trend'],
                "ADX": adx,
                "VR": vr
            }
        }

    def _calculate_buy_range(self, close, ma5, ma10, ma20, ma60, score, volatility):
        """计算建议买入区间和止损价"""
        # 基础止损价
        if score >= 5:
            stop_loss_price = ma20 * 0.96
        else:
            stop_loss_price = ma20 * 0.93

        # 根据波动率调整
        vol_adjust = volatility * 0.5
        
        if score >= 7:  # 强势股票
            suggest_buy_low = max(ma10 * 0.98, close * 0.95)
            suggest_buy_high = min(ma5 * 1.02, close * 1.03)
        elif score >= 4:  # 中等股票
            suggest_buy_low = max(ma20 * 0.97, close * 0.92)
            suggest_buy_high = min(ma10 * 1.01, close * 1.05)
        else:  # 弱势股票
            suggest_buy_low = max(ma60 * 0.95, close * 0.90)
            suggest_buy_high = min(ma20 * 1.01, close * 1.02)

        # 确保买入区间合理
        if suggest_buy_low > suggest_buy_high:
            suggest_buy_low, suggest_buy_high = suggest_buy_high, suggest_buy_low
        
        # 如果当前价格在区间内，以当前价格为主
        if suggest_buy_low <= close <= suggest_buy_high:
            suggest_buy_high = close * 1.01
            suggest_buy_low = close * 0.99

        return suggest_buy_high, suggest_buy_low, stop_loss_price

    def generate_report(self):
        """生成改进的分析报告"""
        results = []
        print("开始分析候选股票...")
        
        # 先分析市场环境
        market_context = self._analyze_market_context()
        print(f"市场环境: {'牛市' if market_context['market_trend'] > 0 else '熊市' if market_context['market_trend'] < 0 else '震荡市'}")
        
        for stock in self.candidates:
            print(f"正在分析: {stock['name']} ({stock['code']})...")
            try:
                res = self.analyze_stock(stock)
                if res:
                    results.append(res)
            except Exception as e:
                print(f"[error] 分析 {stock['name']} 失败: {e}")
                continue
        
        if not results:
            print("[error] 没有成功分析任何股票")
            return ""
        
        # 按分数排序，但考虑风险因素
        results.sort(key=lambda x: (x['score'], -len(x['risks'])), reverse=True)
        
        # 统计各类推荐的数量
        strong_buy_count = sum(1 for r in results if r['recommendation'] == "强烈推荐买入")
        buy_count = sum(1 for r in results if "买入" in r['recommendation'])
        
        # 生成改进的Markdown报告
        report_lines = []
        report_lines.append(f"# 📈 股票投资分析报告 (改进版)")
        report_lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"**市场环境**: {'🐂 牛市' if market_context['market_trend'] > 0 else '🐻 熊市' if market_context['market_trend'] < 0 else '🔄 震荡市'}")
        report_lines.append(f"**分析策略**: 综合趋势+动量+风险+市场环境评分")
        report_lines.append(f"**统计**: 共分析 {len(results)} 只股票，强烈推荐 {strong_buy_count} 只，建议买入 {buy_count} 只")
        report_lines.append("\n" + "="*60 + "\n")
        
        for i, res in enumerate(results, 1):
            # 根据推荐等级设置不同的标题颜色
            if res['recommendation'] == "强烈推荐买入":
                title_emoji = "🚀"
            elif "买入" in res['recommendation']:
                title_emoji = "📈"
            elif "观望" in res['recommendation']:
                title_emoji = "⏳"
            else:
                title_emoji = "⚠️"
            
            report_lines.append(f"## {title_emoji} {i}. {res['name']} ({res['code']}) {res['star']}")
            report_lines.append(f"- **当前价格**: ¥{res['price']:.2f}")
            report_lines.append(f"- **综合评分**: {res['score']:.1f}/10")
            report_lines.append(f"- **推荐等级**: **{res['recommendation']}**")
            
            buy_low, buy_high = res['suggested_buy_range']
            report_lines.append(f"- **建议买入区间**: ¥{buy_low:.2f} ~ ¥{buy_high:.2f}")
            report_lines.append(f"- **止损价格**: ¥{res['stop_loss_price']:.2f}")
            
            # 计算潜在收益/风险比
            upside = (buy_high - res['price']) / res['price'] * 100
            downside = (res['stop_loss_price'] - res['price']) / res['price'] * 100
            risk_reward = abs(upside / downside) if downside != 0 else 0
            report_lines.append(f"- **收益/风险比**: {risk_reward:.1f}:1 (上涨空间 {upside:.1f}% / 下跌风险 {downside:.1f}%)")

            if res['reasons']:
                report_lines.append(f"\n### ✅ 技术面优势:")
                for r in res['reasons']:
                    report_lines.append(f"- {r}")

            if res['risks']:
                report_lines.append(f"\n### ⚠️ 风险提示:")
                for r in res['risks']:
                    report_lines.append(f"- {r}")
            
            report_lines.append(f"\n### 📊 关键指标:")
            report_lines.append(f"- MA20: ¥{res['indicators']['MA20']:.2f}")
            report_lines.append(f"- RSI(12): {res['indicators']['RSI']:.1f}")
            report_lines.append(f"- CCI(14): {res['indicators']['CCI']:.1f}")
            report_lines.append(f"- ADX(14): {res['indicators']['ADX']:.1f}")
            report_lines.append(f"- VR(26): {res['indicators']['VR']:.1f}")
            report_lines.append(f"- MACD: DIF {res['indicators']['DIF']:.3f}, DEA {res['indicators']['DEA']:.3f}")
            report_lines.append(f"- 波动率: {res['indicators']['VOLATILITY']*100:.1f}%")
            
            report_lines.append("\n" + "-"*60 + "\n")

        # 添加总体建议
        report_lines.append("\n## 🎯 总体投资建议")
        
        if strong_buy_count >= 3:
            report_lines.append("- ✅ **市场机会较多**，可适度积极参与")
        elif strong_buy_count >= 1:
            report_lines.append("- ⚠️ **市场存在局部机会**，建议精选个股，控制仓位")
        else:
            report_lines.append("- 🚫 **市场风险较大**，建议保持观望，等待时机")
        
        report_lines.append("\n### 💡 投资提醒")
        report_lines.append("- 以上分析仅基于技术面，请结合基本面综合判断")
        report_lines.append("- 建议分散投资，单只股票仓位不超过总资金的20%")
        report_lines.append("- 严格执行止损策略，控制风险第一")
        report_lines.append("- 市场环境变化时，建议重新评估持仓")

        report_content = "\n".join(report_lines)
        
        # 保存文件
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        output_file = os.path.join(project_root, 'analysis_report_improved.md')
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        print(f"\n✅ 分析完成！改进版报告已生成: {output_file}")
        print(f"📊 统计: 强烈推荐 {strong_buy_count} 只，建议买入 {buy_count} 只")
        return report_content

if __name__ == "__main__":
    analyzer = StockAnalyzerImproved()
    analyzer.generate_report()