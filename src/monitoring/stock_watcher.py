# -*- coding: utf-8 -*-
import json
import os
import sys
import pandas as pd
from src.libs.Ashare import *
from src.libs.MyTT import *
from src.utils.notifier import Notifier

class StockConfig:
    def __init__(self, config_path=None):
        if config_path is None:
            # 默认在项目根目录下寻找 config.json
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(project_root, 'config.json')
        
        self.config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
        else:
            print(f"[error] Config file not found: {config_path}")
            print("Tip: Please copy config.example.json to config.json and configure it.")

    @property
    def stocks(self):
        return self.config.get('stocks', [])

    @property
    def monitor_settings(self):
        return self.config.get('monitor', {})

    @property
    def push_settings(self):
        return self.config.get('push', {})

class IndicatorCalculator:
    @staticmethod
    def calculate(df):
        """
        计算技术指标
        df: 包含 close, open, high, low, volume 的 DataFrame
        """
        try:
            CLOSE = df.close.values
            OPEN = df.open.values
            HIGH = df.high.values
            LOW = df.low.values

            # 计算 MACD (12, 26, 9)
            DIF, DEA, MACD_VAL = MACD(CLOSE)
            
            # 计算 RSI (12)
            RSI_VAL = RSI(CLOSE, 12)
            if isinstance(RSI_VAL, pd.Series):
                RSI_VAL = RSI_VAL.values
            
            # 计算 KDJ (9, 3, 3)
            K, D, J = KDJ(CLOSE, HIGH, LOW)

            # 计算 MA
            MA5 = MA(CLOSE, 5)
            MA10 = MA(CLOSE, 10)
            MA20 = MA(CLOSE, 20)

            return {
                'DIF': DIF, 'DEA': DEA, 'MACD': MACD_VAL,
                'RSI': RSI_VAL,
                'K': K, 'D': D, 'J': J,
                'MA5': MA5, 'MA10': MA10, 'MA20': MA20
            }
        except Exception as e:
            print(f"[error] Indicator calculation failed: {e}")
            return {}

import time
from datetime import datetime

class StockMonitor:
    def __init__(self, config_path=None):
        self.config = StockConfig(config_path)
        self.notifier = Notifier(self.config.config)
        self.strategies = self.config.monitor_settings.get('strategies', {})
        
        # 状态文件路径
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        data_dir = os.path.join(project_root, 'data')
        if not os.path.exists(data_dir):
            os.makedirs(data_dir)
        self.status_file = os.path.join(data_dir, 'monitor_status.json')
        
        self.status = self.load_status()

    def load_status(self):
        try:
            if os.path.exists(self.status_file):
                with open(self.status_file, 'r') as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    def get_daily_report_status(self):
        """获取今日播报状态"""
        today = datetime.now().strftime("%Y-%m-%d")
        report_status = self.status.get('daily_report', {})
        
        # 如果不是今天的状态，重置
        if report_status.get('date') != today:
            return {'date': today, 'morning': False, 'afternoon': False}
        return report_status

    def update_daily_report_status(self, period):
        """更新播报状态"""
        status = self.get_daily_report_status()
        status[period] = True
        self.status['daily_report'] = status
        self.save_status()

    def save_status(self):
        try:
            with open(self.status_file, 'w') as f:
                json.dump(self.status, f)
        except Exception as e:
            print(f"[error] Save status failed: {e}")

    def is_trading_time(self):
        """检查是否在交易时间内"""
        now = datetime.now()
        # 周末不交易
        if now.weekday() > 4:
            return False
        
        current_minutes = now.hour * 60 + now.minute
        
        # 9:30 - 11:30
        morning_start = 9 * 60 + 30
        morning_end = 11 * 60 + 30
        
        # 13:00 - 15:00
        afternoon_start = 13 * 60
        afternoon_end = 15 * 60
        
        return (morning_start <= current_minutes <= morning_end) or \
               (afternoon_start <= current_minutes <= afternoon_end)

    def is_t_monitor_time(self):
        """检查是否在做T监控时段"""
        now = datetime.now()
        current_time_str = now.strftime("%H:%M")
        
        t_config = self.config.monitor_settings.get('t_strategy', {})
        periods = t_config.get('monitor_periods', [])
        
        if not periods:
            # 默认时段
            periods = [
                {"start": "09:30", "end": "09:40"},
                {"start": "14:25", "end": "14:35"}
            ]
            
        for period in periods:
            if period['start'] <= current_time_str <= period['end']:
                return True
        return False

    def is_report_time(self):
        """检查是否是定时播报时间"""
        now = datetime.now()
        current_hm = now.strftime("%H:%M")
        status = self.get_daily_report_status()
        
        # 早盘收盘播报 11:30 - 11:35
        if "11:30" <= current_hm <= "11:35" and not status['morning']:
            return 'morning'
            
        # 午盘收盘播报 15:00 - 15:05
        # 注意：crontab 设置是 9-15，如果 15:00 运行，应该能覆盖到
        if "15:00" <= current_hm <= "15:05" and not status['afternoon']:
            return 'afternoon'
            
        return None

    def can_send(self, stock_code, suffix=''):
        """
        检查是否满足发送间隔
        suffix: 状态键值后缀，用于区分不同类型的策略 (如 '_t')
        """
        key = f"{stock_code}{suffix}"
        last_time = self.status.get(key, 0)
        
        if suffix == '_t':
            # 做T策略默认间隔 5 分钟 (300秒)
            interval = self.config.monitor_settings.get('t_strategy', {}).get('check_interval', 300)
        else:
            # 常规策略默认间隔 20 分钟 (1200秒)
            interval = self.config.monitor_settings.get('check_interval', 1200)
            
        return time.time() - last_time >= interval

    def check_t_signals(self, stock_info, df):
        """检查做T策略信号"""
        signals = []
        if not self.strategies.get('do_t', True) or not self.is_t_monitor_time():
            return signals

        try:
            td_open = None
            td_close = None
            td_high = None
            td_low = None
            
            # 尝试从 df 获取扩展字段
            if 'td_open' in df.columns:
                td_open = df.iloc[-1].get('td_open')
                td_close = df.iloc[-1].get('td_close')
                td_high = df.iloc[-1].get('td_high')
                td_low = df.iloc[-1].get('td_low')

            # 如果数据不全，尝试通过 1m 接口补全
            if not td_open or td_open <= 0 or not td_high:
                try:
                    df_1m = get_price(stock_info['code'], frequency='1m', count=1)
                    if not df_1m.empty:
                        td_open = df_1m.iloc[-1].get('td_open', 0) or df_1m.iloc[0]['open']
                        td_close = df_1m.iloc[-1].get('td_close', df_1m.iloc[-1]['close'])
                        td_high = df_1m.iloc[-1].get('td_high', 0)
                        td_low = df_1m.iloc[-1].get('td_low', 0)
                except Exception as ex:
                    print(f"[error] T monitor fallback failed: {ex}")
            
            if td_open and td_open > 0:
                threshold = self.config.monitor_settings.get('t_strategy', {}).get('threshold', 0.025)
                
                # 检查急涨 (High vs Open)
                if td_high and td_high > 0:
                    high_pct = (td_high - td_open) / td_open
                    if high_pct >= threshold:
                        curr_pct = (td_close - td_open) / td_open
                        signals.append(f"⚡ **日内急涨**：最高涨幅 {high_pct*100:.2f}% (当前 {curr_pct*100:.2f}%) —— **关注高抛机会 (做T)**")
                        
                # 检查急跌 (Low vs Open)
                if td_low and td_low > 0:
                    low_pct = (td_low - td_open) / td_open
                    if low_pct <= -threshold:
                        curr_pct = (td_close - td_open) / td_open
                        signals.append(f"📉 **日内急跌**：最低跌幅 {abs(low_pct)*100:.2f}% (当前 {curr_pct*100:.2f}%) —— **关注低吸机会 (做T)**")
        except Exception as e:
            print(f"[error] T monitor calc failed: {e}")
            
        return signals

    def check_signals(self, stock_info, df, indicators):
        """检查是否触发常规策略信号"""
        signals = []
        pos_count = 0
        neg_count = 0
        
        current_price = df.iloc[-1]['close']
        cost_price = stock_info.get('cost')
        
        # 1. 盈亏监控
        if self.strategies.get('profit_loss', True) and cost_price:
            profit_rate = (current_price - cost_price) / cost_price
            profit_threshold = self.config.monitor_settings.get('profit_threshold', 0.05)
            loss_threshold = self.config.monitor_settings.get('loss_threshold', 0.0685)
            
            if profit_rate >= profit_threshold:
                signals.append(f"💰 **止盈提醒**：盈利 {profit_rate*100:.2f}% (当前 {current_price}，成本 {cost_price}) —— **建议分批止盈**")
                neg_count += 1
            elif profit_rate <= -loss_threshold:
                signals.append(f"🛑 **止损提醒**：亏损 {abs(profit_rate)*100:.2f}% (当前 {current_price}，成本 {cost_price}) —— **触及止损线，建议卖出**")
                neg_count += 1

        # 2. MACD 监控
        if self.strategies.get('macd', True) and ('DIF' in indicators) and ('DEA' in indicators):
            dif, dea = indicators['DIF'], indicators['DEA']
            if hasattr(dif, '__len__') and hasattr(dea, '__len__') and len(dif) >= 2 and len(dea) >= 2:
                if dif[-2] < dea[-2] and dif[-1] > dea[-1]:
                    signals.append(f"📈 **MACD 金叉**：趋势转强 —— **建议关注买入/加仓机会**")
                    pos_count += 1
                elif dif[-2] > dea[-2] and dif[-1] < dea[-1]:
                    signals.append(f"📉 **MACD 死叉**：趋势转弱 —— **建议减仓/观望**")
                    neg_count += 1

        # 3. RSI 监控
        if self.strategies.get('rsi', True) and ('RSI' in indicators):
            rsi = indicators['RSI']
            if hasattr(rsi, '__len__') and len(rsi) >= 1:
                curr_rsi = rsi[-1]
                if curr_rsi > 80:
                    signals.append(f"⚠️ **RSI 超买** ({curr_rsi:.2f})：情绪过热 —— **风险较高，建议逢高减仓**")
                    neg_count += 1
                elif curr_rsi < 20:
                    signals.append(f"💎 **RSI 超卖** ({curr_rsi:.2f})：情绪冰点 —— **可能反弹，关注低吸机会**")
                    pos_count += 1

        # 4. 均线突破
        if self.strategies.get('ma', True) and ('MA5' in indicators):
            ma5 = indicators['MA5']
            close = df.close.values
            if hasattr(ma5, '__len__') and len(ma5) >= 2 and len(close) >= 2:
                if close[-2] < ma5[-2] and close[-1] > ma5[-1]:
                    signals.append(f"🚀 **突破 MA5**：站上短期均线 —— **短线走强，建议持有**")
                    pos_count += 1
                elif close[-2] > ma5[-2] and close[-1] < ma5[-1]:
                    signals.append(f"💧 **跌破 MA5**：失守短期均线 —— **短线走弱，谨慎持有**")
                    neg_count += 1

        # T策略已移除，改用 check_t_signals 独立检查

        if pos_count >= 2 and pos_count > neg_count:
            signals.insert(0, "🔥 **强烈建议**：多信号共振（偏多） —— **建议关注买入/加仓机会**")
        elif neg_count >= 2 and neg_count > pos_count:
            signals.insert(0, "⚠️ **强烈建议**：多信号共振（偏空） —— **建议减仓/观望**")
        return signals

    def format_report_msg(self, stock_info, df):
        """格式化收盘播报消息"""
        try:
            name = stock_info['name']
            cost = stock_info['cost']
            
            # 提取数据
            current_price = df.iloc[-1]['close']
            
            # 尝试获取扩展字段，如果不存在或为0，则进行补全
            yt_close = df.iloc[-1].get('yt_close', 0)
            td_open = df.iloc[-1].get('td_open', 0)
            td_close = df.iloc[-1].get('td_close', current_price)
            
            # 数据补全逻辑
            if yt_close == 0 or td_open == 0:
                try:
                    dt_series = None
                    if 'day' in df.columns:
                        dt_series = pd.to_datetime(df['day'])
                    elif isinstance(df.index, pd.DatetimeIndex):
                        dt_series = df.index
                    else:
                        dt_series = pd.to_datetime(df.index)
                    df2 = df.copy()
                    df2['__dt__'] = dt_series
                    today_date = df2['__dt__'].iloc[-1].date()
                    today_df = df2[df2['__dt__'].dt.date == today_date]
                    if not today_df.empty:
                        if td_open == 0:
                            td_open = today_df.iloc[0]['open']
                        if yt_close == 0:
                            prev_df = df2[df2['__dt__'].dt.date < today_date]
                            if not prev_df.empty:
                                yt_close = prev_df.iloc[-1]['close']
                            else:
                                yt_close = td_open
                except Exception as e:
                    print(f"[error] Data completion failed: {e}")

            # 计算指标
            diff_pct = (current_price - cost) / cost * 100
            loss_threshold = self.config.monitor_settings.get('loss_threshold', 0.0685)
            stop_loss = cost * (1 - loss_threshold)
            
            # 涨幅 (相比昨收)
            change_pct = 0
            if yt_close > 0:
                change_pct = (current_price - yt_close) / yt_close * 100
                
            # 振幅/浮动 (今日最高-最低 / 昨收，或者简单的 (现价-开盘)/开盘)
            # 用户例子里的浮动看起来像是 (现价-今开)/今开
            amplitude = 0
            if td_open > 0:
                amplitude = (current_price - td_open) / td_open * 100

            # 颜色标记
            diff_color = "red" if diff_pct > 0 else "green"
            change_color = "red" if change_pct > 0 else "green"
            amp_color = "red" if amplitude > 0 else "green"

            msg = (
                f"股票 **{name}** 的成本价是{cost}, 当前价是{current_price}, "
                f"止损价是{stop_loss:.2f}, 差值是<font color={diff_color}>{diff_pct:.2f}%</font> "
                f"昨收：{yt_close} 今开：{td_open} 今收：{td_close} "
                f"涨幅：<font color={change_color}>{change_pct:.2f}%</font> "
                f"浮动：<font color={amp_color}>{amplitude:.2f}%</font>"
            )
            return msg
        except Exception as e:
            print(f"[error] Format report failed: {e}")
            return ""

    def run(self):
        """运行监控"""
        if not self.is_trading_time():
            print(f"[info] 当前非交易时间 ({datetime.now().strftime('%H:%M')})，暂停监控")
            return

        report_period = self.is_report_time()
        report_msgs = []
        messages = []
        
        frequency = self.config.monitor_settings.get('frequency', '60m')
        count = 120
        
        for stock in self.config.stocks:
            try:
                code = stock['code']
                name = stock['name']
                
                # 获取数据
                df = get_price(code, frequency=frequency, count=count)
                if df.empty:
                    continue

                # 1. 收集收盘播报
                if report_period:
                    # 专门获取 1m 数据用于播报，因为 1m 接口返回的基础信息（昨收、今开）更稳定
                    df_1m = get_price(code, frequency='1m', count=1)
                    if not df_1m.empty:
                        report_msg = self.format_report_msg(stock, df_1m)
                        if report_msg:
                            report_msgs.append(report_msg)
                    else:
                        # 降级：如果 1m 获取失败，尝试用 60m 数据
                        report_msg = self.format_report_msg(stock, df)
                        if report_msg:
                            report_msgs.append(report_msg)

                # 2. 常规策略监控
                if self.can_send(code):
                    # 计算指标
                    indicators = IndicatorCalculator.calculate(df)
                    # 检查信号
                    signals = self.check_signals(stock, df, indicators)
                    
                    if signals:
                        msg = f"**{name} ({code})**\n" + "\n".join([f"- {s}" for s in signals])
                        messages.append(msg)
                        # 记录发送时间
                        self.status[code] = time.time()
                
                # 3. 做T策略监控 (独立状态检查)
                if self.can_send(code, suffix='_t'):
                    t_signals = self.check_t_signals(stock, df)
                    if t_signals:
                        msg = f"**{name} ({code})**\n" + "\n".join([f"- {s}" for s in t_signals])
                        messages.append(msg)
                        # 记录发送时间 (带后缀)
                        self.status[f"{code}_t"] = time.time()
                    
            except Exception as e:
                print(f"[error] Monitor failed for {stock['name']}: {e}")

        # 发送收盘播报
        if report_msgs:
            title = "午间收盘播报" if report_period == 'morning' else "收盘播报"
            content = "\n\n".join(report_msgs)
            print(f"[info] Send {title}:\n{content}")
            self.notifier.send(f"股票{title}", content)
            self.update_daily_report_status(report_period)

        # 发送策略提醒
        if messages:
            full_content = "\n\n".join(messages)
            print(f"[info] Send notifications:\n{full_content}")
            self.notifier.send("股票监控提醒", full_content)
            self.save_status()
        elif not report_msgs:
            print("[info] No signals")

if __name__ == '__main__':
    monitor = StockMonitor()
    monitor.run()
