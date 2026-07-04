from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4

from backend.complexity.analyzer import ComplexityReport
from backend.domain.entities.parsed_code import ParsedFile
from backend.flow.discovery import DiscoveredFlow
from backend.security.analyzer import SecurityReport

_DOC_SYSTEM_PROMPT = (
    "You are a principal software engineer writing onboarding documentation for a "
    "codebase you have analyzed. Write clear, specific, technical prose that explains "
    "PURPOSE and BEHAVIOR — what the system does, why components exist, and how data "
    "flows. Ground every statement in the provided evidence (files, routes, models, "
    "database calls). Never invent features. Do not just restate file names; explain "
    "their role. Use markdown. Be concise but insightful."
)


@dataclass(slots=True)
class GeneratedDocument:
    doc_type: str
    title: str
    content_markdown: str
    id: str = field(default_factory=lambda: str(uuid4()))


class DocumentationGenerator:
    """Generate documentation, enriched by an LLM when one is available."""

    def __init__(self, llm=None) -> None:
        self._llm = llm

    def generate_all(
        self,
        repo_name: str,
        parsed_files: list[ParsedFile],
        flows: list[DiscoveredFlow],
        stack: dict[str, list[str]],
        architecture_summary: str,
        complexity: ComplexityReport,
        security: SecurityReport,
        source_map: dict[str, str] | None = None,
    ) -> list[GeneratedDocument]:
        profile = self._repo_profile(repo_name, parsed_files, flows, stack, complexity, security, source_map or {})
        return [
            self.executive_summary(repo_name, architecture_summary, complexity, security, parsed_files, flows, stack, profile),
            self.technical_overview(repo_name, parsed_files, stack),
            self.architecture_guide(repo_name, architecture_summary, flows, stack, parsed_files, profile),
            self.onboarding_guide(repo_name, parsed_files, stack, profile),
            self.api_documentation(parsed_files, profile),
            self.database_documentation(parsed_files, stack, profile),
            self.glossary(parsed_files),
        ]

    # ── LLM-enriched documents ────────────────────────────────────────────

    def executive_summary(
        self,
        name: str,
        summary: str,
        complexity: ComplexityReport,
        security: SecurityReport,
        files: list[ParsedFile],
        flows: list[DiscoveredFlow],
        stack: dict,
        profile: str,
    ) -> GeneratedDocument:
        api_count = sum(len(f.apis) for f in files)
        layers = self._layer_breakdown(files)

        narrative = self._llm_section(
            f"Write a 2-3 paragraph executive summary explaining what this system is, "
            f"its primary purpose, and the main capabilities a stakeholder should know. "
            f"Then add a short markdown section '## Recommendations' with 3-5 specific, "
            f"actionable engineering recommendations tailored to THIS codebase "
            f"(architecture, testing, security, scalability, maintainability).\n\n{profile}"
        )

        content = f"# Executive Summary: {name}\n\n{summary}\n\n"
        if narrative:
            content += narrative + "\n\n"
        else:
            content += (
                "## What This System Does\n"
                f"This repository is a **{', '.join(stack.get('backend', [])) or 'application'}** "
                f"with **{len(files)}** source files, **{api_count}** HTTP endpoints, and "
                f"**{len(flows)}** traced request flow(s).\n\n"
            )

        content += "## Module Layers\n"
        for layer, paths in layers.items():
            if paths:
                content += f"- **{layer.title()}** ({len(paths)}): " + ", ".join(f"`{p}`" for p in paths[:5])
                if len(paths) > 5:
                    content += f" (+{len(paths) - 5} more)"
                content += "\n"

        content += (
            f"\n## Key Metrics\n"
            f"- **Complexity risk**: {complexity.risk_level}\n"
            f"- **Security score**: {security.score}/100 ({security.risk_level} risk)\n"
            f"- **Files analyzed**: {complexity.metrics.get('total_files', len(files))}\n"
            f"- **Maintainability index**: {complexity.maintainability_index or 'n/a'}\n"
        )

        if not narrative:
            content += "\n## Recommendations\n"
            recs = complexity.recommendations[:3] + security.recommendations[:2]
            for rec in recs:
                content += f"- {rec}\n"
        return GeneratedDocument("executive_summary", f"Executive Summary — {name}", content)

    def architecture_guide(
        self,
        name: str,
        summary: str,
        flows: list[DiscoveredFlow],
        stack: dict,
        files: list[ParsedFile],
        profile: str,
    ) -> GeneratedDocument:
        layers = self._layer_breakdown(files)

        narrative = self._llm_section(
            "Write an architecture overview (2-4 paragraphs) explaining how this system "
            "is structured, the responsibility of each layer (routes, controllers, "
            "services, models), how a request travels through the system end to end, and "
            "any notable design patterns or trade-offs. Reference real files.\n\n" + profile
        )

        content = f"# Architecture Guide: {name}\n\n## Overview\n{summary}\n\n"
        if narrative:
            content += "## How It Works\n" + narrative + "\n\n"

        content += "## Layered Structure\n"
        for layer, paths in layers.items():
            content += f"\n### {layer.title()}\n"
            if not paths:
                content += "_None detected_\n"
                continue
            for p in paths[:12]:
                pf = next((f for f in files if f.file == p), None)
                detail = []
                if pf and pf.apis:
                    detail.append(f"{len(pf.apis)} routes")
                if pf and pf.functions:
                    detail.append(f"{len(pf.functions)} functions")
                content += f"- `{p}`" + (f" — {', '.join(detail)}" if detail else "") + "\n"

        content += "\n## Detected Patterns\n"
        if stack.get("backend"):
            content += f"- Backend framework pattern ({', '.join(stack['backend'])})\n"
        if stack.get("frontend"):
            content += f"- Frontend SPA pattern ({', '.join(stack['frontend'])})\n"
        if stack.get("databases"):
            content += f"- Data persistence via {', '.join(stack['databases'])}\n"

        content += "\n## Request Flows\n"
        for flow in flows[:10]:
            content += f"### {flow.name}\n{flow.explanation}\n\nPath: {' → '.join(f'`{s}`' for s in flow.path)}\n\n"
        return GeneratedDocument("architecture_guide", f"Architecture Guide — {name}", content)

    def onboarding_guide(self, name: str, files: list[ParsedFile], stack: dict, profile: str) -> GeneratedDocument:
        entrypoints = [f.file for f in files if any(k in f.file.lower() for k in ("main", "app", "index", "server"))]

        narrative = self._llm_section(
            "Write a short 'Mental Model' section (1-2 paragraphs) that helps a new "
            "developer understand this codebase quickly: what to read first and why, and "
            "the single most important concept to grasp.\n\n" + profile
        )

        content = (
            f"# Developer Onboarding Guide: {name}\n\n"
            "## Getting Started\n"
            "1. Clone the repository\n"
            "2. Install dependencies (`npm install` / `pip install -r requirements.txt` as appropriate)\n"
            "3. Configure environment (see config files below)\n"
            "4. Start from the entrypoint files listed below\n\n"
        )
        if narrative:
            content += "## Mental Model\n" + narrative + "\n\n"

        content += (
            f"## Detected Stack\n"
            f"- Backend: {', '.join(stack.get('backend', [])) or 'see package.json / requirements'}\n"
            f"- Database: {', '.join(stack.get('databases', [])) or 'none detected'}\n\n"
            "## Entrypoints\n"
        )
        for ep in entrypoints[:10] or ["No clear entrypoints detected"]:
            content += f"- `{ep}`\n"

        content += "\n## Key Modules\n"
        ranked = sorted(files, key=lambda f: len(f.apis) + len(f.functions), reverse=True)
        for pf in ranked[:12]:
            parts = []
            if pf.apis:
                parts.append(f"{len(pf.apis)} routes")
            if pf.functions:
                parts.append(f"{len(pf.functions)} functions")
            if pf.classes:
                parts.append(f"{len(pf.classes)} classes")
            content += f"- `{pf.file}` — {', '.join(parts) or 'module'}\n"
            if pf.functions[:5]:
                content += f"  - Functions: {', '.join(f.name for f in pf.functions[:5])}\n"

        content += "\n## Suggested Reading Order\n"
        layers = self._layer_breakdown(files)
        step = 1
        for layer in ["routes", "controllers", "services", "models", "config"]:
            for path in layers.get(layer, [])[:3]:
                content += f"{step}. `{path}`\n"
                step += 1
        return GeneratedDocument("onboarding_guide", f"Onboarding Guide — {name}", content)

    def api_documentation(self, files: list[ParsedFile], profile: str) -> GeneratedDocument:
        content = "# API Documentation\n\n"
        seen: set[tuple[str, str]] = set()
        apis: list[tuple[str, object]] = []
        for pf in files:
            for api in pf.apis:
                key = (api.method, api.path)
                if key in seen:
                    continue
                seen.add(key)
                apis.append((pf.file, api))

        if not apis:
            content += "No API endpoints detected.\n"
            return GeneratedDocument("api_documentation", "API Documentation", content)

        narrative = self._llm_section(
            "In 1-2 short paragraphs, explain what these HTTP endpoints collectively let "
            "clients do and group them by capability (e.g. authentication, events, "
            "messaging). Only use the endpoints listed.\n\n" + profile
        )
        if narrative:
            content += narrative + "\n\n"

        content += f"**{len(apis)} unique endpoints** detected.\n\n"
        content += "| Method | Path | Handler File |\n|--------|------|-------------|\n"
        for file, api in sorted(apis, key=lambda x: (x[1].path, x[1].method))[:60]:
            content += f"| {api.method} | `{api.path}` | `{file}` |\n"

        by_file: dict[str, list] = {}
        for file, api in apis:
            by_file.setdefault(file, []).append(api)
        content += "\n## Endpoints by Route File\n"
        for file, endpoints in sorted(by_file.items()):
            content += f"\n### `{file}`\n"
            for api in endpoints:
                content += f"- **{api.method}** `{api.path}`\n"
        return GeneratedDocument("api_documentation", "API Documentation", content)

    def database_documentation(self, files: list[ParsedFile], stack: dict, profile: str) -> GeneratedDocument:
        content = "# Database Documentation\n\n"
        if stack.get("databases"):
            content += f"**Detected database technology:** {', '.join(stack['databases'])}\n\n"

        dbs = [(pf.file, d) for pf in files for d in pf.database_calls]
        mongo_imports = [
            pf.file for pf in files
            if any("mongoose" in i.module or "mongodb" in i.module for i in pf.imports)
        ]
        model_files = [f.file for f in files if any(k in f.file.lower() for k in ("model", "schema"))]

        if (dbs or model_files) and stack.get("databases"):
            narrative = self._llm_section(
                "In 1-2 paragraphs, explain the data model: what core entities/collections "
                "this system stores, how they relate, and the main read/write patterns. "
                "Only use the listed models and database operations.\n\n" + profile
            )
            if narrative:
                content += narrative + "\n\n"

        if mongo_imports:
            content += "## MongoDB / Mongoose Usage\n"
            for f in mongo_imports[:15]:
                content += f"- `{f}` imports mongoose/mongodb\n"

        if not dbs and not mongo_imports:
            content += "No database interactions detected in parsed source.\n"
        elif dbs:
            content += "\n## Database Operations\n"
            for file, db in dbs[:40]:
                content += f"- **{file}** line {db.line}: `{db.operation}` via {db.engine or 'unknown'}\n"

        if model_files:
            content += "\n## Schema / Model Files\n"
            for mf in model_files[:15]:
                content += f"- `{mf}`\n"
        return GeneratedDocument("database_documentation", "Database Documentation", content)

    # ── Deterministic documents ───────────────────────────────────────────

    def technical_overview(self, name: str, files: list[ParsedFile], stack: dict) -> GeneratedDocument:
        langs: dict[str, int] = {}
        for pf in files:
            langs[pf.language.value] = langs.get(pf.language.value, 0) + 1
        content = (
            f"# Technical Overview: {name}\n\n"
            "## Technology Stack\n"
            f"- **Frontend**: {', '.join(stack.get('frontend', [])) or 'None detected'}\n"
            f"- **Backend**: {', '.join(stack.get('backend', [])) or 'None detected'}\n"
            f"- **Databases**: {', '.join(stack.get('databases', [])) or 'None detected'}\n"
            f"- **Cloud**: {', '.join(stack.get('cloud', [])) or 'None detected'}\n\n"
            "## Language Breakdown\n"
        )
        for lang, count in sorted(langs.items(), key=lambda x: -x[1]):
            content += f"- {lang}: {count} files\n"

        content += f"\n## Totals\n- Files: {len(files)}\n"
        content += f"- Classes: {sum(len(f.classes) for f in files)}\n"
        content += f"- Functions: {sum(len(f.functions) for f in files)}\n"
        content += f"- API endpoints: {sum(len(f.apis) for f in files)}\n"

        config_files = [f.file for f in files if "config" in f.file.lower()]
        if config_files:
            content += "\n## Configuration Files\n"
            for cf in config_files[:10]:
                content += f"- `{cf}`\n"
        return GeneratedDocument("technical_overview", f"Technical Overview — {name}", content)

    def glossary(self, files: list[ParsedFile]) -> GeneratedDocument:
        content = "# Repository Glossary\n\n"
        classes = sorted({c.name for pf in files for c in pf.classes})
        functions = sorted({fn.name for pf in files for fn in pf.functions})

        if classes:
            content += "## Classes\n"
            for cls in classes[:40]:
                loc = next((pf.file for pf in files for c in pf.classes if c.name == cls), "")
                content += f"- **{cls}** — defined in `{loc}`\n"

        if functions:
            content += "\n## Functions\n"
            for fn in functions[:50]:
                loc = next((pf.file for pf in files for f in pf.functions if f.name == fn), "")
                content += f"- **{fn}()** — in `{loc}`\n"

        if not classes and not functions:
            content += "_No named classes or functions extracted from source._\n"
        return GeneratedDocument("glossary", "Repository Glossary", content)

    # ── Helpers ───────────────────────────────────────────────────────────

    def _llm_section(self, prompt: str) -> str | None:
        if not self._llm or not getattr(self._llm, "enabled", False):
            return None
        return self._llm.complete(_DOC_SYSTEM_PROMPT, prompt, max_tokens=1100)

    def _repo_profile(
        self,
        name: str,
        files: list[ParsedFile],
        flows: list[DiscoveredFlow],
        stack: dict,
        complexity: ComplexityReport,
        security: SecurityReport,
        source_map: dict[str, str],
    ) -> str:
        layers = self._layer_breakdown(files)
        apis = sorted({(a.method, a.path) for pf in files for a in pf.apis})
        models = layers.get("models", [])
        db_calls = [(pf.file, d) for pf in files for d in pf.database_calls]

        lines = [f"# Repository: {name}"]
        lines.append(
            f"Stack: backend={stack.get('backend', [])}, frontend={stack.get('frontend', [])}, "
            f"databases={stack.get('databases', [])}, cloud={stack.get('cloud', [])}"
        )
        lines.append(f"Files: {len(files)} | Endpoints: {len(apis)} | Flows: {len(flows)}")
        lines.append(f"Complexity risk: {complexity.risk_level} | Security: {security.score}/100")

        lines.append("\n## Layers")
        for layer, paths in layers.items():
            if paths:
                lines.append(f"- {layer}: {', '.join(paths[:12])}")

        if apis:
            lines.append("\n## Endpoints")
            for method, path in apis[:30]:
                lines.append(f"- {method} {path}")

        if models:
            lines.append("\n## Models/Schemas")
            lines.extend(f"- {m}" for m in models[:15])

        if db_calls:
            ops: dict[str, int] = {}
            for _, d in db_calls:
                ops[d.operation] = ops.get(d.operation, 0) + 1
            lines.append("\n## Database operations (counts): " + ", ".join(f"{k}={v}" for k, v in ops.items()))

        snippets = self._key_snippets(files, source_map)
        if snippets:
            lines.append("\n## Key file excerpts")
            for path, snippet in snippets:
                lines.append(f"\n### {path}\n```\n{snippet}\n```")

        return "\n".join(lines)

    @staticmethod
    def _key_snippets(files: list[ParsedFile], source_map: dict[str, str]) -> list[tuple[str, str]]:
        """Pick a few high-signal files and return short excerpts for LLM grounding."""
        if not source_map:
            return []
        priority: list[str] = []
        for needle in ("readme", "package.json", "index.js", "app.js", "server.js", "main.py"):
            for path in source_map:
                if needle in path.lower() and path not in priority:
                    priority.append(path)
        for pf in files:
            low = pf.file.lower()
            if ("route" in low or "controller" in low) and pf.file in source_map and pf.file not in priority:
                priority.append(pf.file)
            if len(priority) >= 6:
                break

        snippets: list[tuple[str, str]] = []
        for path in priority[:6]:
            text = source_map.get(path, "")
            if text:
                snippets.append((path, text[:900]))
        return snippets

    @staticmethod
    def _layer_breakdown(files: list[ParsedFile]) -> dict[str, list[str]]:
        layers: dict[str, list[str]] = {
            "routes": [], "controllers": [], "services": [],
            "models": [], "config": [], "utils": [],
        }
        for pf in files:
            lower = pf.file.lower()
            if any(k in lower for k in ("route", "routes", "router")):
                layers["routes"].append(pf.file)
            elif "controller" in lower:
                layers["controllers"].append(pf.file)
            elif any(k in lower for k in ("service", "services")):
                layers["services"].append(pf.file)
            elif any(k in lower for k in ("model", "schema")):
                layers["models"].append(pf.file)
            elif "config" in lower:
                layers["config"].append(pf.file)
            elif "util" in lower:
                layers["utils"].append(pf.file)
        return layers
