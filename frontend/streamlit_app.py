"""ExplainMySystem — Streamlit frontend.

Run:
  uvicorn backend.main:app --app-dir src --reload
  streamlit run frontend/streamlit_app.py
"""

from __future__ import annotations

import json
import uuid
from typing import Any

import httpx
import streamlit as st

DEFAULT_API = "http://localhost:8000"
API_V2 = "/api/v2"

st.set_page_config(page_title="ExplainMySystem", page_icon="🧭", layout="wide")

COLORS = {
    "Low": "#2e7d32", "Medium": "#f9a825", "High": "#e64a19", "Critical": "#b71c1c",
    "critical": "#b71c1c", "high": "#e64a19", "medium": "#f9a825", "low": "#2e7d32",
}


def api_base() -> str:
    return st.session_state.get("api_base", DEFAULT_API).rstrip("/")


def api_get(path: str) -> tuple[int, Any]:
    try:
        with httpx.Client(base_url=api_base(), timeout=120.0) as c:
            r = c.get(path)
        return r.status_code, r.json() if r.headers.get("content-type", "").startswith("application/json") else {"detail": r.text}
    except httpx.HTTPError as e:
        return 0, {"detail": str(e)}


def api_post(path: str, body: dict | None = None) -> tuple[int, Any]:
    try:
        with httpx.Client(base_url=api_base(), timeout=300.0) as c:
            r = c.post(path, json=body or {})
        return r.status_code, r.json() if r.headers.get("content-type", "").startswith("application/json") else {"detail": r.text}
    except httpx.HTTPError as e:
        return 0, {"detail": str(e)}


def badge(text: str, color: str) -> str:
    return f"<span style='background:{color};color:#fff;padding:3px 10px;border-radius:12px;font-size:0.85rem'>{text}</span>"


def render_mermaid(code: str, diagram_id: str | None = None) -> None:
    if not code:
        st.info("No diagram available.")
        return
    uid = diagram_id or str(uuid.uuid4()).replace("-", "")[:12]
    diagram_json = json.dumps(code)
    html = f"""
    <div id="mermaid-output-{uid}" style="min-height:400px;overflow:auto"></div>
    <div id="mermaid-error-{uid}" style="color:#b71c1c;font-family:monospace"></div>
    <script>
      (function() {{
        const diagram = {diagram_json};
        const output = document.getElementById('mermaid-output-{uid}');
        const errorBox = document.getElementById('mermaid-error-{uid}');
        const renderId = 'mermaid-{uid}';
        function draw() {{
          mermaid.initialize({{ startOnLoad: false, theme: 'neutral', securityLevel: 'loose' }});
          mermaid.render(renderId, diagram).then(r => {{ output.innerHTML = r.svg; }})
            .catch(e => {{ errorBox.textContent = e.message; }});
        }}
        if (window.mermaid) {{
          draw();
        }} else {{
          const script = document.createElement('script');
          script.src = 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js';
          script.onload = draw;
          script.onerror = function() {{ errorBox.textContent = 'Failed to load Mermaid CDN.'; }};
          document.head.appendChild(script);
        }}
      }})();
    </script>"""
    st.html(html, unsafe_allow_javascript=True)
    with st.expander("Mermaid source"):
        st.code(code, language="mermaid")


# ── V2 Platform UI ──────────────────────────────────────────────────────────

def run_analysis(repo_id: str) -> bool:
    """Run the full analysis pipeline and store results in session state."""
    with st.spinner("Analyzing repository…"):
        code, data = api_post(f"{API_V2}/repositories/{repo_id}/analyze")
    if code not in (200, 202):
        st.error(data.get("detail", data))
        return False
    st.session_state["analysis"] = data
    # Refresh repo record (status may have changed)
    rcode, repo = api_get(f"{API_V2}/repositories/{repo_id}")
    if rcode == 200:
        st.session_state["repo"] = repo
    if data.get("status") == "completed":
        st.success("Analysis complete.")
        return True
    st.error(f"Analysis failed: {data.get('error_message', 'unknown error')}")
    return False


def v2_sidebar() -> None:
    st.header("Connection")
    st.session_state["api_base"] = st.text_input("API", value=api_base())
    online = api_get("/health")[0] == 200
    st.markdown(badge("online" if online else "offline", "#2e7d32" if online else "#b71c1c"), unsafe_allow_html=True)

    st.divider()
    st.header("Analyze a repository")
    url = st.text_input("GitHub URL", placeholder="https://github.com/org/repo")
    branch = st.text_input("Branch (optional)", placeholder="main")
    if st.button("Analyze", type="primary", disabled=not online, key="analyze_new") and url:
        code, data = api_post(f"{API_V2}/repositories", {"url": url, "branch": branch or None})
        if code in (200, 201):
            st.session_state["repo_id"] = data["id"]
            st.session_state["repo"] = data
            run_analysis(data["id"])
        else:
            st.error(data.get("detail", data))

    st.divider()
    st.header("Load existing")
    rid = st.text_input("Repository ID")
    if st.button("Analyze", disabled=not online, key="analyze_existing") and rid:
        code, data = api_get(f"{API_V2}/repositories/{rid.strip()}")
        if code == 200:
            st.session_state["repo_id"] = data["id"]
            st.session_state["repo"] = data
            run_analysis(data["id"])
        else:
            st.error(data.get("detail", data))


def tab_dashboard(repo: dict, analysis: dict | None) -> None:
    st.subheader(f"{repo['owner']}/{repo['name']}")
    if analysis and analysis.get("status") == "failed":
        st.error(f"Analysis failed: {analysis.get('error_message', 'unknown error')}")
    elif analysis and analysis.get("status") != "completed":
        st.warning(f"Analysis status: {analysis.get('status', 'unknown')}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Status", repo.get("status", "—"))
    c2.metric("Branch", repo.get("default_branch", "—"))
    c3.metric("Commit", (repo.get("commit_sha") or "—")[:8])
    c4.metric("Languages", len(repo.get("language_stats", {})))
    if repo.get("language_stats"):
        st.bar_chart(repo["language_stats"])
    if analysis:
        st.markdown("### Analysis Summary")
        st.markdown(analysis.get("summary", ""))
        stack = analysis.get("technology_stack", {})
        cols = st.columns(4)
        cols[0].write("**Frontend:** " + ", ".join(stack.get("frontend", [])) or "—")
        cols[1].write("**Backend:** " + ", ".join(stack.get("backend", [])) or "—")
        cols[2].write("**Databases:** " + ", ".join(stack.get("databases", [])) or "—")
        cols[3].write("**Cloud:** " + ", ".join(stack.get("cloud", [])) or "—")


def _artifacts_missing_message(analysis: dict | None) -> str:
    if analysis and analysis.get("status") == "failed":
        return f"Analysis failed: {analysis.get('error_message', 'unknown error')}"
    if analysis and analysis.get("status") == "completed":
        return "No data found for this section."
    return "Run analysis first using the sidebar."


def tab_architecture(analysis: dict | None) -> None:
    if analysis and analysis.get("architecture_summary"):
        st.markdown(analysis["architecture_summary"])
    else:
        st.info(_artifacts_missing_message(analysis))


def tab_flows(repo_id: str, analysis: dict | None) -> None:
    code, flows = api_get(f"{API_V2}/repositories/{repo_id}/flows")
    if code != 200 or not flows:
        st.info(_artifacts_missing_message(analysis) if code == 404 else "No flows detected.")
        return
    for f in flows:
        with st.container(border=True):
            st.markdown(f"**{f.get('name', 'Flow')}**")
            st.caption(f.get("explanation", ""))
            st.write(" → ".join(f.get("path", [])))


def tab_diagrams(repo_id: str, analysis: dict | None) -> None:
    code, diagrams = api_get(f"{API_V2}/repositories/{repo_id}/diagrams")
    if code != 200 or not diagrams:
        st.info(_artifacts_missing_message(analysis))
        return
    for i, d in enumerate(diagrams):
        title = d.get("title") or d.get("diagram_type", "Diagram").replace("_", " ").title()
        st.markdown(f"### {title}")
        render_mermaid(d.get("mermaid_source", ""), diagram_id=d.get("diagram_type", f"diag{i}"))


def tab_complexity(repo_id: str, analysis: dict | None) -> None:
    code, data = api_get(f"{API_V2}/repositories/{repo_id}/metrics")
    if code != 200:
        st.info(_artifacts_missing_message(analysis))
        return
    st.markdown(badge(data.get("risk_level", "unknown"), COLORS.get(data.get("risk_level", ""), "#555")), unsafe_allow_html=True)
    m = data.get("metrics", {})
    c1, c2, c3 = st.columns(3)
    c1.metric("Avg complexity", m.get("avg_complexity", 0))
    c2.metric("Max complexity", m.get("max_complexity", 0))
    c3.metric("Files", m.get("total_files", 0))
    if m.get("hotspots"):
        st.markdown("**Hotspots**")
        for h in m["hotspots"]:
            st.write(f"- `{h['path']}` (score {h['score']})")


def tab_security(repo_id: str, analysis: dict | None) -> None:
    code, data = api_get(f"{API_V2}/repositories/{repo_id}/security")
    if code != 200:
        st.info(_artifacts_missing_message(analysis))
        return
    st.metric("Security Score", f"{data.get('score', 0)}/100")
    for f in data.get("findings", [])[:20]:
        sev = f.get("severity", "medium")
        st.markdown(badge(sev.upper(), COLORS.get(sev, "#555")), unsafe_allow_html=True)
        st.write(f"`{f.get('file')}:{f.get('line')}` — {f.get('description')}")


def tab_documentation(repo_id: str, analysis: dict | None) -> None:
    code, docs = api_get(f"{API_V2}/repositories/{repo_id}/documentation")
    if code != 200 or not docs:
        st.info(_artifacts_missing_message(analysis))
        return
    for doc in docs:
        with st.expander(doc.get("title", doc.get("doc_type", "Doc"))):
            st.markdown(doc.get("content", ""))


def tab_graph(repo_id: str) -> None:
    st.markdown("### Dependency Explorer")
    query = st.text_input("Search node", placeholder="e.g. AuthService, UserRepository")
    if query:
        code, files = api_get(f"{API_V2}/repositories/{repo_id}/files")
        if code == 200:
            matches = [f for f in files if query.lower() in f.get("file", "").lower()
                       or any(query.lower() in i.get("module", "").lower() for i in f.get("imports", []))]
            st.write(f"**{len(matches)}** matching files")
            for f in matches[:15]:
                st.write(f"- `{f['file']}` — imports: {', '.join(i['module'] for i in f.get('imports', [])[:5])}")


def tab_chat(repo_id: str) -> None:
    q = st.text_input("Ask about this repository", placeholder="How does authentication work?")
    if st.button("Ask") and q:
        code, data = api_post(f"{API_V2}/repositories/{repo_id}/chat", {"question": q})
        if code == 200:
            if not data.get("used_llm"):
                st.caption("Answered from retrieved codebase context (LLM unavailable or not configured).")
            st.markdown(data.get("answer", ""))
            for c in data.get("citations", []):
                with st.expander(c.get("source", "Citation")):
                    st.code(c.get("snippet", ""))
        else:
            detail = data.get("detail", data)
            st.error(detail if isinstance(detail, str) else str(detail))


def tab_agents(repo_id: str, analysis: dict | None) -> None:
    code, data = api_get(f"{API_V2}/repositories/{repo_id}/agents")
    if code != 200:
        st.info(_artifacts_missing_message(analysis))
        return
    st.markdown(f"**Coordinator:** {data.get('coordinator', '—')}")
    for agent in data.get("agents", []):
        st.write(f"- **{agent['agent']}** — {agent['status']} — {agent.get('detail', '')}")

    report_keys = [
        ("architecture_report", "Architecture Agent Report"),
        ("flow_report", "Flow Agent Report"),
        ("documentation_report", "Documentation Agent Report"),
        ("security_report", "Security Agent Report"),
        ("complexity_report", "Complexity Agent Report"),
    ]
    for key, title in report_keys:
        body = data.get(key)
        if body:
            with st.expander(title):
                st.markdown(body)


def v2_main() -> None:
    st.title("ExplainMySystem")
    st.caption("AI-powered code intelligence — architecture, flows, security, docs, and chat.")

    with st.sidebar:
        v2_sidebar()

    repo_id = st.session_state.get("repo_id")
    if not repo_id:
        st.info("Add a GitHub repository in the sidebar to get started.")
        return

    repo = st.session_state.get("repo")
    if not repo:
        code, repo = api_get(f"{API_V2}/repositories/{repo_id}")
        if code == 200:
            st.session_state["repo"] = repo

    analysis = st.session_state.get("analysis")
    if analysis is None:
        code, analysis = api_get(f"{API_V2}/repositories/{repo_id}/analysis")
        if code == 200:
            st.session_state["analysis"] = analysis
        else:
            analysis = None

    tabs = st.tabs([
        "Dashboard", "Architecture", "Flows", "Diagrams",
        "Complexity", "Security", "Documentation", "Graph", "Chat", "Agents",
    ])
    with tabs[0]: tab_dashboard(repo or {}, analysis)
    with tabs[1]: tab_architecture(analysis)
    with tabs[2]: tab_flows(repo_id, analysis)
    with tabs[3]: tab_diagrams(repo_id, analysis)
    with tabs[4]: tab_complexity(repo_id, analysis)
    with tabs[5]: tab_security(repo_id, analysis)
    with tabs[6]: tab_documentation(repo_id, analysis)
    with tabs[7]: tab_graph(repo_id)
    with tabs[8]: tab_chat(repo_id)
    with tabs[9]: tab_agents(repo_id, analysis)


def main() -> None:
    v2_main()


if __name__ == "__main__":
    main()
