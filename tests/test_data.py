from Ashare import get_price
import pandas as pd

# 测试获取数据
print("正在获取 60分钟 K线数据...")
df_60m = get_price('sz000034', frequency='60m', count=5)
print("60m DataFrame Columns:", df_60m.columns)
print("60m DataFrame Tail:\n", df_60m.tail(1))
# 检查是否有扩展属性
if not df_60m.empty:
    last_row = df_60m.iloc[-1]
    print("\n检查扩展字段 (60m):")
    for field in ['yt_close', 'td_open', 'td_close']:
        if field in last_row:
            print(f"{field}: {last_row[field]}")
        else:
            print(f"{field}: 不存在")

print("\n" + "="*20 + "\n")

print("正在获取 日线 K线数据...")
df_1d = get_price('sz000034', frequency='1d', count=5)
print("1d DataFrame Columns:", df_1d.columns)
print("1d DataFrame Tail:\n", df_1d.tail(1))
