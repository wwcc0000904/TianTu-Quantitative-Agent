"""天玑投研 Agent - 数据 Agent"""
from datetime import datetime, timedelta
from agents.base_agent import BaseAgent
from core.types import AgentRole


class DataAgent(BaseAgent):
    name = "数据 Agent"
    role = AgentRole.DATA

    def _execute(self, ctx: dict) -> dict:
        self.log("初始化 tushare 接口...", "step")
        import tushare as ts
        import os

        token = os.environ.get("TUSHARE_TOKEN", "")
        if not token:
            self.log("未配置 TUSHARE_TOKEN，使用模拟数据", "warn")
            return self._mock_execute(ctx)

        ts.set_token(token)
        pro = ts.pro_api()
        trade_date = self._last_trade_date(pro)
        self.log(f"交易日期: {trade_date}", "step")

        # 抓取全市场日线（尝试最近5个交易日）
        self.log("抓取全市场日线数据...", "step")
        df = None
        actual_date = trade_date
        for i in range(5):
            try_date = (datetime.now() - timedelta(days=i)).strftime("%Y%m%d")
            df = pro.daily(trade_date=try_date)
            if df is not None and len(df) > 0:
                actual_date = try_date
                break
            self.log(f"日期 {try_date} 无数据，尝试前一天...", "info")

        if df is not None and len(df) > 0:
            self.log(f"获取 {len(df)} 只股票日线（{actual_date}）", "info")
            ctx["daily_data"] = df
            ctx["trade_date"] = actual_date
            ctx["stock_count"] = len(df)

            # 获取股票名称映射（带缓存）
            stock_names = self._load_stock_names_cache()
            if not stock_names:
                try:
                    self.log("获取股票名称映射...", "step")
                    basic = pro.stock_basic(fields="ts_code,name")
                    if basic is not None and len(basic) > 0:
                        stock_names = dict(zip(basic["ts_code"], basic["name"]))
                        self._save_stock_names_cache(stock_names)
                        self.log(f"股票名称映射: {len(basic)} 只", "info")
                    else:
                        self.log("股票名称获取失败，使用代码替代", "warn")
                except Exception as e:
                    self.log(f"股票名称获取异常: {e}", "warn")
            else:
                self.log(f"从缓存加载股票名称: {len(stock_names)} 只", "info")
            ctx["stock_names"] = stock_names

            # 写入数据库
            self._save_daily(df)
        else:
            self.log("近5日均无数据，使用模拟数据", "warn")
            return self._mock_execute(ctx)

        # 抓取龙虎榜
        self.log("抓取龙虎榜数据...", "step")
        try:
            dt_df = pro.top_list(trade_date=trade_date)
            if dt_df is not None and len(dt_df) > 0:
                self.log(f"龙虎榜: {len(dt_df)} 条", "info")
                ctx["dragon_tiger"] = dt_df
        except Exception as e:
            self.log(f"龙虎榜获取失败: {e}", "warn")

        # 抓取公告
        self.log("抓取最新公告...", "step")
        try:
            ann_df = pro.anns(trade_date=trade_date, fields="ts_code,title,ann_date")
            if ann_df is not None and len(ann_df) > 0:
                self.log(f"公告: {len(ann_df)} 条", "info")
                ctx["announcements"] = ann_df.head(20)
        except Exception as e:
            self.log(f"公告获取失败: {e}", "warn")

        return ctx

    def _mock_execute(self, ctx: dict) -> dict:
        """无 token 时使用模拟数据"""
        import pandas as pd
        import numpy as np

        np.random.seed(42)
        codes = ["600519.SH", "000001.SZ", "300750.SZ", "002594.SZ", "601127.SH",
                 "600036.SH", "000858.SZ", "300059.SZ", "601318.SH", "002475.SZ"]
        names = ["贵州茅台", "平安银行", "宁德时代", "比亚迪", "赛力斯",
                 "招商银行", "五粮液", "东方财富", "中国平安", "立讯精密"]

        today = datetime.now().strftime("%Y%m%d")
        rows = []
        for i, (code, name) in enumerate(zip(codes, names)):
            base = np.random.uniform(10, 200)
            pct = np.random.uniform(-5, 8)
            rows.append({
                "ts_code": code, "trade_date": today,
                "open": round(base * 0.98, 2),
                "close": round(base, 2),
                "high": round(base * 1.03, 2),
                "low": round(base * 0.96, 2),
                "pct_chg": round(pct, 2),
                "vol": round(np.random.uniform(1e4, 1e6), 0),
                "amount": round(np.random.uniform(1e6, 1e8), 0),
            })

        df = pd.DataFrame(rows)
        self.log(f"模拟数据: {len(df)} 只股票", "info")

        ctx["daily_data"] = df
        ctx["trade_date"] = today
        ctx["stock_count"] = len(df)
        ctx["stock_names"] = dict(zip(codes, names))
        ctx["mock"] = True
        return ctx

    def _last_trade_date(self, pro):
        """获取最近交易日"""
        from datetime import datetime, timedelta
        dt = datetime.now()
        for i in range(5):
            d = (dt - timedelta(days=i)).strftime("%Y%m%d")
            try:
                df = pro.trade_cal(exchange="SSE", start_date=d, end_date=d)
                if df is not None and len(df) > 0 and df.iloc[0]["is_open"] == 1:
                    return d
            except:
                pass
        return dt.strftime("%Y%m%d")

    def _save_daily(self, df):
        """存入数据库"""
        try:
            from storage.db import get_db
            db = get_db()
            rows = []
            for _, r in df.iterrows():
                rows.append((
                    r.get("ts_code"), r.get("trade_date"),
                    r.get("open"), r.get("close"), r.get("high"), r.get("low"),
                    r.get("pre_close"), r.get("change"), r.get("pct_chg"),
                    r.get("vol"), r.get("amount"),
                ))
            db.executemany(
                """INSERT OR REPLACE INTO daily_kline
                (ts_code, trade_date, open, close, high, low, pre_close, change, pct_chg, vol, amount)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""", rows
            )
            db.commit()
            self.log(f"已入库 {len(rows)} 条日线", "info")
        except Exception as e:
            self.log(f"入库失败: {e}", "warn")

    def _get_cache_path(self):
        """获取缓存文件路径"""
        import os
        cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "cache")
        os.makedirs(cache_dir, exist_ok=True)
        return os.path.join(cache_dir, "stock_names.json")

    def _load_stock_names_cache(self) -> dict:
        """从缓存加载股票名称映射"""
        import json, os
        path = self._get_cache_path()
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # 缓存有效期 7 天
            import time
            if time.time() - data.get("ts", 0) > 7 * 86400:
                return {}
            return data.get("names", {})
        except Exception:
            return {}

    def _save_stock_names_cache(self, names: dict):
        """保存股票名称映射到缓存"""
        import json, time
        path = self._get_cache_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"ts": time.time(), "names": names}, f, ensure_ascii=False)
        except Exception as e:
            self.log(f"缓存保存失败: {e}", "warn")
