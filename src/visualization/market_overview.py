#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
📊 实时行情概览
直接从 config.json 读取股票池，打印实时行情表格
"""

import os
import sys
import json
import pandas as pd
import numpy as np
import warnings
from datetime import datetime

# 忽略 urllib3 的 SSL 警告
import urllib3
urllib3.disable_warnings(urllib3.exceptions.NotOpenSSLWarning)
warnings.filterwarnings("ignore", category=urllib3.exceptions.NotOpenSSLWarning)

# 确保项目根目录在 sys.path 中
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.libs.Ashare import get_price
from src.libs.MyTT import *

import argparse

def load_config(config_file=None):
    """加载完整配置"""
    if config_file:
        config_path = config_file
    else:
        config_path = os.path.join(project_root, 'config.json')
        
    if not os.path.exists(config_path):
        print(f"❌ 配置文件不存在: {config_path}")
        return {}
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"❌ 读取配置文件失败: {e}")
        return {}

def load_stocks(config=None):
    """从配置文件加载股票列表 (合并持仓股和自选股)"""
    if config is None:
        config = load_config()
    
    try:
        # 加载持仓股 (有成本价)
        holdings = config.get('stocks', [])
        for s in holdings:
            s['type'] = '持仓'
            
        # 加载自选股 (无成本价)
        candidates = config.get('candidates', [])
        for s in candidates:
            s['type'] = '自选'
            
        # 合并去重 (优先保留持仓信息)
        stock_map = {}
        # 先加持仓 (确保在前面)
        for s in holdings:
            stock_map[s['code']] = s
        
        # 再加自选 (如果已存在则跳过，保证持仓不被覆盖且顺序靠前)
        for s in candidates:
            if s['code'] not in stock_map:
                stock_map[s['code']] = s
            
        return list(stock_map.values())
    except Exception as e:
        print(f"❌ 读取配置文件失败: {e}")
        return []

def wcswidth(text):
    """计算字符串在终端的显示宽度 (中文字符算2宽)"""
    width = 0
    for ch in text:
        if '\u4e00' <= ch <= '\u9fff':
            width += 2
        else:
            width += 1
    return width

def print_row(cols, widths, colors=None):
    """打印对齐的行"""
    if colors is None:
        colors = [""] * len(cols)
    
    row_str = ""
    for i, (col, width) in enumerate(zip(cols, widths)):
        col_str = str(col)
        display_width = wcswidth(col_str)
        padding = width - display_width
        if padding < 0: padding = 0
        
        # 默认左对齐，数字右对齐
        if i > 1: # 从第3列(现价)开始是数字
             row_str += " " * padding + colors[i] + col_str + "\033[0m" + "  "
        else:
             row_str += colors[i] + col_str + "\033[0m" + " " * padding + "  "
             
    print(row_str)

def get_trend_desc(ma5, ma10, ma20, close):
    """判断短期趋势"""
    if ma5 > ma10 > ma20:
        return "📈 上升"
    elif ma5 < ma10 < ma20:
        return "📉 下降"
    elif close > ma20:
        return "⚡ 反弹"
    else:
        return "〰️ 震荡"

def get_suggestion(close, ma5, ma20, rsi):
    """生成一句话建议"""
    if close < ma20 and rsi < 30:
        return "超卖关注"
    elif close > ma5 and ma5 > ma20:
        return "持股待涨"
    elif close < ma5 and ma5 > ma20:
        return "回调注意"
    elif close < ma20:
        return "观望为主"
    else:
        return "中性观察"

def main():
    parser = argparse.ArgumentParser(description='实时行情概览')
    parser.add_argument('-c', '--config', help='指定配置文件路径', default=None)
    args = parser.parse_args()

    config = load_config(args.config)
    stocks = load_stocks(config)
    if not stocks:
        print("⚠️ 股票池为空，请检查 config.json")
        return
        
    # 获取配置的止损比例
    default_loss_threshold = 0.0685
    if 'monitor' in config:
        default_loss_threshold = config['monitor'].get('loss_threshold', 0.0685)

    print(f"\n📊 实时行情概览 ({datetime.now().strftime('%H:%M:%S')})")
    
    # 定义列宽
    # 名称(8) 代码(10) 现价(8) 涨幅(8) 成本(8) 盈亏(8) 止损(8) 乖离(8) RSI(6) 趋势(6) 建议(8)
    headers = ["名称", "代码", "现价", "涨幅", "成本", "盈亏", "止损", "乖离", "RSI", "趋势", "建议"]
    widths =  [8,      10,     8,      8,      8,      8,      8,      8,      6,      6,      8]
    
    total_width = sum(widths) + len(widths) * 2
    print("-" * total_width)
    print_row(headers, widths)
    print("-" * total_width)

    for stock in stocks:
        try:
            code = stock['code']
            name = stock['name']
            cost = stock.get('cost', 0)
            
            # 获取日线数据 (用于计算技术指标)
            try:
                df_day = get_price(code, frequency='1d', count=30)
            except Exception:
                df_day = pd.DataFrame()
            
            # 获取实时数据 (1分钟线，包含精准的实时价格和昨收)
            # Ashare 的 1m 接口会返回 yt_close 等扩展字段
            try:
                df_rt = get_price(code, frequency='1m', count=1)
            except Exception:
                df_rt = pd.DataFrame()
            
            if df_day.empty and df_rt.empty:
                print(f"{name:<8} {code:<10} {'获取失败':<8}")
                continue

            # 默认使用日线数据初始化
            if not df_day.empty:
                close = df_day['close'].iloc[-1]
                prev_close = df_day['close'].iloc[-2] if len(df_day) > 1 else df_day['open'].iloc[-1]
                closes = df_day['close'].values
            else:
                # 只有实时数据的情况（极端情况）
                close = df_rt['close'].iloc[-1]
                prev_close = close # 无法计算涨跌幅
                closes = np.array([close])

            # 如果实时数据获取成功，优先使用实时数据更新价格和昨收
            if not df_rt.empty:
                try:
                    # 从 1m 数据中获取最新价
                    rt_close = float(df_rt['close'].iloc[-1])
                    
                    # 尝试获取昨收 (Ashare 1m 接口特有字段)
                    if 'yt_close' in df_rt.columns:
                        rt_prev_close = float(df_rt['yt_close'].iloc[-1])
                        if rt_prev_close > 0:
                            prev_close = rt_prev_close
                    
                    # 更新当前价格
                    if rt_close > 0:
                        close = rt_close
                        
                    # 如果日线数据的最后一天不是今天，或者实时数据更新，
                    # 我们可以尝试用实时价格替换日线序列的最后一个值，让指标更灵敏（可选）
                    # 这里为了指标稳定性，暂不替换日线序列，仅替换显示价格
                    
                except Exception as e:
                    # print(f"DEBUG: {name} rt parse error: {e}")
                    pass

            # 计算涨跌幅
            if prev_close > 0:
                change_pct = (close - prev_close) / prev_close * 100
            else:
                change_pct = 0
            
            # 调试信息：打印数据长度
            # print(f"DEBUG: {name} data len: {len(closes)}")
            
            # 安全获取指标函数
            def safe_get_last(arr, default=0):
                try:
                    if arr is None or len(arr) == 0:
                        return default
                    val = arr[-1]
                    if np.isnan(val):
                        return default
                    return val
                except:
                    return default

            # 计算MA
            try:
                ma5_values = MA(closes, 5)
                ma5 = safe_get_last(ma5_values)
                
                ma10_values = MA(closes, 10)
                ma10 = safe_get_last(ma10_values)
                
                ma20_values = MA(closes, 20)
                ma20 = safe_get_last(ma20_values)
                
                # 计算RSI
                rsi_values = RSI(closes, 6)
                rsi = safe_get_last(rsi_values, 50)
            except Exception as e:
                # print(f"DEBUG: {name} calc error: {e}")
                ma5 = ma10 = ma20 = 0
                rsi = 50
            
            # 计算MA5乖离率
            bias_ma5 = 0
            if ma5 > 0:
                bias_ma5 = (close - ma5) / ma5 * 100
            
            # 颜色处理 (终端显示)
            color_reset = "\033[0m"
            color_red = "\033[31m"
            color_green = "\033[32m"
            color_yellow = "\033[33m"
            
            price_color = color_red if change_pct > 0 else (color_green if change_pct < 0 else "")
            
            # 盈亏计算
            profit_pct_str = "-"
            profit_color = ""
            cost_str = "-"
            stop_loss_str = "-"
            
            if cost > 0:
                cost_str = f"{cost:.2f}"
                profit_pct = (close - cost) / cost * 100
                profit_pct_str = f"{profit_pct:.2f}%"
                profit_color = color_red if profit_pct > 0 else color_green
                
                # 止损价 (使用配置的比例)
                stop_loss = cost * (1 - default_loss_threshold)
                stop_loss_str = f"{stop_loss:.2f}"

            # 格式化输出
            trend = get_trend_desc(ma5, ma10, ma20, close)
            suggestion = get_suggestion(close, ma5, ma20, rsi)
            
            # 构建行数据
            row_data = [
                name,
                code,
                f"{close:.2f}",
                f"{change_pct:.2f}%",
                cost_str,
                profit_pct_str,
                stop_loss_str,
                f"{bias_ma5:.2f}%",
                f"{rsi:.1f}",
                trend,
                suggestion
            ]
            
            # 构建颜色数组
            row_colors = [
                "",          # 名称
                "",          # 代码
                price_color, # 现价
                price_color, # 涨幅
                "",          # 成本
                profit_color,# 盈亏
                color_yellow,# 止损
                "",          # 乖离
                "",          # RSI
                "",          # 趋势
                ""           # 建议
            ]
            
            print_row(row_data, widths, row_colors)
            
        except Exception as e:
            # print(f"DEBUG: Error details: {e}")
            print(f"❌ {stock['name']} 分析出错")

    print("-" * total_width)
    print("💡 提示: 红色代表盈利/上涨，绿色代表亏损/下跌")
    print("\n")

if __name__ == "__main__":
    main()
