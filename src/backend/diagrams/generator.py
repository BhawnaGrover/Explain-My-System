from __future__ import annotations

import re
from dataclasses import dataclass

from backend.domain.entities.parsed_code import ParsedFile
from backend.flow.discovery import DiscoveredFlow


@dataclass(slots=True)
class GeneratedDiagram:
    diagram_type: str
    mermaid_source: str
    title: str


class MermaidDiagramGenerator:
    """Generate architecture, dependency, service, and flow Mermaid diagrams."""

    def generate_all(
        self,
        repository_name: str,
        parsed_files: list[ParsedFile],
        flows: list[DiscoveredFlow],
        stack: dict[str, list[str]],
    ) -> list[GeneratedDiagram]:
        return [
            self.high_level_architecture(repository_name, stack),
            self.dependency_diagram(parsed_files),
            self.service_interaction(parsed_files),
            self.request_flow_diagram(flows),
        ]

    def high_level_architecture(self, name: str, stack: dict[str, list[str]]) -> GeneratedDiagram:
        lines = ["graph TB"]
        lines.append(f'  repo["{self._label(name)}"]')
        for i, tech in enumerate(stack.get("frontend", [])):
            nid = f"fe{i}"
            lines.append(f'  {nid}["{self._label(tech)}"]')
            lines.append(f"  repo --> {nid}")
        for i, tech in enumerate(stack.get("backend", [])):
            nid = f"be{i}"
            lines.append(f'  {nid}["{self._label(tech)}"]')
            lines.append(f"  repo --> {nid}")
        for i, tech in enumerate(stack.get("databases", [])):
            nid = f"db{i}"
            lines.append(f'  {nid}[("{self._label(tech)}")]')
            lines.append(f"  repo --> {nid}")
        for i, tech in enumerate(stack.get("cloud", [])):
            nid = f"cl{i}"
            lines.append(f'  {nid}["{self._label(tech)}"]')
            lines.append(f"  repo --> {nid}")
        if len(lines) == 2:
            lines.append('  note["No stack detected"]')
            lines.append("  repo --> note")
        return GeneratedDiagram("high_level_architecture", "\n".join(lines), "High-Level Architecture")

    def dependency_diagram(self, parsed_files: list[ParsedFile]) -> GeneratedDiagram:
        """Internal module dependency graph.

        Only edges between files that actually exist in the repository are drawn.
        External packages (express, mongoose, etc.) are intentionally excluded so
        the diagram shows the project's own structure rather than a hairball.
        """
        known = {pf.file for pf in parsed_files}
        lines = ["graph LR"]
        rendered: set[str] = set()
        edges: set[tuple[str, str]] = set()

        def ensure(node_path: str) -> str:
            nid = self._nid(node_path)
            if nid not in rendered:
                lines.append(f'  {nid}["{self._label(node_path)}"]')
                rendered.add(nid)
            return nid

        for pf in parsed_files:
            for imp in pf.imports:
                target = self._resolve_import(pf.file, imp.module, known)
                if not target or target == pf.file:
                    continue
                src = ensure(pf.file)
                tgt = ensure(target)
                edge = (src, tgt)
                if edge not in edges:
                    edges.add(edge)
                    lines.append(f"  {src} --> {tgt}")

        if not edges:
            lines.append('  empty["No internal dependencies detected"]')
        return GeneratedDiagram("dependency", "\n".join(lines), "Dependency Diagram")

    def service_interaction(self, parsed_files: list[ParsedFile]) -> GeneratedDiagram:
        lines = [
            "graph TD",
            "  classDef roleInterface fill:#e3f2fd,stroke:#1565c0;",
            "  classDef roleService fill:#f3e5f5,stroke:#7b1fa2;",
            "  classDef roleData fill:#e8f5e9,stroke:#2e7d32;",
        ]
        role_class = {"interface": "roleInterface", "service": "roleService", "data": "roleData"}
        rendered: set[str] = set()
        class_assignments: list[str] = []

        for pf in parsed_files:
            role = self._role(pf.file)
            if role not in role_class:
                continue
            nid = self._nid(pf.file)
            if nid not in rendered:
                lines.append(f'  {nid}["{self._label(pf.file)}"]')
                class_assignments.append(f"  class {nid} {role_class[role]};")
                rendered.add(nid)

        lines.extend(class_assignments)

        known = {pf.file for pf in parsed_files}
        edges: set[tuple[str, str]] = set()
        for pf in parsed_files:
            src = self._nid(pf.file)
            if src not in rendered:
                continue
            for imp in pf.imports:
                target = self._resolve_import(pf.file, imp.module, known)
                if not target or target == pf.file:
                    continue
                tgt = self._nid(target)
                if tgt in rendered:
                    edge = (src, tgt)
                    if edge not in edges:
                        edges.add(edge)
                        lines.append(f"  {src} --> {tgt}")

        if len(rendered) == 0:
            lines.append('  empty["No layered modules detected"]')
        return GeneratedDiagram("service_interaction", "\n".join(lines), "Service Interaction Diagram")

    def request_flow_diagram(self, flows: list[DiscoveredFlow]) -> GeneratedDiagram:
        lines = ["graph LR"]
        if not flows:
            lines.append('  none["No flows detected"]')
            return GeneratedDiagram("request_flow", "\n".join(lines), "Request Flow Diagram")

        for i, flow in enumerate(flows[:6]):
            prev = None
            for j, step in enumerate(flow.path):
                nid = self._nid(f"flow{i}_step{j}")
                lines.append(f'  {nid}["{self._label(step)}"]')
                if prev:
                    lines.append(f"  {prev} --> {nid}")
                prev = nid
        return GeneratedDiagram("request_flow", "\n".join(lines), "Request Flow Diagram")

    @staticmethod
    def _label(text: str) -> str:
        return text.replace('"', "'").replace("\n", " ").strip()[:55]

    @staticmethod
    def _nid(value: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9_]", "_", value)[:70]
        return f"n_{safe}" if safe else "n_node"

    @staticmethod
    def _resolve_import(importing_file: str, module: str, known_files: set[str]) -> str | None:
        """Resolve an import specifier to an actual file in the repo, or None.

        Handles relative JS/TS imports (``./x``, ``../x``) with implicit
        extensions and ``index`` files. External packages return None.
        """
        from posixpath import normpath

        exts = ("", ".js", ".jsx", ".ts", ".tsx", ".py")

        def candidates(base: str) -> list[str]:
            out: list[str] = []
            for ext in exts:
                out.append(f"{base}{ext}")
                out.append(f"{base}/index{ext}" if ext else f"{base}/index")
            return out

        if module.startswith("."):
            base_dir = importing_file.rsplit("/", 1)[0] if "/" in importing_file else ""
            resolved = normpath(f"{base_dir}/{module}") if base_dir else normpath(module)
            resolved = resolved.lstrip("./")
            for cand in candidates(resolved):
                if cand in known_files:
                    return cand
            return None

        # Bare specifier: only keep if it maps onto a real repo file (e.g. absolute-style imports)
        normalized = module.replace(".", "/")
        for cand in candidates(normalized):
            if cand in known_files:
                return cand
        return None

    @staticmethod
    def _role(path: str) -> str:
        lowered = path.lower()
        if any(k in lowered for k in ("route", "routes", "router", "controller", "controllers", "api")):
            return "interface"
        if any(k in lowered for k in ("service", "services", "usecase", "handler")):
            return "service"
        if any(k in lowered for k in ("model", "models", "schema", "repo", "repository", "dao", "database", "db")):
            return "data"
        return "internal"
