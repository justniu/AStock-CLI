from stock_watcher import StockMonitor
import traceback
import sys

class TestReportMonitor(StockMonitor):
    def is_trading_time(self):
        print(">> 强制模拟：当前是交易时间")
        return True

    def is_report_time(self):
        print(">> 强制模拟：当前是收盘播报时间 (afternoon)")
        return 'afternoon'

    def run_test(self):
        print("=== 开始测试收盘播报 ===")
        # 临时禁用推送（避免打扰），或者你可以选择开启
        # self.config.config['push']['pushplus']['enabled'] = False
        
        try:
            self.run()
        except Exception:
            traceback.print_exc()

if __name__ == '__main__':
    monitor = TestReportMonitor()
    monitor.run_test()
