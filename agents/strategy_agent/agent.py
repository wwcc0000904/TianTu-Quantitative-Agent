"""天玑投研 Agent - 策略 Agent（多因子评分 + 信号生成）"""
import numpy as np
from agents.base_agent import BaseAgent
from core.types import AgentRole


class StrategyAgent(BaseAgent):
    name = "策略 Agent"
    role = AgentRole.STRATEGY

    def _execute(self, ctx: dict) -> dict:
        daily = ctx.get("daily_data")
        if daily is None or len(daily) == 0:
            self.log("无数据，跳过", "warn")
            ctx["signals"] = []
            return ctx

        stock_names = ctx.get("stock_names", {})

        self.log("计算多因子评分...", "step")
        scores = self._compute_scores(daily, ctx, stock_names)
        self.log(f"评分完成: {len(scores)} 只股票", "info")

        # 排序取 TOP
        scores.sort(key=lambda x: x["score"], reverse=True)
        target_pool = scores[:10]
        ctx["target_pool"] = target_pool

        # 生成信号
        self.log("生成交易信号...", "step")
        signals = self._generate_signals(target_pool, stock_names)
        ctx["signals"] = signals
        self.log(f"生成信号: {len(signals)} 条（买入 {sum(1 for s in signals if s['action']=='买入')}, 卖出 {sum(1 for s in signals if s['action']=='卖出')}）", "info")

        return ctx

    def _compute_scores(self, df, ctx, stock_names) -> list:
        """多因子综合评分"""
        results = []
        heat_ranking = {r["code"]: r for r in ctx.get("heat_ranking", []) if r.get("code")}

        for _, row in df.iterrows():
            code = row.get("ts_code", "")
            name = stock_names.get(code, code)
            pct = row.get("pct_chg", 0)
            vol = row.get("vol", 0)
            close = row.get("close", 0)

            # 简化版多因子评分（真实版需要历史数据）
            # 成长因子: 涨幅
            growth = min(max(pct * 5 + 50, 0), 100)
            # 质量因子: 成交活跃度（模拟）
            quality = min(vol / 10000, 100) if vol > 0 else 50
            # 估值因子: 模拟
            valuation = np.random.uniform(40, 80)
            # 情绪因子: 来自舆论
            sentiment = 50
            if code in heat_ranking:
                sentiment = heat_ranking[code].get("heat", 50)
            elif heat_ranking:
                # 对无数据的股票，用平均热度
                sentiment = np.mean([r.get("heat", 50) for r in heat_ranking.values()])

            score = (
                growth * 0.3 +
                quality * 0.2 +
                valuation * 0.25 +
                sentiment * 0.25
            )

            results.append({
                "ts_code": code,
                "name": name,
                "score": round(score, 1),
                "factors": {
                    "growth": round(growth, 1),
                    "quality": round(quality, 1),
                    "valuation": round(valuation, 1),
                    "sentiment": round(sentiment, 1),
                },
                "close": close,
                "pct_chg": pct,
            })

        return results

    def _generate_signals(self, pool: list, stock_names: dict) -> list:
        """根据因子评分生成交易信号"""
        signals = []
        self.log(f"股票名称映射数量: {len(stock_names)}", "info")
        for item in pool:
            code = item["ts_code"]
            name = item.get("name", stock_names.get(code, code))
            score = item["score"]
            close = item.get("close", 0)
            pct = item.get("pct_chg", 0)

            if score >= 65:
                signals.append({
                    "stock": name,
                    "code": code,
                    "action": "买入",
                    "confidence": min(score + 10, 99),
                    "price": close,
                    "reason": self._build_reason(item["factors"], "buy"),
                    "strategy": "多因子模型",
                    "risk_score": round(max(0.1, 1 - score / 100), 2),
                    "status": "pending",
                })
            elif score < 35 and pct < -3:
                signals.append({
                    "stock": name,
                    "code": code,
                    "action": "卖出",
                    "confidence": min(100 - score + 10, 99),
                    "price": close,
                    "reason": self._build_reason(item["factors"], "sell"),
                    "strategy": "多因子模型",
                    "risk_score": round(min(0.9, score / 100), 2),
                    "status": "pending",
                })
        return signals

    def _build_reason(self, factors: dict, direction: str) -> str:
        parts = []
        if direction == "buy":
            if factors.get("growth", 0) > 60: parts.append("成长因子突出")
            if factors.get("sentiment", 0) > 60: parts.append("舆论情绪积极")
            if factors.get("quality", 0) > 50: parts.append("质量因子稳健")
            if factors.get("valuation", 0) > 60: parts.append("估值合理")
        else:
            if factors.get("growth", 0) < 30: parts.append("成长因子弱势")
            if factors.get("sentiment", 0) < 30: parts.append("舆论情绪悲观")
        return "+".join(parts) if parts else "综合评分触发"
