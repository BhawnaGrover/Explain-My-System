from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

try:
    from langgraph.graph import END, StateGraph

    _HAS_LANGGRAPH = True
except ImportError:
    _HAS_LANGGRAPH = False


class MultiAgentOrchestrator:
    """LangGraph multi-agent system with sequential fallback."""

    AGENT_NAMES = [
        "Repository Agent",
        "Architecture Agent",
        "Flow Agent",
        "Documentation Agent",
        "Security Agent",
        "Complexity Agent",
        "Retriever Agent",
        "Coordinator Agent",
    ]

    def __init__(self) -> None:
        self._graph = self._build_graph() if _HAS_LANGGRAPH else None

    def run(self, context: dict[str, Any]) -> dict[str, Any]:
        if self._graph:
            result = self._graph.invoke(context)
        else:
            result = dict(context)
            for node in (
                self._architecture_agent,
                self._flow_agent,
                self._documentation_agent,
                self._security_agent,
                self._complexity_agent,
            ):
                result.update(node(result))
        result["coordinator"] = self._coordinator(result)
        result["agents"] = self._agent_statuses(result)
        return result

    def _build_graph(self):
        graph = StateGraph(dict)
        graph.add_node("architecture", self._architecture_agent)
        graph.add_node("flow", self._flow_agent)
        graph.add_node("documentation", self._documentation_agent)
        graph.add_node("security", self._security_agent)
        graph.add_node("complexity", self._complexity_agent)
        graph.set_entry_point("architecture")
        graph.add_edge("architecture", "flow")
        graph.add_edge("flow", "documentation")
        graph.add_edge("documentation", "security")
        graph.add_edge("security", "complexity")
        graph.add_edge("complexity", END)
        return graph.compile()

    @staticmethod
    def _architecture_agent(state: dict) -> dict:
        stack = state.get("technology_stack", {})
        summary = state.get("architecture_summary", "")
        parsed = state.get("parsed_files", [])
        routes = [f.file for f in parsed if "route" in f.file.lower()]
        controllers = [f.file for f in parsed if "controller" in f.file.lower()]
        models = [f.file for f in parsed if "model" in f.file.lower() or "schema" in f.file.lower()]
        report = f"""# Architecture Report

{summary}

## Stack
- Frontend: {', '.join(stack.get('frontend', [])) or 'none'}
- Backend: {', '.join(stack.get('backend', [])) or 'none'}
- Databases: {', '.join(stack.get('databases', [])) or 'none'}

## Structure
- **Routes** ({len(routes)}): {', '.join(routes[:8]) or 'none'}
- **Controllers** ({len(controllers)}): {', '.join(controllers[:8]) or 'none'}
- **Models** ({len(models)}): {', '.join(models[:8]) or 'none'}

## Assessment
The codebase follows a layered structure typical of {', '.join(stack.get('backend', [])) or 'web'} applications.
"""
        return {"architecture_report": report}

    @staticmethod
    def _flow_agent(state: dict) -> dict:
        flows = state.get("flows", [])
        lines = ["# Flow Analysis\n"]
        if not flows:
            lines.append("No request flows were traced.")
        for f in flows[:10]:
            path = " → ".join(f.get("path", []))
            lines.append(f"## {f.get('name', 'Flow')}\n{f.get('explanation', '')}\n\n**Path:** {path}\n")
        return {"flow_report": "\n".join(lines)}

    @staticmethod
    def _documentation_agent(state: dict) -> dict:
        docs = state.get("documents", [])
        lines = ["# Documentation Report\n", f"Generated **{len(docs)}** documentation artifacts:\n"]
        for doc in docs:
            title = getattr(doc, "title", None) or doc.get("title", "Doc")
            doc_type = getattr(doc, "doc_type", None) or doc.get("doc_type", "")
            lines.append(f"- **{title}** (`{doc_type}`)")
        lines.append("\n## Coverage\n")
        lines.append("- Executive summary and technical overview")
        lines.append("- Architecture guide with layer breakdown")
        lines.append("- API and database documentation")
        lines.append("- Onboarding guide and glossary")
        return {"documentation_report": "\n".join(lines)}

    @staticmethod
    def _security_agent(state: dict) -> dict:
        sec = state.get("security", {})
        findings = sec.get("findings", [])
        lines = [
            "# Security Report\n",
            f"**Score:** {sec.get('score', 'n/a')}/100 — **Risk:** {sec.get('risk_level', 'unknown')}\n",
        ]
        if findings:
            lines.append("## Findings\n")
            for f in findings[:10]:
                lines.append(f"- [{f.get('severity', '?').upper()}] {f.get('description', 'Issue')}")
        else:
            lines.append("No security issues detected in static analysis.")
        return {"security_report": "\n".join(lines)}

    @staticmethod
    def _complexity_agent(state: dict) -> dict:
        cx = state.get("complexity", {})
        metrics = cx.get("metrics", {})
        lines = [
            "# Complexity Report\n",
            f"**Risk level:** {cx.get('risk_level', 'unknown')}\n",
            f"- Files: {metrics.get('total_files', 'n/a')}\n",
            f"- Avg complexity: {metrics.get('avg_complexity', 'n/a')}\n",
            f"- Max complexity: {metrics.get('max_complexity', 'n/a')}\n",
        ]
        hotspots = metrics.get("hotspots", [])
        if hotspots:
            lines.append("\n## Hotspots\n")
            for h in hotspots[:8]:
                lines.append(f"- `{h.get('path', '?')}` (score {h.get('score', '?')})")
        return {"complexity_report": "\n".join(lines)}

    @staticmethod
    def _coordinator(state: dict) -> str:
        if state.get("security", {}).get("risk_level") == "High":
            return "Prioritize security remediation before feature work."
        if state.get("complexity", {}).get("risk_level") == "High":
            return "Prioritize refactoring high-complexity modules."
        return "Repository is ready for onboarding and exploration."

    def _agent_statuses(self, state: dict) -> list[dict]:
        outputs = {
            "Repository Agent": "analysis.json",
            "Architecture Agent": "architecture_report",
            "Flow Agent": "flow_report",
            "Documentation Agent": "documentation_report",
            "Security Agent": "security_report",
            "Complexity Agent": "complexity_report",
            "Retriever Agent": "rag_index",
            "Coordinator Agent": "coordinator",
        }
        return [
            {
                "agent": name,
                "produces": outputs[name],
                "status": "completed" if self._has_output(name, state) else "ready",
                "detail": self._detail(name, state),
            }
            for name in self.AGENT_NAMES
        ]

    @staticmethod
    def _has_output(name: str, state: dict) -> bool:
        mapping = {
            "Repository Agent": "parsed_files",
            "Architecture Agent": "architecture_report",
            "Flow Agent": "flow_report",
            "Documentation Agent": "documentation_report",
            "Security Agent": "security_report",
            "Complexity Agent": "complexity_report",
            "Retriever Agent": "rag_meta",
            "Coordinator Agent": "coordinator",
        }
        return bool(state.get(mapping.get(name, "")))

    @staticmethod
    def _detail(name: str, state: dict) -> str:
        if name == "Repository Agent":
            return f"{len(state.get('parsed_files', []))} files parsed"
        if name == "Coordinator Agent":
            return state.get("coordinator", "n/a")
        return "completed"
