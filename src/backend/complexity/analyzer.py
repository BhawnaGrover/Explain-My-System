from __future__ import annotations

from dataclasses import dataclass, field

from backend.domain.entities.parsed_code import ParsedFile
from backend.domain.value_objects.language import SourceLanguage

try:
    from radon.complexity import cc_visit
    from radon.metrics import mi_visit

    _HAS_RADON = True
except ImportError:
    _HAS_RADON = False


@dataclass(slots=True)
class ComplexityReport:
    risk_level: str
    avg_complexity: float
    max_complexity: float
    god_classes: list[str] = field(default_factory=list)
    circular_dependencies: int = 0
    complex_files_pct: float = 0.0
    large_files_pct: float = 0.0
    maintainability_index: float | None = None
    hotspots: list[dict] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)


class ComplexityAnalyzer:
    """Detect engineering risks using Radon and coupling heuristics."""

    COMPLEX_THRESHOLD = 15
    LARGE_FILE_LOC = 300
    GOD_CLASS_METHODS = 20

    def analyze(self, parsed_files: list[ParsedFile], source_map: dict[str, str] | None = None) -> ComplexityReport:
        source_map = source_map or {}
        complexities: list[float] = []
        hotspots: list[dict] = []
        god_classes: list[str] = []
        complex_count = 0
        large_count = 0
        mi_values: list[float] = []

        import_graph: dict[str, set[str]] = {pf.file: set() for pf in parsed_files}

        for pf in parsed_files:
            file_complexity = sum(len(fn.calls) + 1 for fn in pf.functions) + len(pf.classes)
            complexities.append(float(file_complexity))
            if file_complexity > self.COMPLEX_THRESHOLD:
                complex_count += 1
            if pf.loc > self.LARGE_FILE_LOC:
                large_count += 1

            for cls in pf.classes:
                if len(cls.methods) > self.GOD_CLASS_METHODS:
                    god_classes.append(f"{pf.file}::{cls.name}")

            if file_complexity >= 8:
                hotspots.append({
                    "path": pf.file,
                    "score": round(file_complexity, 2),
                    "reasons": [f"complexity score {file_complexity}"],
                })

            for imp in pf.imports:
                import_graph[pf.file].add(imp.module)

            if pf.language == SourceLanguage.PYTHON and pf.file in source_map and _HAS_RADON:
                try:
                    mi = mi_visit(source_map[pf.file], multi=True)
                    mi_values.append(mi)
                except Exception:
                    pass

        total = max(len(parsed_files), 1)
        avg = sum(complexities) / max(len(complexities), 1)
        max_c = max(complexities) if complexities else 0.0
        mi_avg = sum(mi_values) / len(mi_values) if mi_values else None

        risk = self._risk_level(avg, max_c, len(god_classes), complex_count / total)
        recommendations = self._recommendations(god_classes, complex_count, large_count, total)

        return ComplexityReport(
            risk_level=risk,
            avg_complexity=round(avg, 2),
            max_complexity=round(max_c, 2),
            god_classes=god_classes[:10],
            circular_dependencies=self._count_cycles(import_graph),
            complex_files_pct=round(100 * complex_count / total, 1),
            large_files_pct=round(100 * large_count / total, 1),
            maintainability_index=round(mi_avg, 1) if mi_avg else None,
            hotspots=sorted(hotspots, key=lambda h: h["score"], reverse=True)[:10],
            recommendations=recommendations,
            metrics={
                "total_files": len(parsed_files),
                "total_functions": sum(len(pf.functions) for pf in parsed_files),
                "total_classes": sum(len(pf.classes) for pf in parsed_files),
            },
        )

    @staticmethod
    def _risk_level(avg: float, max_c: float, god_classes: int, complex_pct: float) -> str:
        score = avg * 0.3 + max_c * 0.2 + god_classes * 5 + complex_pct * 30
        if score >= 40:
            return "High"
        if score >= 20:
            return "Medium"
        return "Low"

    @staticmethod
    def _recommendations(god_classes: list, complex_count: int, large_count: int, total: int) -> list[str]:
        recs: list[str] = []
        if god_classes:
            recs.append(f"Split {len(god_classes)} god class(es) into smaller, focused classes.")
        if complex_count > total * 0.2:
            recs.append("Refactor complex files — extract functions and reduce branching.")
        if large_count > total * 0.15:
            recs.append("Break large files into modules with single responsibilities.")
        if not recs:
            recs.append("Complexity is within acceptable thresholds.")
        return recs

    @staticmethod
    def _count_cycles(graph: dict[str, set[str]]) -> int:
        cycles = 0
        visited: set[str] = set()
        stack: set[str] = set()

        def dfs(node: str) -> None:
            nonlocal cycles
            visited.add(node)
            stack.add(node)
            for neighbor in graph.get(node, set()):
                if neighbor not in visited:
                    dfs(neighbor)
                elif neighbor in stack:
                    cycles += 1
            stack.discard(node)

        for node in graph:
            if node not in visited:
                dfs(node)
        return cycles
