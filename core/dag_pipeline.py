"""轻量级 DAG 管道编排器 — LangGraph 兼容 API

用法:
    from core.dag_pipeline import StateGraph

    graph = StateGraph()
    graph.add_node("agent_a", agent_a.run)
    graph.add_node("agent_b", agent_b.run)
    graph.add_edge("agent_a", "agent_b")  # a → b
    compiled = graph.compile()
    result = compiled.invoke({"key": "value"})

同层节点自动并行执行（依赖关系决定层级）。
"""

import threading
from typing import Callable, Dict, List, Set, Optional, Tuple, Any


class _Node:
    """图节点"""

    def __init__(self, name: str, func: Callable):
        self.name = name
        self.func = func
        self.dependencies: Set[str] = set()  # 依赖的节点名
        self.error: Optional[str] = None
        self.skipped: bool = False


class StateGraph:
    """LangGraph 兼容的有状态图定义"""

    def __init__(self):
        self._nodes: Dict[str, _Node] = {}

    def add_node(self, name: str, func: Callable):
        """添加节点"""
        self._nodes[name] = _Node(name, func)

    def add_edge(self, start: str, end: str):
        """添加依赖边: start → end（start 完成后 end 才能执行）"""
        if start not in self._nodes:
            raise ValueError(f"节点 '{start}' 不存在")
        if end not in self._nodes:
            raise ValueError(f"节点 '{end}' 不存在")
        self._nodes[end].dependencies.add(start)

    def compile(self) -> "_CompiledGraph":
        return _CompiledGraph(self)


class _CompiledGraph:
    def __init__(self, graph: StateGraph):
        self._nodes = graph._nodes
        self._levels = self._topological_sort()

    def _topological_sort(self) -> List[List[str]]:
        """按依赖关系分层，同层节点无依赖可并行"""
        in_degree = {name: len(n.dependencies) for name, n in self._nodes.items()}

        levels = []
        remaining = set(self._nodes.keys())

        while remaining:
            level = sorted(n for n in remaining if in_degree[n] == 0)
            if not level:
                cycle = ", ".join(sorted(remaining))
                raise ValueError(f"检测到循环依赖: {cycle}")
            levels.append(level)
            for n in level:
                remaining.remove(n)
                for name in remaining:
                    if n in self._nodes[name].dependencies:
                        in_degree[name] -= 1
        return levels

    @property
    def total_nodes(self) -> int:
        return len(self._nodes)

    @property
    def levels(self) -> List[List[str]]:
        return list(self._levels)

    def invoke(
        self,
        ctx: dict,
        on_node_start: Optional[Callable] = None,
        on_node_done: Optional[Callable] = None,
    ) -> dict:
        """执行图

        参数:
            ctx: 共享上下文
            on_node_start(node_name): 节点开始回调
            on_node_done(node_name, error): 节点完成回调（error=None 表示成功）
        """
        for level in self._levels:
            threads: List[Tuple[str, threading.Thread]] = []

            for node_name in level:
                node = self._nodes[node_name]
                t = threading.Thread(
                    target=self._run_node,
                    args=(node, ctx, on_node_start, on_node_done),
                )
                t.start()
                threads.append((node_name, t))

            for name, t in threads:
                t.join()

        return ctx

    def _run_node(self, node: _Node, ctx: dict,
                  on_start: Optional[Callable],
                  on_done: Optional[Callable]) -> None:
        try:
            if on_start:
                on_start(node.name)

            result = node.func(ctx)

            # 合并结果到上下文
            for k, v in result.items():
                if k not in ctx or ctx[k] is None:
                    ctx[k] = v
                elif isinstance(v, list) and isinstance(ctx[k], list):
                    ctx[k] = v

            node.error = None
            if on_done:
                on_done(node.name, None)

        except Exception as e:
            node.error = str(e)
            if on_done:
                on_done(node.name, str(e))
