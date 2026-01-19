#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
📊 个股K线详情展示 (基于字符绘图版)
基于 tstock 项目原理重写，不依赖 plotext，纯字符绘制 K 线和 MACD。
"""

import sys
import os
import argparse
import shutil
import numpy as np
import pandas as pd
from datetime import datetime

# 确保项目根目录在 sys.path 中
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.libs.Ashare import get_price
from src.libs.MyTT import MACD

# --- 绘图核心逻辑 (基于 tstock) ---

def translate(x: float, l1: float, h1: float, l2: float, h2: float) -> float:
    """
    将数值 x 从范围 [l1, h1] 映射到范围 [l2, h2]
    """
    if h1 == l1:
        return l2
    return (((x - l1) / (h1 - l1)) * (h2 - l2)) + l2

class TerminalChart:
    def __init__(self, width=None, height=None):
        ts = shutil.get_terminal_size()
        self.width = width if width else ts.columns
        self.height = height if height else ts.lines - 4 # 留出一些空间给头部信息
        
        # 颜色定义
        self.colors = {
            "reset": "\x1b[0m",
            "red": "\x1b[31m",
            "green": "\x1b[32m",
            "yellow": "\x1b[33m",
            "blue": "\x1b[34m",
            "magenta": "\x1b[35m",
            "cyan": "\x1b[36m",
            "white": "\x1b[37m",
            "bg_default": "" 
        }

    def render(self, df, title=""):
        # 分配高度：K线图占全部高度 (除去边框)
        kline_height = self.height - 2
        
        # 使用 Braille 进行 K 线绘制 (分辨率: 宽2x, 高4x)
        self.braille_width = self.width * 2
        self.braille_height = kline_height * 4
        self.braille_grid = np.zeros((self.braille_height, self.braille_width), dtype=bool)
        self.color_grid = np.full((kline_height, self.width), None, dtype=object)
        
        self._draw_kline_braille(df, 0, self.braille_height, title)
            
        # 输出画布
        self._print_canvas_braille(kline_height, title)

        # 检查是否发生截断并提示
        unit_width = 4
        plot_width = self.width - 2
        capacity = (plot_width - 8) // unit_width
        if len(df) > capacity:
            print(f"{self.colors['yellow']}⚠️  因终端宽度限制，仅显示最近 {capacity} 根K线 (共 {len(df)} 根)。可使用 -w 参数指定宽度。{self.colors['reset']}")

    def _draw_kline_braille(self, df, start_y, height, title):
        # 数据准备
        # 每个 K 线占用 3 个 Braille 列宽 (物理宽度 1.5 字符)
        # 加上间隔 1 列 (物理宽度 0.5 字符)
        # Braille Grid 上的宽度单位
        b_unit_width = 6 # 3 cols body + 3 cols gap? No.
        # Let's map to physical chars to be consistent with existing layout logic but with higher precision
        # Physical: 1 char = 2 braille cols
        # We want K-line body to be distinct. 
        # Previous: unit_width = 4 chars. Body = 3 chars.
        # Now we can use finer granularity. 
        # Let's keep physical layout roughly same but draw with braille lines.
        
        # Braille unit width
        b_unit_width = 8 # 4 physical chars * 2
        
        plot_width_chars = self.width - 2
        # capacity
        capacity = (plot_width_chars - 4) // 4 # same as char mode
        
        if df.empty:
            return

        visible_count = min(len(df), capacity)
        data = df.tail(visible_count).reset_index(drop=True)
        
        # 计算价格范围
        high_max = data['high'].max()
        low_min = data['low'].min()
        
        if high_max == low_min:
            high_max += 0.1
            
        y_top = 0 
        y_bottom = height - 1
        
        # Start drawing
        # Left margin 2 chars -> 4 braille cols
        b_x_start = 4 
        
        for i, row in data.iterrows():
            b_x = b_x_start + i * b_unit_width
            if b_x + b_unit_width >= self.braille_width - 10:
                break
                
            open_p = row['open']
            close_p = row['close']
            high_p = row['high']
            low_p = row['low']
            
            # Color
            if close_p >= open_p:
                color = self.colors["red"]
            else:
                color = self.colors["green"]
            
            # Map coordinates
            y_open = int(translate(open_p, low_min, high_max, y_bottom, y_top))
            y_close = int(translate(close_p, low_min, high_max, y_bottom, y_top))
            y_high = int(translate(high_p, low_min, high_max, y_bottom, y_top))
            y_low = int(translate(low_p, low_min, high_max, y_bottom, y_top))
            
            # K-line structure in Braille Grid:
            # Center line: at b_x + 3 (middle of 0..7) -> no, 0..7 is 8 cols. 
            # Let's use 5 cols for candle body (2.5 chars), 3 cols gap.
            # Center of body: b_x + 2
            
            center_x = b_x + 3
            
            # Determine Body Range (y coordinates)
            s = min(y_open, y_close)
            e = max(y_open, y_close)
            
            # 1. Draw Shadow (High to Low)
            # Avoid drawing inside the body [s, e]
            # Draw Upper Shadow: from y_high to s
            # Draw Lower Shadow: from e to y_low
            
            # Upper Shadow
            h_start = min(y_high, y_low) # actually y_high is numerically smaller if top is 0? 
            # Wait, translate maps value to [y_bottom, y_top].
            # High price -> y_top (numerically small)
            # Low price -> y_bottom (numerically large)
            
            # Let's re-verify coordinates:
            # y=0 is top. 
            # y_high should be <= s (top of body)
            # y_low should be >= e (bottom of body)
            
            real_top = min(y_high, y_low) # should be y_high
            real_bottom = max(y_high, y_low) # should be y_low
            
            # Draw Top Shadow (from real_top to s)
            for y in range(real_top, s):
                if 0 <= y < height:
                    self.braille_grid[y, center_x] = True
                    self._set_color(y, center_x, color)
                    
            # Draw Bottom Shadow (from e+1 to real_bottom)
            for y in range(e + 1, real_bottom + 1):
                if 0 <= y < height:
                    self.braille_grid[y, center_x] = True
                    self._set_color(y, center_x, color)
            
            # 2. Draw Body (Open to Close)
            # Hollow body: Outline only
            s = min(y_open, y_close)
            e = max(y_open, y_close)
            
            # Body width: let's say 5 pixels (indices -2 to +2 around center)
            # center_x - 2 to center_x + 2
            body_left = center_x - 2
            body_right = center_x + 2
            
            # Top and Bottom horizontal lines
            for x in range(body_left, body_right + 1):
                if 0 <= s < height: 
                    self.braille_grid[s, x] = True
                    self._set_color(s, x, color)
                if 0 <= e < height: 
                    self.braille_grid[e, x] = True
                    self._set_color(e, x, color)
            
            # Side vertical lines
            # If s == e (Doji), it's just a horizontal line (already drawn above)
            if s != e:
                for y in range(s, e + 1):
                    if 0 <= y < height:
                        self.braille_grid[y, body_left] = True
                        self.braille_grid[y, body_right] = True
                        self._set_color(y, body_left, color)
                        self._set_color(y, body_right, color)
                        
                        # Clear inside (optional, but grid is initialized to False)
                        # We only draw outline, so inside remains empty (False)
            
        # Draw Y Axis Labels
        self.labels = [] 
        y_steps = [0, height//2, height-1] 
        price_steps = [high_max, (high_max+low_min)/2, low_min]
        
        for vy, p in zip(y_steps, price_steps):
            label = f"{p:.2f}"
            label_x = self.width - len(label) - 1
            real_y = vy // 4
            
            if 0 <= real_y < (height // 4) and 0 <= label_x < self.width:
                for k, char in enumerate(label):
                     self.labels.append((real_y, label_x + k, char, self.colors["cyan"]))
                     # Clear braille under label
                     base_px = (label_x + k) * 2
                     base_py = real_y * 4
                     self.braille_grid[base_py:base_py+4, base_px:base_px+2] = False

        # X Axis Labels
        step = max(1, visible_count // 3)
        for i in range(0, visible_count, step):
            row = data.iloc[i]
            if 'day' in row:
                if isinstance(row['day'], str):
                    date_str = row['day'][5:] 
                else:
                    date_str = row['day'].strftime('%m-%d')
                
                # Calculate physical x position
                # b_x = b_x_start + i * b_unit_width
                # physical x = b_x / 2
                x = (b_x_start + i * b_unit_width) // 2
                real_y = (height // 4) - 1 # Bottom
                
                if x + len(date_str) < self.width - 5:
                    for k, char in enumerate(date_str):
                        self.labels.append((real_y, x + k, char, self.colors["white"]))
                        # Clear braille
                        base_px = (x + k) * 2
                        base_py = real_y * 4
                        self.braille_grid[base_py:base_py+4, base_px:base_px+2] = False

    def _set_color(self, braille_y, braille_x, color):
        char_y = braille_y // 4
        char_x = braille_x // 2
        if 0 <= char_y < self.color_grid.shape[0] and 0 <= char_x < self.width:
            self.color_grid[char_y, char_x] = color

    def render_trend(self, df, title="", yt_close=None):
        """绘制分时图 (使用 Braille 字符优化显示)"""
        # Split height: 70% for price, 30% for MACD
        total_height = self.height - 2
        price_height = int(total_height * 0.7)
        macd_height = total_height - price_height
        
        # Braille 画布分辨率: 2x 宽, 4x 高
        self.braille_width = self.width * 2
        self.braille_height = total_height * 4
        self.braille_grid = np.zeros((self.braille_height, self.braille_width), dtype=bool)
        self.color_grid = np.full((total_height, self.width), None, dtype=object)
        
        # 1. Draw Price Trend
        self._draw_trend_braille(df, title, yt_close, height=price_height*4)
        
        # 2. Draw MACD
        # Calculate MACD
        try:
            close_prices = df['close'].values
            # Fast=12, Slow=26, Signal=9 (standard settings)
            dif, dea, macd_bar = MACD(close_prices)
            df['DIF'] = dif
            df['DEA'] = dea
            df['MACD'] = macd_bar
            
            # Draw MACD in the bottom section
            self._draw_macd_braille(df, start_y=price_height*4, height=macd_height*4)
        except Exception as e:
            # If MACD fails (e.g. not enough data), just ignore
            pass

        self._print_canvas_braille(total_height, title)
        self._print_time_labels(df)

    def _draw_trend_braille(self, df, title, yt_close=None, height=None):
        if height is None: height = self.braille_height
        
        plot_width_chars = self.width - 2
        plot_width_pixels = plot_width_chars * 2
        
        if df.empty: return
        
        # Calculate min/max
        closes = df['close'].values
        p_max = closes.max()
        p_min = closes.min()
        
        if yt_close:
            limit = max(abs(p_max - yt_close), abs(p_min - yt_close))
            if limit == 0: limit = yt_close * 0.01
            high_max = yt_close + limit
            low_min = yt_close - limit
        else:
            high_max = p_max
            low_min = p_min
            if high_max == low_min:
                high_max += 0.01
                low_min -= 0.01
        
        y_top = 0
        y_bottom = height - 1
        
        # Draw reference line
        if yt_close:
            y_ref = int(translate(yt_close, low_min, high_max, y_bottom, y_top))
            if 0 <= y_ref < height:
                for x in range(4, self.braille_width - 4, 4): # Dashed
                    self.braille_grid[y_ref, x] = True
                    self.braille_grid[y_ref, x+1] = True
                    # Set color for the reference line row
                    char_y = y_ref // 4
                    char_x = x // 2
                    if 0 <= char_y < self.color_grid.shape[0] and 0 <= char_x < self.width:
                        if self.color_grid[char_y, char_x] is None:
                             self.color_grid[char_y, char_x] = self.colors["white"]

        # Draw Curve
        count = len(closes)
        if count > 1:
            for i in range(count - 1):
                p1 = closes[i]
                p2 = closes[i+1]
                
                # Map to pixels (start from x=4 pixels, i.e., 2 chars padding)
                x1 = int(4 + i * (plot_width_pixels - 1) / (count - 1))
                x2 = int(4 + (i+1) * (plot_width_pixels - 1) / (count - 1))
                
                y1 = int(translate(p1, low_min, high_max, y_bottom, y_top))
                y2 = int(translate(p2, low_min, high_max, y_bottom, y_top))
                
                color = self.colors["white"]
                if yt_close:
                    if p2 >= yt_close: color = self.colors["red"]
                    else: color = self.colors["green"]
                
                # Bresenham-like line drawing
                points = self._get_line_points(x1, y1, x2, y2)
                for px, py in points:
                    if 0 <= py < height and 0 <= px < self.braille_width:
                        self.braille_grid[py, px] = True
                        # Update color grid
                        char_y = py // 4
                        char_x = px // 2
                        if 0 <= char_y < self.color_grid.shape[0] and 0 <= char_x < self.width:
                            self.color_grid[char_y, char_x] = color
        elif count == 1:
             # Draw single point
             p1 = closes[0]
             x1 = 4
             y1 = int(translate(p1, low_min, high_max, y_bottom, y_top))
             if 0 <= y1 < height:
                 self.braille_grid[y1, x1] = True
                 char_y = y1 // 4
                 char_x = x1 // 2
                 if 0 <= char_y < self.color_grid.shape[0] and 0 <= char_x < self.width:
                     color = self.colors["white"]
                     if yt_close:
                         if p1 >= yt_close: color = self.colors["red"]
                         else: color = self.colors["green"]
                     self.color_grid[char_y, char_x] = color

        # Labels (reuse logic but map to chars)
        self.labels = []
        y_steps = [0, height//2, height-1]
        price_steps = [high_max, (high_max+low_min)/2, low_min]
        
        for vy, p in zip(y_steps, price_steps):
            pct = 0.0
            if yt_close:
                pct = (p - yt_close) / yt_close * 100
            label = f"{p:.2f}"
            if yt_close:
                label += f" {pct:+.2f}%"
            label_x = self.width - len(label) - 1
            real_y = vy // 4 # Convert back to char coordinates
            
            if 0 <= real_y < (height // 4) and 0 <= label_x < self.width:
                 for k, char in enumerate(label):
                     self.labels.append((real_y, label_x + k, char, self.colors["cyan"]))
                     # Clear braille pixels under label
                     base_px = (label_x + k) * 2
                     base_py = real_y * 4
                     self.braille_grid[base_py:base_py+4, base_px:base_px+2] = False
                     
    def _draw_macd_braille(self, df, start_y, height):
        plot_width_chars = self.width - 2
        plot_width_pixels = plot_width_chars * 2
        count = len(df)
        if count == 0: return

        # Prepare Data
        dif = df['DIF'].fillna(0).values
        dea = df['DEA'].fillna(0).values
        macd = df['MACD'].fillna(0).values
        
        # Calculate Range (min/max of all 3 lines)
        all_vals = np.concatenate([dif, dea, macd])
        v_max = all_vals.max()
        v_min = all_vals.min()
        
        # Center 0 if possible, or at least ensure range covers 0
        if v_max > 0 and v_min > 0: v_min = 0
        if v_max < 0 and v_min < 0: v_max = 0
        if v_max == v_min: v_max += 0.001

        y_top = start_y
        y_bottom = start_y + height - 1
        
        # Draw Zero Line
        y_zero = int(translate(0, v_min, v_max, y_bottom, y_top))
        if y_top <= y_zero <= y_bottom:
             for x in range(4, self.braille_width - 4, 4): 
                self.braille_grid[y_zero, x] = True
                self.braille_grid[y_zero, x+1] = True
                self._set_color(y_zero, x, self.colors["white"])

        # 1. Draw MACD Bar (Histogram)
        for i in range(count):
             val = macd[i]
             
             # X coordinate
             if count > 1:
                 x = int(4 + i * (plot_width_pixels - 1) / (count - 1))
             else:
                 x = 4
             
             y_val = int(translate(val, v_min, v_max, y_bottom, y_top))
             
             # Color Logic for MACD Histogram
             # Standard Chinese stock market convention:
             # Red for positive MACD, Green for negative MACD
             # However, some variations use Red for increasing MACD, Green for decreasing
             # But the most standard is based on the value itself being > 0 or < 0
             # User says "color is not correct", maybe they mean the growth/decline?
             # Let's stick to simple Value > 0 -> Red, Value < 0 -> Green first.
             # Wait, in the image provided by user (if any), I cannot see.
             # But typical MACD:
             # If MACD > 0 and increasing -> Bright Red
             # If MACD > 0 and decreasing -> Dark Red (or hollow red)
             # If MACD < 0 and decreasing -> Bright Green
             # If MACD < 0 and increasing -> Dark Green
             # Since we only have one Red and one Green:
             # Let's just use Red for > 0, Green for < 0.
             
             # Check if the user meant:
             # "量柱" usually refers to Volume, but here we are talking about MACD bar.
             # In MACD, usually:
             # val > 0 -> Red
             # val < 0 -> Green
             # My code was: color = self.colors["red"] if val > 0 else self.colors["green"]
             # This seems correct for standard definitions.
             
             # BUT, if the user says "not correct", maybe they want:
             # Red if val >= 0
             # Green if val < 0
             
             # Let's look at the previous code:
             # color = self.colors["red"] if val > 0 else self.colors["green"]
             
             # Maybe the user means Volume bars in K-line chart?
             # "量柱" usually means Volume.
             # But the context is "分时图能增加macd 吗", so likely MACD bars.
             
             # Let's try to refine based on standard A-share MACD:
             # MACD > 0 -> Red
             # MACD < 0 -> Green
             
             # Wait, maybe the issue is that I used > 0 for Red, so 0 is Green?
             # Let's change to >= 0 is Red.
             
             color = self.colors["red"] if val >= 0 else self.colors["green"]
             
             # Draw vertical bar from 0 to val
             s = min(y_zero, y_val)
             e = max(y_zero, y_val)
             
             for y in range(s, e + 1):
                 if y_top <= y <= y_bottom:
                     self.braille_grid[y, x] = True
                     # Make bar slightly thicker (2px) if space allows? 
                     # x is pixel coordinate. 
                     # Let's keep it 1px for precision or 2px for visibility?
                     # 1px is fine.
                     self._set_color(y, x, color)

        # 2. Draw DIF (White) and DEA (Yellow) Curves
        self._draw_curve_braille(dif, v_min, v_max, y_top, y_bottom, plot_width_pixels, self.colors["white"])
        self._draw_curve_braille(dea, v_min, v_max, y_top, y_bottom, plot_width_pixels, self.colors["yellow"])
        
        # Draw Labels (Max/Min) on the right
        # Max
        label_max = f"{v_max:.2f}"
        label_min = f"{v_min:.2f}"
        
        # Helper to draw label
        def draw_label(val_str, y_pos_braille, color):
            real_y = y_pos_braille // 4
            label_x = self.width - len(val_str) - 1
            if 0 <= real_y < self.color_grid.shape[0] and 0 <= label_x < self.width:
                for k, char in enumerate(val_str):
                     self.labels.append((real_y, label_x + k, char, color))
                     base_px = (label_x + k) * 2
                     base_py = real_y * 4
                     self.braille_grid[base_py:base_py+4, base_px:base_px+2] = False

        draw_label(label_max, y_top, self.colors["cyan"])
        draw_label(label_min, y_bottom, self.colors["cyan"])

    def _draw_curve_braille(self, values, v_min, v_max, y_top, y_bottom, plot_width_pixels, color):
        count = len(values)
        if count <= 1: return
        
        # 使用更平滑的连线算法
        # 为了解决断点和不清晰，我们先计算所有点坐标
        pts = []
        for i in range(count):
             val = values[i]
             
             if count > 1:
                 x = int(4 + i * (plot_width_pixels - 1) / (count - 1))
             else:
                 x = 4
                 
             y = int(translate(val, v_min, v_max, y_bottom, y_top))
             pts.append((x, y))
             
        # 连接相邻点
        for i in range(count - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i+1]
            
            # 使用改进的 Bresenham 算法绘制，确保线条连续且不重复（thin line）
            # 之前的算法可能在斜率较大时产生并行的像素点导致“双层”
            # 标准 Bresenham 应该是一像素宽的。
            # 可能的问题是 Braille 转换时，或者坐标计算时的精度问题。
            
            # 另外，为了让线更清晰，我们可以不做任何抗锯齿，只画最纯粹的线。
            points = self._get_line_points(x1, y1, x2, y2)
            for px, py in points:
                if y_top <= py <= y_bottom and 0 <= px < self.braille_width:
                    # 只有当该位置之前没有被占用，或者被同色占用时才绘制？
                    # 其实直接覆盖即可。
                    # “双层”现象通常是因为 y1, y2 跨度大，x1, x2 跨度小，导致竖直线条密集。
                    # 或者是因为 Braille 字符集本身的问题？
                    # 比如 (0,0) 和 (0,1) 点亮，看起来像两层。
                    # 这是 Braille 的特性。如果想要“线”细，就得确保只有一个点宽。
                    
                    self.braille_grid[py, px] = True
                    self._set_color(py, px, color)

    def _get_line_points(self, x1, y1, x2, y2):
        points = []
        dx = abs(x2 - x1)
        dy = abs(y2 - y1)
        x, y = x1, y1
        sx = 1 if x1 < x2 else -1
        sy = 1 if y1 < y2 else -1
        
        if dx > dy:
            err = dx / 2.0
            while x != x2:
                points.append((x, y))
                err -= dy
                if err < 0:
                    y += sy
                    err += dx
                x += sx
        else:
            err = dy / 2.0
            while y != y2:
                points.append((x, y))
                err -= dx
                if err < 0:
                    x += sx
                    err += dy
                y += sy
        points.append((x, y))
        return points

    def _print_canvas_braille(self, kline_height, title):
        print("\n")
        self._print_border_top(title)
        
        labels_map = {}
        if hasattr(self, 'labels'):
            for ly, lx, lchar, lcolor in self.labels:
                labels_map[(ly, lx)] = (lchar, lcolor)
        
        # Braille dots mapping
        # 1 4
        # 2 5
        # 3 6
        # 7 8
        # Offset:
        # (0,0)->1, (0,1)->2, (0,2)->4, (0,3)->64
        # (1,0)->8, (1,1)->16, (1,2)->32, (1,3)->128
        pixel_map = [
            [0x01, 0x08],
            [0x02, 0x10],
            [0x04, 0x20],
            [0x40, 0x80]
        ]

        for y in range(kline_height):
            line = "│"
            last_color = self.colors["reset"]
            
            for x in range(1, self.width - 1):
                # Check label first
                if (y, x) in labels_map:
                    char, color = labels_map[(y, x)]
                else:
                    # Construct Braille char
                    code = 0x2800
                    base_px = x * 2
                    base_py = y * 4
                    
                    has_dot = False
                    for dy in range(4):
                        for dx in range(2):
                            if self.braille_grid[base_py + dy, base_px + dx]:
                                code |= pixel_map[dy][dx]
                                has_dot = True
                    
                    if has_dot:
                        char = chr(code)
                        color = self.color_grid[y, x] if self.color_grid[y, x] else self.colors["white"]
                    else:
                        char = " "
                        color = self.colors["reset"]
                
                if color != last_color:
                    line += color
                    last_color = color
                line += char
            
            line += self.colors["reset"]
            line += "│"
            print(line)

        self._print_border_bottom()

    def _print_time_labels(self, df):
        if df.empty: return
        times = df.index
        count = len(times)
        
        indices = [0, count // 2, count - 1]
        line_chars = [" "] * self.width
        
        plot_width = self.width - 2
        
        for idx in indices:
            t = times[idx]
            if hasattr(t, 'strftime'):
                t_str = t.strftime("%H:%M")
            else:
                t_str = str(t)[-8:-3]
            
            if count > 1:
                x = int(2 + idx * (plot_width - 1) / (count - 1))
            else:
                x = 2 # Default to start if only 1 point
            
            # Adjust alignment
            if idx == count - 1:
                x = x - len(t_str) + 1
            elif idx == count // 2:
                x = x - len(t_str) // 2
            
            x = max(0, min(x, self.width - len(t_str)))
            
            for k, char in enumerate(t_str):
                if 0 <= x + k < self.width:
                    line_chars[x + k] = char
                    
        print(f"{self.colors['reset']}{''.join(line_chars)}")

    def _print_canvas(self, kline_height, title):
        print("\n")
        
        # 绘制顶部边框
        self._print_border_top(title)
        
        # 绘制内容区域
        # 将 labels 转为 dict 以便快速查找: labels_map[(y, x)] = (char, color)
        labels_map = {}
        if hasattr(self, 'labels'):
            for ly, lx, lchar, lcolor in self.labels:
                labels_map[(ly, lx)] = (lchar, lcolor)

        for y in range(kline_height):
            # 对应的虚拟坐标
            vy_top = y * 2
            vy_bottom = y * 2 + 1
            
            line = "│" # 左边框
            last_color = self.colors["reset"]
            
            # 遍历每一列 (除去左右边框)
            for x in range(1, self.width - 1):
                color_top = self.virtual_canvas[vy_top, x]
                color_bottom = self.virtual_canvas[vy_bottom, x]
                
                # 确定字符和颜色
                char = " "
                color = self.colors["reset"]
                
                if color_top and color_bottom:
                    # 上下都有像素 -> 全块
                    char = "█"
                    # 如果颜色不同，优先取上面的颜色或者做特殊处理？
                    # 简化处理：通常同一列的 K 线颜色是一致的
                    color = color_top 
                elif color_top:
                    # 只有上面有像素 -> 上半块
                    char = "▀"
                    color = color_top
                elif color_bottom:
                    # 只有下面有像素 -> 下半块
                    char = "▄"
                    color = color_bottom
                else:
                    # 都是空的，检查是否有标签
                    if (y, x) in labels_map:
                        char, color = labels_map[(y, x)]
                    else:
                        char = " "
                        color = self.colors["reset"]
                
                # 优化：只在颜色变化时输出颜色代码
                if color != last_color:
                    line += color
                    last_color = color
                
                line += char
            
            line += self.colors["reset"]
            line += "│" # 右边框
            print(line)

        # 绘制底部边框
        self._print_border_bottom()

    def _print_border_top(self, title):
        title_str = f" {title} "
        border = "┌" + "─" * (self.width - 2) + "┐"
        
        if len(title_str) < self.width - 2:
            mid = self.width // 2 - len(title_str) // 2
            # 替换中间部分为标题
            border = border[:mid] + title_str + border[mid+len(title_str):]
            
        print(border)

    def _print_border_bottom(self):
        print("└" + "─" * (self.width - 2) + "┘")

    def _draw_trend_virtual(self, df, start_y, height, title, yt_close=None):
        plot_width = self.width - 2
        if df.empty: return
        
        # Calculate min/max
        closes = df['close'].values
        p_max = closes.max()
        p_min = closes.min()
        
        if yt_close:
            limit = max(abs(p_max - yt_close), abs(p_min - yt_close))
            if limit == 0: limit = yt_close * 0.01
            high_max = yt_close + limit
            low_min = yt_close - limit
        else:
            high_max = p_max
            low_min = p_min
            if high_max == low_min:
                high_max += 0.01
                low_min -= 0.01
        
        y_top = 0
        y_bottom = height - 1
        
        # Draw reference line
        if yt_close:
            y_ref = int(translate(yt_close, low_min, high_max, y_bottom, y_top))
            if 0 <= y_ref < height:
                for x in range(2, self.width - 2, 2): # Dashed
                    self.virtual_canvas[y_ref, x] = self.colors["white"]

        # Draw Curve
        count = len(closes)
        for i in range(count - 1):
            p1 = closes[i]
            p2 = closes[i+1]
            
            x1 = int(2 + i * (plot_width - 1) / (count - 1))
            x2 = int(2 + (i+1) * (plot_width - 1) / (count - 1))
            
            y1 = int(translate(p1, low_min, high_max, y_bottom, y_top))
            y2 = int(translate(p2, low_min, high_max, y_bottom, y_top))
            
            color = self.colors["white"]
            if yt_close:
                if p2 >= yt_close: color = self.colors["red"]
                else: color = self.colors["green"]
            
            if x1 == x2:
                s = min(y1, y2)
                e = max(y1, y2)
                for y in range(s, e + 1):
                    if 0 <= y < height:
                        self.virtual_canvas[y, x1] = color
            else:
                dx = x2 - x1
                dy = y2 - y1
                for k in range(dx + 1):
                    x = x1 + k
                    y = int(y1 + dy * k / dx)
                    if 0 <= y < height and 0 <= x < self.width:
                        self.virtual_canvas[y, x] = color

        # Labels
        self.labels = []
        y_steps = [0, height//2, height-1]
        price_steps = [high_max, (high_max+low_min)/2, low_min]
        
        for vy, p in zip(y_steps, price_steps):
            pct = 0.0
            if yt_close:
                pct = (p - yt_close) / yt_close * 100
            label = f"{p:.2f}"
            if yt_close:
                label += f" {pct:+.2f}%"
            label_x = self.width - len(label) - 1
            real_y = vy // 2
            if 0 <= real_y < (height // 2) and 0 <= label_x < self.width:
                 for k, char in enumerate(label):
                     self.labels.append((real_y, label_x + k, char, self.colors["cyan"]))
                     # Clear virtual canvas area for label to avoid overlap
                     if real_y * 2 < height: self.virtual_canvas[real_y * 2, label_x + k] = None
                     if real_y * 2 + 1 < height: self.virtual_canvas[real_y * 2 + 1, label_x + k] = None

    def _draw_kline_virtual(self, df, start_y, height, title):
        # 数据准备
        unit_width = 4 
        plot_width = self.width - 2
        
        if df.empty:
            return

        visible_count = min(len(df), (plot_width - 8) // unit_width)
        data = df.tail(visible_count).reset_index(drop=True)
        
        # 计算价格范围
        high_max = data['high'].max()
        low_min = data['low'].min()
        
        if high_max == low_min:
            high_max += 0.1
            
        # 绘图区域坐标范围 (虚拟坐标系)
        # 高度是 height (已经乘过2了)
        y_top = 0 # 相对坐标
        y_bottom = height - 1
        
        # 绘制 K 线
        x_start = 2 # 留出左边框
        
        for i, row in data.iterrows():
            x = x_start + i * unit_width
            if x + 2 >= self.width - 8:
                break
                
            open_p = row['open']
            close_p = row['close']
            high_p = row['high']
            low_p = row['low']
            
            # 颜色确定
            if close_p >= open_p:
                color = self.colors["red"]
            else:
                color = self.colors["green"]
                
            # 映射坐标 (虚拟坐标)
            y_open = int(translate(open_p, low_min, high_max, y_bottom, y_top))
            y_close = int(translate(close_p, low_min, high_max, y_bottom, y_top))
            y_high = int(translate(high_p, low_min, high_max, y_bottom, y_top))
            y_low = int(translate(low_p, low_min, high_max, y_bottom, y_top))
            
            # 1. 绘制影线 (中间列)
            center_x = x + 1
            # 确保影线至少有1个像素
            h_start = min(y_high, y_low)
            h_end = max(y_high, y_low)
            
            # 强制影线修正 (在虚拟坐标系下，分辨率更高，可能不需要太激进的修正)
            # 但为了保险，还是确保如果 high != low，至少有一点长度
            if high_p != low_p and h_start == h_end:
                # 如果原来的价格有差，但映射到一个点，尝试拉伸
                 pass 

            for y in range(h_start, h_end + 1):
                if 0 <= y < height:
                    self.virtual_canvas[y, center_x] = color
                
            # 2. 绘制实体 (覆盖 3 列)
            s = min(y_open, y_close)
            e = max(y_open, y_close)
            
            # 十字星特殊处理
            is_doji = False
            if s == e:
                diff_pct = abs(close_p - open_p) / open_p if open_p > 0 else 0
                if diff_pct < 0.003:
                    is_doji = True
            
            for y in range(s, e + 1):
                if 0 <= y < height:
                    for dx in range(3): 
                        # 十字星逻辑在虚拟像素下稍显复杂，简单起见：
                        # 如果是十字星，只画中间一行
                        if is_doji:
                             if dx == 1 or y == (s+e)//2: # 简化：十字星全填色，靠形状区分? 
                                 # 虚拟像素下，十字星就是一条细线 (1px)，正好
                                 self.virtual_canvas[y, x + dx] = color
                        else:
                            self.virtual_canvas[y, x + dx] = color

        # 绘制 Y 轴标签 (直接修改 virtual_canvas 不太方便，因为标签是字符)
        # 我们需要在 render 的最后阶段叠加标签，或者将标签也栅格化到 virtual_canvas?
        # 标签是字符，无法半像素渲染。
        # 方案：在 render 循环中，如果该位置没有像素，则尝试绘制标签字符
        
        # 保存标签信息供 render 使用
        self.labels = [] # (y, x, char, color)
        
        y_steps = [0, height//2, height-1] # 虚拟坐标
        price_steps = [high_max, (high_max+low_min)/2, low_min]
        
        for vy, p in zip(y_steps, price_steps):
            label = f"{p:.2f}"
            label_x = self.width - len(label) - 1
            # 转换回物理坐标 y
            real_y = vy // 2
            
            if 0 <= real_y < (height // 2) and 0 <= label_x < self.width:
                for k, char in enumerate(label):
                     self.labels.append((real_y, label_x + k, char, self.colors["cyan"]))

        # X 轴标签
        step = max(1, visible_count // 3)
        for i in range(0, visible_count, step):
            row = data.iloc[i]
            if 'day' in row:
                if isinstance(row['day'], str):
                    date_str = row['day'][5:] 
                else:
                    date_str = row['day'].strftime('%m-%d')
                
                x = x_start + i * unit_width
                real_y = (height // 2) - 1 # 底部
                
                if x + len(date_str) < self.width - 5:
                    for k, char in enumerate(date_str):
                        self.labels.append((real_y, x + k, char, self.colors["white"]))


    def _draw_macd(self, df, start_y, height):
        pass
        # self._draw_box(start_y, height)
        # 
        # # 标题
        # title = " MACD (12, 26, 9) "
        # for i, char in enumerate(title):
        #     self.canvas[start_y, 2 + i] = char
        # 
        # # 数据准备 (逻辑同上)
        # plot_width = self.width - 2
        # visible_count = min(len(df), plot_width - 10)
        # data = df.tail(visible_count).reset_index(drop=True)
        # 
        # # MACD 值范围 (包含 DIF, DEA, MACD柱)
        # # 需要统一 scale
        # vals = []
        # if 'DIF' in data.columns: vals.extend(data['DIF'].tolist())
        # if 'DEA' in data.columns: vals.extend(data['DEA'].tolist())
        # if 'MACD' in data.columns: vals.extend(data['MACD'].tolist())
        # 
        # if not vals:
        #     return
        #     
        # v_max = max(vals)
        # v_min = min(vals)
        # 
        # # 确保 0 线在中间或者合适位置
        # if v_max > 0 and v_min > 0: v_min = 0
        # if v_max < 0 and v_min < 0: v_max = 0
        # 
        # if v_max == v_min: v_max += 0.01
        # 
        # y_top = start_y + 1
        # y_bottom = start_y + height - 2
        # 
        # # 0 线坐标
        # y_zero = int(translate(0, v_min, v_max, y_bottom, y_top))
        # 
        # # 绘制 0 线
        # if y_top <= y_zero <= y_bottom:
        #     for x in range(1, self.width - 1):
        #         self.canvas[y_zero, x] = "-"
        #         self.color_map[y_zero, x] = self.colors["white"]
        #
        # x_start = 2
        # 
        # for i, row in data.iterrows():
        #     x = x_start + i
        #     if x >= self.width - 8:
        #         break
        #     
        #     # 1. 绘制 MACD 柱状图
        #     macd_val = row['MACD']
        #     y_macd = int(translate(macd_val, v_min, v_max, y_bottom, y_top))
        #     
        #     color = self.colors["red"] if macd_val > 0 else self.colors["green"]
        #     
        #     # 从 0 线画到 y_macd
        #     start_bar = min(y_zero, y_macd)
        #     end_bar = max(y_zero, y_macd)
        #     
        #     # 确保不越界
        #     start_bar = max(y_top, start_bar)
        #     end_bar = min(y_bottom, end_bar)
        #     
        #     for y in range(start_bar, end_bar + 1):
        #         # 如果是 0 线位置，且柱子很短，至少画一个点
        #         if y == y_zero and start_bar == end_bar:
        #              self.canvas[y, x] = "■"
        #         else:
        #             self.canvas[y, x] = "┃" # 或者 █
        #         self.color_map[y, x] = color
        #         
        #     # 2. 绘制 DIF (白线) 和 DEA (黄线)
        #     # 使用点 . 或 *
        #     dif_val = row['DIF']
        #     dea_val = row['DEA']
        #     
        #     y_dif = int(translate(dif_val, v_min, v_max, y_bottom, y_top))
        #     y_dea = int(translate(dea_val, v_min, v_max, y_bottom, y_top))
        #     
        #     if y_top <= y_dif <= y_bottom:
        #         self.canvas[y_dif, x] = "•"
        #         self.color_map[y_dif, x] = self.colors["white"]
        #         
        #     if y_top <= y_dea <= y_bottom:
        #         # 如果重叠，优先显示 DIF? 或者混合显示? 
        #         # 这里简单覆盖
        #         if self.canvas[y_dea, x] == "•": 
        #             self.canvas[y_dea, x] = "*" # 重叠
        #         else:
        #             self.canvas[y_dea, x] = "•"
        #         self.color_map[y_dea, x] = self.colors["yellow"]

    def _draw_box(self, start_y, height):
        # 绘制边框
        # Top
        for x in range(self.width):
            self.canvas[start_y, x] = "─"
        # Bottom
        for x in range(self.width):
            self.canvas[start_y + height - 1, x] = "─"
        # Left & Right
        for y in range(start_y, start_y + height):
            self.canvas[y, 0] = "│"
            self.canvas[y, self.width - 1] = "│"
        # Corners
        self.canvas[start_y, 0] = "┌"
        self.canvas[start_y, self.width - 1] = "┐"
        self.canvas[start_y + height - 1, 0] = "└"
        self.canvas[start_y + height - 1, self.width - 1] = "┘"


# def calculate_macd(df):
#     """计算MACD指标"""
#     try:
#         CLOSE = df.close.values
#         DIF, DEA, MACD_VAL = MACD(CLOSE)
#         return DIF, DEA, MACD_VAL
#     except Exception as e:
#         print(f"MACD计算失败: {e}")
#         return None, None, None

def main():
    parser = argparse.ArgumentParser(description='个股K线详情展示 (Terminal版)')
    parser.add_argument('code', help='股票代码 (如: sh600519)')
    parser.add_argument('-f', '--freq', choices=['1d', '60m'], default='1d', help='K线频率 (1d: 日线, 60m: 60分钟)')
    parser.add_argument('-n', '--num', type=int, default=20, help='K线数量 (默认: 20)')
    parser.add_argument('-w', '--width', type=int, help='强制指定绘图宽度 (默认: 自动适应终端)')
    parser.add_argument('-t', '--trend', action='store_true', help='显示今日分时图')
    args = parser.parse_args()
    
    code = args.code
    freq = args.freq
    
    # 自动补全代码前缀
    if not (code.startswith('sh') or code.startswith('sz')):
        if code.startswith('6'):
            code = 'sh' + code
        else:
            code = 'sz' + code

    if args.trend:
        print(f"🔍 正在获取 {code} 分时数据...")
        try:
            # count=240 覆盖全天4小时交易时间
            df = get_price(code, frequency='1m', count=240)
            if df.empty:
                print("❌ 获取数据失败")
                return
            
            # 获取昨日收盘价 (Ashare 1m 接口通常会在列中包含 yt_close)
            yt_close = None
            if 'yt_close' in df.columns:
                yt_close = df['yt_close'].iloc[-1]
            
            # 过滤只保留最近一天的日期
            if not df.empty:
                last_date = df.index[-1].date()
                df = df[df.index.date == last_date]
            
            chart = TerminalChart(width=args.width)
            title = f"{code} Intraday Trend {last_date}"
            chart.render_trend(df, title=title, yt_close=yt_close)
            
            # 显示最近5分钟数据
            print("\n📋 Recent Minutes (Last 5):")
            recent = df.tail(5)
            print("-" * 50)
            print(f"{'Time':<10} {'Price':<10} {'Volume':<12}")
            print("-" * 50)
            for t, row in recent.iterrows():
                t_str = t.strftime('%H:%M')
                print(f"{t_str:<10} {row['close']:<10.2f} {row['volume']:<12.0f}")
            print("-" * 50)
            return

        except Exception as e:
            print(f"❌ 出错: {e}")
            import traceback
            traceback.print_exc()
            return
            
    print(f"🔍 正在获取 {code} 数据 ({freq})...")
    
    # 1. 获取数据 (默认获取90个单位，约3个月日线)
    try:
        count = args.num
        df = get_price(code, frequency=freq, count=count)
        if df.empty:
            print("❌ 获取数据失败")
            return

        # 统一时间列名为 'day'
        if 'time' in df.columns:
            df.rename(columns={'time': 'day'}, inplace=True)
            
        # 尝试获取实时数据更新最后一天 (仅针对日线)
        if freq == '1d':
            try:
                # 获取1分钟线作为实时数据
                df_rt = get_price(code, frequency='1m', count=1)
                if not df_rt.empty:
                    # 获取最新数据
                    rt_close = float(df_rt['close'].iloc[-1])
                    rt_time = df_rt.index[-1] # Index is datetime
                    
                    # Ashare 1m 接口返回的 dataframe index 是 time
                    # 如果 index 不是 time 列，可能是被 set_index 了，检查 Ashare 源码发现
                    # get_price_min_tx 中 df.set_index(['time'], inplace=True)
                    # 所以 df_rt.index 就是时间
                    
                    # 获取今日开盘、最高、最低 (从扩展字段或计算)
                    # get_price_min_tx 返回 columns: open, close, high, low, volume
                    # 注意: 1m 线的一行只是那一分钟的数据，不是当天的 High/Low/Open
                    # 但是 Ashare 的 get_price_min_tx 在最后一行填充了 qt (quote) 数据
                    # df.iloc[-1, df.columns.get_loc('close')] = float(st['data'][code]['qt'][code][3])
                    # 并且 df['td_open'] 等字段也存在
                    
                    current_date = rt_time.date()
                    
                    # 尝试获取当日完整数据
                    rt_open = rt_close # fallback
                    rt_high = rt_close
                    rt_low = rt_close
                    rt_vol = 0
                    
                    if 'td_open' in df_rt.columns:
                        rt_open = float(df_rt['td_open'].iloc[-1])
                    
                    if 'td_high' in df_rt.columns:
                        rt_high = float(df_rt['td_high'].iloc[-1])
                        
                    if 'td_low' in df_rt.columns:
                        rt_low = float(df_rt['td_low'].iloc[-1])

                    if 'td_volume' in df_rt.columns:
                        rt_vol = float(df_rt['td_volume'].iloc[-1])

                    # 检查 df 最后一行日期
                    last_date = pd.to_datetime(df['day'].iloc[-1]).date()
                    
                    if current_date > last_date:
                        # 追加新行
                        new_row = {
                            'day': pd.Timestamp(current_date),
                            'open': rt_open,
                            'high': rt_high,
                            'low': rt_low,
                            'close': rt_close,
                            'volume': rt_vol
                        }
                        df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
                        
                    elif current_date == last_date:
                        # 更新最后一行
                        df.loc[df.index[-1], 'close'] = rt_close
                        df.loc[df.index[-1], 'volume'] = rt_vol
                        # 如果有 open，也更新
                        if 'td_open' in df_rt.columns:
                             df.loc[df.index[-1], 'open'] = rt_open
                        
                        # 修正 High/Low
                        if 'td_high' in df_rt.columns:
                            df.loc[df.index[-1], 'high'] = rt_high
                        else:
                            current_high = df.loc[df.index[-1], 'high']
                            if rt_close > current_high:
                                df.loc[df.index[-1], 'high'] = rt_close

                        if 'td_low' in df_rt.columns:
                            df.loc[df.index[-1], 'low'] = rt_low
                        else:
                            current_low = df.loc[df.index[-1], 'low']
                            if rt_close < current_low:
                                df.loc[df.index[-1], 'low'] = rt_close
                            
            except Exception as e:
                # 打印警告而非静默失败，便于排查为什么没有实时数据
                print(f"\x1b[33m⚠️  实时数据获取失败，仅显示历史数据: {e}\x1b[0m")
                pass
            
        # 绘制图表
        chart = TerminalChart(width=args.width)
        title = f"{code} Daily K-Line" if freq == '1d' else f"{code} 60-Min K-Line"
        chart.render(df, title=title)
        
        # 显示最近5天数据详情，供核对
        print("\n📋 Recent Data (Last 5):")
        recent = df.tail(5)
        print("-" * 65)
        print(f"{'Date':<18} {'Open':<8} {'High':<8} {'Low':<8} {'Close':<8} {'Volume':<12}")
        print("-" * 65)
        for _, row in recent.iterrows():
            date_str = str(row['day'])
            if freq == '1d':
                date_str = date_str.split()[0] # 只显示日期
            print(f"{date_str:<18} {row['open']:<8.2f} {row['high']:<8.2f} {row['low']:<8.2f} {row['close']:<8.2f} {row['volume']:<12.0f}")
        print("-" * 65)
        
    except Exception as e:
        print(f"❌ 出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
