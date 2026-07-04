from __future__ import annotations

from dataclasses import dataclass
from collections import deque

from backend.domain.entities.parsed_code import ParsedFile


@dataclass(slots=True)
class DiscoveredFlow:
    name: str
    summary: str
    path: list[str]
    explanation: str
    flow_type: str = "request"


class FlowDiscoveryEngine:
    """Trace request/API flows through parsed source at file and function level."""

    _API_KEYWORDS = ("route", "router", "controller", "api", "handler", "endpoint")
    _SERVICE_KEYWORDS = ("service", "usecase", "use_case", "manager", "handler")
    _DATA_KEYWORDS = ("repo", "repository", "dao", "db", "database", "model", "query", "sql")

    def discover(self, parsed_files: list[ParsedFile]) -> list[DiscoveredFlow]:
        by_file = {pf.file: pf for pf in parsed_files}
        flows: list[DiscoveredFlow] = []
        seen: set[tuple[str, ...]] = set()

        for pf in parsed_files:
            role = self._file_role(pf.file)
            if role != "interface":
                continue
            for api in pf.apis:
                chain = self._trace_from_api(pf, api.path, api.handler, by_file)
                if len(chain) < 2:
                    continue
                key = tuple(chain)
                if key in seen:
                    continue
                seen.add(key)
                name = self._flow_name(api.path, api.method)
                flows.append(
                    DiscoveredFlow(
                        name=name,
                        summary=" → ".join(chain),
                        path=chain,
                        explanation=self._explain(chain),
                        flow_type=self._classify_flow(api.path),
                    )
                )
                if len(flows) >= 20:
                    return flows

        if not flows:
            flows.extend(self._discover_import_chains(parsed_files))
        return flows[:20]

    def _trace_from_api(
        self,
        entry: ParsedFile,
        path: str,
        handler: str,
        by_file: dict[str, ParsedFile],
    ) -> list[str]:
        chain = [f"API {path} ({entry.file})"]
        if handler:
            chain.append(f"Handler {handler}")

        for func in entry.functions:
            if handler and func.name != handler and handler not in func.name:
                continue
            for call in func.calls[:5]:
                target = self._resolve_call(call, by_file)
                if target and target not in chain:
                    chain.append(target)

        for pf in by_file.values():
            if pf.file == entry.file:
                continue
            role = self._file_role(pf.file)
            if role == "service" and any(
                pf.file in imp.module or imp.module in pf.file for imp in entry.imports
            ):
                chain.append(f"Service ({pf.file})")
            if role == "data":
                for imp in entry.imports:
                    if pf.file in imp.module or imp.module in pf.file:
                        chain.append(f"Database ({pf.file})")

        return chain

    def _discover_import_chains(self, parsed_files: list[ParsedFile]) -> list[DiscoveredFlow]:
        flows: list[DiscoveredFlow] = []
        interfaces = [pf for pf in parsed_files if self._file_role(pf.file) == "interface"]
        for entry in interfaces[:5]:
            queue: deque[list[str]] = deque([[entry.file]])
            while queue:
                path = queue.popleft()
                if len(path) > 6:
                    continue
                current = by_file.get(path[-1]) if (by_file := {pf.file: pf for pf in parsed_files}) else None
                if current is None:
                    continue
                for imp in current.imports:
                    target = self._match_import(imp.module, parsed_files)
                    if target and target not in path:
                        new_path = path + [target]
                        roles = {self._file_role(f) for f in new_path}
                        if "interface" in roles and ("service" in roles or "data" in roles):
                            flows.append(
                                DiscoveredFlow(
                                    name=f"Import flow from {entry.file}",
                                    summary=" → ".join(new_path),
                                    path=new_path,
                                    explanation=self._explain([f"({p})" for p in new_path]),
                                    flow_type="import",
                                )
                            )
                        queue.append(new_path)
        return flows

    def _resolve_call(self, call: str, by_file: dict[str, ParsedFile]) -> str | None:
        for pf in by_file.values():
            if any(fn.name == call or call.endswith(f".{fn.name}") for fn in pf.functions):
                role = self._file_role(pf.file)
                return f"{role.title()} {call} ({pf.file})"
        return f"Call {call}" if call else None

    @staticmethod
    def _match_import(module: str, parsed_files: list[ParsedFile]) -> str | None:
        module = module.replace(".", "/")
        for pf in parsed_files:
            stem = pf.file.replace(".py", "").replace(".ts", "").replace(".js", "")
            if module in stem or stem.endswith(module.split("/")[-1]):
                return pf.file
        return None

    def _file_role(self, path: str) -> str:
        lowered = path.lower()
        if any(k in lowered for k in self._API_KEYWORDS):
            return "interface"
        if any(k in lowered for k in self._SERVICE_KEYWORDS):
            return "service"
        if any(k in lowered for k in self._DATA_KEYWORDS):
            return "data"
        return "internal"

    @staticmethod
    def _flow_name(path: str, method: str) -> str:
        lowered = path.lower()
        if "login" in lowered or "auth" in lowered:
            return "Authentication flow"
        if "register" in lowered or "signup" in lowered:
            return "User registration flow"
        if "checkout" in lowered or "order" in lowered or "cart" in lowered:
            return "Checkout flow"
        return f"{method} {path} flow"

    @staticmethod
    def _classify_flow(path: str) -> str:
        lowered = path.lower()
        if "login" in lowered or "auth" in lowered:
            return "authentication"
        if "register" in lowered:
            return "registration"
        if "checkout" in lowered or "order" in lowered:
            return "checkout"
        return "api_request"

    @staticmethod
    def _explain(chain: list[str]) -> str:
        if len(chain) < 2:
            return "Single-step flow with no downstream dependencies detected."
        return (
            f"A request enters at {chain[0]}, passes through "
            f"{len(chain) - 2} intermediate layer(s), and reaches {chain[-1]}."
        )
