import unittest
import pandas as pd
import numpy as np
import stock_watcher as sw

class DummyNotifier:
    def __init__(self):
        self.sent = []
    def send(self, title, content):
        print(f"[info] Sent: {title}")
        self.sent.append((title, content))

class TestMonitor(sw.StockMonitor):
    def __init__(self):
        super().__init__(config_path=None)
        self.config.config = {
            "stocks": [{"code": "sz000001", "cost": 100.0, "name": "Test"}],
            "monitor": {
                "profit_threshold": 0.05,
                "loss_threshold": 0.0685,
                "check_interval": 0,
                "strategies": {"profit_loss": True, "macd": True, "rsi": True, "ma": True, "do_t": True},
                "t_strategy": {"threshold": 0.02, "monitor_periods": [{"start": "00:00", "end": "23:59"}]},
                "frequency": "60m"
            }
        }
        self.notifier = DummyNotifier()
        self.strategies = self.config.monitor_settings.get('strategies', {})
    def is_trading_time(self):
        return True
    def is_t_monitor_time(self):
        return True
    def is_report_time(self):
        return None

def fake_get_price(code, end_date='', count=10, frequency='60m', fields=[]):
    if frequency == '1m':
        now = pd.Timestamp.now()
        df = pd.DataFrame({
            'time': [now],
            'open': [100.0],
            'close': [103.0],
            'high': [103.0],
            'low': [100.0],
            'volume': [1000]
        })
        df.index = pd.to_datetime(df['time'])
        df = df[['open', 'close', 'high', 'low', 'volume']]
        df['yt_close'] = 100.0
        df['td_open'] = 100.0
        df['td_close'] = 103.0
        return df
    times = pd.date_range(pd.Timestamp.now() - pd.Timedelta(hours=count), periods=count, freq='60min')
    close = np.array([98, 99, 100, 101, 102, 103, 104, 105, 106, 106][:count])
    open_ = close - 0.2
    high = close + 0.5
    low = close - 0.5
    vol = np.ones_like(close) * 1000
    df = pd.DataFrame({'open': open_, 'close': close, 'high': high, 'low': low, 'volume': vol}, index=times)
    return df

def fake_calc(df):
    n = len(df)
    dif = np.zeros(n)
    dea = np.zeros(n)
    if n >= 2:
        dif[-2] = -0.5
        dif[-1] = 0.2
        dea[-2] = 0.0
        dea[-1] = 0.05
    rsi = np.zeros(n)
    rsi[-1] = 85.0
    ma5 = np.zeros(n)
    ma5[:-2] = df['close'].values[:-2]
    ma5[-2] = 106.3
    ma5[-1] = 105.8
    return {
        'DIF': dif,
        'DEA': dea,
        'MACD': np.zeros(n),
        'RSI': rsi,
        'K': np.zeros(n),
        'D': np.zeros(n),
        'J': np.zeros(n),
        'MA5': ma5,
        'MA10': np.zeros(n),
        'MA20': np.zeros(n)
    }

class StrategyTestCase(unittest.TestCase):
    def setUp(self):
        sw.get_price = fake_get_price
        sw.IndicatorCalculator.calculate = staticmethod(fake_calc)
        self.monitor = TestMonitor()
    def test_signals(self):
        df = fake_get_price('sz000001', frequency='60m', count=10)
        stock = {"code": "sz000001", "cost": 100.0, "name": "Test"}
        indicators = sw.IndicatorCalculator.calculate(df)
        signals = self.monitor.check_signals(stock, df, indicators)
        self.assertTrue(any("止盈提醒" in s for s in signals))
        self.assertTrue(any("MACD 金叉" in s for s in signals))
        self.assertTrue(any("RSI 超买" in s for s in signals))
        self.assertTrue(any("突破 MA5" in s for s in signals))
    def test_do_t(self):
        df = fake_get_price('sz000001', frequency='60m', count=10)
        stock = {"code": "sz000001", "cost": 100.0, "name": "Test"}
        indicators = sw.IndicatorCalculator.calculate(df)
        signals = self.monitor.check_signals(stock, df, indicators)
        self.assertTrue(any("日内急涨" in s for s in signals))
        self.assertTrue(signals[0].startswith("🔥 ") or signals[0].startswith("⚠️ "))

    def test_strong_negative(self):
        def fake_calc_neg(df):
            n = len(df)
            dif = np.zeros(n)
            dea = np.zeros(n)
            if n >= 2:
                dif[-2] = 0.2
                dif[-1] = -0.1
                dea[-2] = 0.0
                dea[-1] = 0.05
            rsi = np.zeros(n)
            rsi[-1] = 85.0
            ma5 = df['close'].values.astype(float).copy()
            ma5[-2] = df['close'].values[-2] - 0.1
            ma5[-1] = df['close'].values[-1] + 0.5
            return {
                'DIF': dif,
                'DEA': dea,
                'MACD': np.zeros(n),
                'RSI': rsi,
                'K': np.zeros(n),
                'D': np.zeros(n),
                'J': np.zeros(n),
                'MA5': ma5,
                'MA10': np.zeros(n),
                'MA20': np.zeros(n)
            }
        sw.IndicatorCalculator.calculate = staticmethod(fake_calc_neg)
        df = fake_get_price('sz000001', frequency='60m', count=10)
        stock = {"code": "sz000001", "cost": 100.0, "name": "Test"}
        indicators = sw.IndicatorCalculator.calculate(df)
        print("MA check:", df['close'].values[-2], indicators['MA5'][-2], df['close'].values[-1], indicators['MA5'][-1])
        signals = self.monitor.check_signals(stock, df, indicators)
        self.assertTrue(any("MACD 死叉" in s for s in signals))
        self.assertTrue(any("跌破 MA5" in s for s in signals))
        self.assertTrue(signals[0].startswith("⚠️ "))

if __name__ == '__main__':
    unittest.main()
