"""天玑 A 股多因子投研 Agent - Flask API 服务"""
import sys
import os
import threading
import json
from datetime import datetime
from flask import Flask, jsonify, make_response, request

# 确保项目根目录在 sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from storage.schema import init_db
from core.context_bus import ContextBus
from core.agent_registry import AgentRegistry
from core.types import AgentRole
from agents.data_agent import DataAgent
from agents.opinion_agent import OpinionAgent
from agents.analysis_agent import AnalysisAgent
from agents.strategy_agent import StrategyAgent
from agents.risk_agent import RiskAgent
from agents.execution_agent import ExecutionAgent

# ── 初始化 ──
bus = ContextBus()
registry = AgentRegistry()

agents_list = [
    DataAgent(bus, registry),
    OpinionAgent(bus, registry),
    AnalysisAgent(bus, registry),
    StrategyAgent(bus, registry),
    RiskAgent(bus, registry),
    ExecutionAgent(bus, registry),
]

for a in agents_list:
    if a.role:
        registry.register(a.role, a)

# 初始化数据库
init_db()

# ── 管道状态 ──
pipeline_status = {
    "running": False,
    "current": "",
    "progress": 0,
    "logs": [],
    "results": {},
    "agents_status": {r.value: "idle" for r in AgentRole},
    "history": [],
}


def run_pipeline():
    global pipeline_status
    pipeline_status["running"] = True
    pipeline_status["progress"] = 0
    pipeline_status["logs"] = []
    pipeline_status["results"] = {}

    total = len(agents_list)
    ctx = {}

    _log("管道", "═══════════════════════════════════════", "35")
    _log("管道", f"天玑投研 Agent 全流程开始 [{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]", "35")
    _log("管道", "═══════════════════════════════════════", "35")

    for i, agent in enumerate(agents_list):
        pipeline_status["current"] = agent.name
        pipeline_status["progress"] = int((i / total) * 100)
        pipeline_status["agents_status"][agent.name] = "running"

        _log("管道", f"── [{i+1}/{total}] {agent.name} ──", "35")

        try:
            result = agent.run(ctx)
            for k, v in result.items():
                if k not in ctx or ctx[k] is None:
                    ctx[k] = v
                elif isinstance(v, list) and isinstance(ctx[k], list):
                    ctx[k] = v  # list 覆盖
            pipeline_status["agents_status"][agent.name] = "done"
            pipeline_status["logs"].append(f"✅ {agent.name} 完成")
        except Exception as e:
            pipeline_status["agents_status"][agent.name] = "failed"
            pipeline_status["logs"].append(f"❌ {agent.name} 失败: {e}")

    pipeline_status["running"] = False
    pipeline_status["progress"] = 100
    pipeline_status["current"] = "全部完成"
    pipeline_status["results"] = _clean_ctx(ctx)
    pipeline_status["history"].append({
        "time": datetime.now().isoformat(),
        "signals": len(ctx.get("signals", [])),
        "stock_count": ctx.get("stock_count", 0),
    })

    _log("管道", "═══════════════════════════════════════", "35")
    _log("管道", f"全流程完成 | 信号: {len(ctx.get('signals',[]))} 条", "32")
    _log("管道", "═══════════════════════════════════════", "35")


def _log(agent, msg, color="36"):
    t = datetime.now().strftime("%H:%M:%S")
    print(f"\033[1;{color}m[{t}] [{agent}]\033[0m {msg}", flush=True)


def _clean_ctx(ctx: dict) -> dict:
    """清理上下文，转换为可序列化的数据"""
    out = {}
    for k, v in ctx.items():
        try:
            json.dumps(v, ensure_ascii=False)
            out[k] = v
        except (TypeError, ValueError):
            if hasattr(v, "to_dict"):
                out[k] = v.to_dict(orient="records")
            elif hasattr(v, "tolist"):
                out[k] = v.tolist()
            else:
                out[k] = str(v)
    return out


# ── Flask App ──
app = Flask(__name__)


@app.route("/")
def index():
    return make_response(open(os.path.join(os.path.dirname(__file__), "web", "index.html"), encoding="utf-8").read())


@app.route("/api/run", methods=["POST"])
def api_run():
    if pipeline_status["running"]:
        return jsonify({"error": "已有管道在运行中"}), 429
    t = threading.Thread(target=run_pipeline, daemon=True)
    t.start()
    return jsonify({"status": "started"})


@app.route("/api/status")
def api_status():
    return jsonify(pipeline_status)


@app.route("/api/agents")
def api_agents():
    return jsonify({
        "agents": [
            {"name": a.name, "role": a.role.value if a.role else "", "status": pipeline_status["agents_status"].get(a.name, "idle")}
            for a in agents_list
        ]
    })


@app.route("/api/signals")
def api_signals():
    return jsonify({"signals": pipeline_status["results"].get("signals", [])})


@app.route("/api/opinion")
def api_opinion():
    return jsonify({
        "hot_topics": pipeline_status["results"].get("hot_topics", []),
        "heat_ranking": pipeline_status["results"].get("heat_ranking", []),
        "opinion_alerts": pipeline_status["results"].get("all_alerts", []),
    })


if __name__ == "__main__":
    import logging
    log = logging.getLogger("werkzeug")
    log.setLevel(logging.WARNING)  # 只显示警告和错误，不显示每次请求

    port = int(os.environ.get("FLASK_PORT", 8888))
    print("\033[1;35m" + "=" * 60)
    print(f"  天玑 A 股多因子投研 Agent")
    print(f"  打开浏览器访问: http://localhost:{port}")
    print("=" * 60 + "\033[0m")
    app.run(host="0.0.0.0", port=port, debug=False)
