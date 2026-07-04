from __future__ import annotations

import re
from dataclasses import dataclass, field

from backend.domain.entities.parsed_code import ParsedFile


@dataclass(slots=True)
class SecurityFinding:
    severity: str
    category: str
    file: str
    line: int
    description: str
    recommendation: str


@dataclass(slots=True)
class SecurityReport:
    score: int
    risk_level: str
    findings: list[SecurityFinding] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


class SecurityAnalyzer:
    """Scan for hardcoded secrets, unsafe SQL, and auth anti-patterns."""

    _SECRET_PATTERNS = [
        (re.compile(r'(?i)(api[_-]?key|secret|password|token)\s*=\s*["\'][^"\']{8,}["\']'), "hardcoded_secret"),
        (re.compile(r'(?i)(aws|sk_live|sk_test)_[a-z0-9]{10,}'), "api_key"),
        (re.compile(r'-----BEGIN (RSA |EC )?PRIVATE KEY-----'), "private_key"),
    ]
    _SQL_INJECTION = re.compile(r'(?i)(execute|query|raw)\s*\(\s*[f"\'].*(%s|\{).*\+')
    _UNSAFE_AUTH = re.compile(r'(?i)(verify\s*=\s*False|CORS.*\*|allow_all_origins\s*=\s*True)')
    _ENV_EXPOSURE = re.compile(r'(?i)(print|log|console\.log)\s*\(.*(password|secret|token)')

    def analyze(self, parsed_files: list[ParsedFile], source_map: dict[str, str]) -> SecurityReport:
        findings: list[SecurityFinding] = []

        for pf in parsed_files:
            source = source_map.get(pf.file, "")
            if not source:
                continue
            lines = source.splitlines()
            for i, line in enumerate(lines, start=1):
                for pattern, category in self._SECRET_PATTERNS:
                    if pattern.search(line):
                        findings.append(SecurityFinding(
                            severity="critical",
                            category=category,
                            file=pf.file,
                            line=i,
                            description=f"Potential {category.replace('_', ' ')} detected.",
                            recommendation="Move secrets to environment variables or a secrets manager.",
                        ))
                if self._SQL_INJECTION.search(line):
                    findings.append(SecurityFinding(
                        severity="high",
                        category="sql_injection",
                        file=pf.file,
                        line=i,
                        description="Possible unsafe SQL string concatenation.",
                        recommendation="Use parameterized queries or an ORM.",
                    ))
                if self._UNSAFE_AUTH.search(line):
                    findings.append(SecurityFinding(
                        severity="medium",
                        category="insecure_auth",
                        file=pf.file,
                        line=i,
                        description="Insecure authentication or CORS configuration.",
                        recommendation="Review auth settings and restrict CORS origins.",
                    ))
                if self._ENV_EXPOSURE.search(line):
                    findings.append(SecurityFinding(
                        severity="medium",
                        category="sensitive_logging",
                        file=pf.file,
                        line=i,
                        description="Sensitive value may be logged.",
                        recommendation="Remove sensitive data from log output.",
                    ))

        score = max(0, 100 - sum(self._deduction(f.severity) for f in findings))
        risk = "Low" if score >= 80 else "Medium" if score >= 50 else "High"
        recs = list({f.recommendation for f in findings[:10]}) or ["No security issues detected."]

        return SecurityReport(score=score, risk_level=risk, findings=findings[:50], recommendations=recs)

    @staticmethod
    def _deduction(severity: str) -> int:
        return {"critical": 25, "high": 15, "medium": 8, "low": 3}.get(severity, 5)
