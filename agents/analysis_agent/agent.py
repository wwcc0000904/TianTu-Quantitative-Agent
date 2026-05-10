"""天玑投研 Agent - 分析 Agent（技术形态 + 财报拆解）"""
import numpy as np
import pandas as pd
from agents.base_agent import BaseAgent
from core.types import AgentRole


class AnalysisAgent(BaseAgent):
    name = "分析 Agent"
    role = AgentRole.ANALYSIS

    def _execute(self, ctx: dict) -> dict:
        daily = ctx.get("daily_data")
        if daily is None or len(daily) == 0:
            self.log("无日线数据，跳过", "warn")
            return ctx

        self.log("技术指标计算...", "step")
        patterns = self._find_patterns(daily)
        self.log(f"发现 {len(patterns)} 个技术形态信号", "info")
        ctx["patterns"] = patterns

        self.log("量价分析...", "step")
        vp_signals = self._volume_price_analysis(daily)
        self.log(f"量价信号: {len(vp_signals)} 个", "info")
        ctx["vp_signals"] = vp_signals

        ctx["analysis_done"] = True
        return ctx

    def _find_patterns(self, df: pd.DataFrame) -> list:
        """识别 K 线技术形态"""
        patterns = []
        if "pct_chg" not in df.columns:
            return patterns

        for _, row in df.iterrows():
            code = row.get("ts_code", "")
            chg = row.get("pct_chg", 0)
            vol = row.get("vol", 0)
            close = row.get("close", 0)
            high = row.get("high", 0)
            low = row.get("low", 0)
            open_p = row.get("open", 0)

            # 大阳线
            if chg > 5 and close > open_p:
                patterns.append({"ts_code": code, "pattern": "大阳线", "strength": "强", "pct_chg": chg})
            # 锤子线
            elif chg < -1 and (close - low) > 2 * abs(close - open_p) and open_p > low:
                patterns.append({"ts_code": code, "pattern": "锤子线（潜在反转）", "strength": "中", "pct_chg": chg})
            # 十字星
            elif abs(chg) < 0.5 and abs(close - open_p) < (high - low) * 0.1:
                patterns.append({"ts_code": code, "pattern": "十字星", "strength": "中", "pct_chg": chg})

        return patterns

    def _volume_price_analysis(self, df: pd.DataFrame) -> list:
        """量价共振分析"""
        signals = []
        if "vol" not in df.columns:
            return signals

        avg_vol = df["vol"].mean() if len(df) > 0 else 1

        for _, row in df.iterrows():
            code = row.get("ts_code", "")
            vol = row.get("vol", 0)
            chg = row.get("pct_chg", 0)

            # 放量上涨
            if vol > avg_vol * 1.5 and chg > 2:
                signals.append({"ts_code": code, "signal": "放量上涨", "vol_ratio": round(vol / avg_vol, 1)})
            # 缩量下跌
            elif vol < avg_vol * 0.5 and chg < -2:
                signals.append({"ts_code": code, "signal": "缩量下跌", "vol_ratio": round(vol / avg_vol, 1)})

        return signals
