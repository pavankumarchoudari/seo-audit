"""Web page for the SEO audit (this is what runs on Streamlit Cloud).

It calls the same run_audit() as the API, so the page and the API always give the same numbers.
Run locally:  streamlit run streamlit_app.py
"""
import json

import streamlit as st

from app import config, storage
from app.audit import AuditError, make_client, run_audit

LABELS = {
    "title_meta": "Title & meta description",
    "broken_links": "Broken internal links",
    "h1": "One H1 per page",
    "image_alt": "Image alt text",
    "structured_data": "Structured data (JSON-LD)",
}

# On Streamlit Cloud the Groq key comes from the app's Secrets settings, not from a .env file.
try:
    if "GROQ_API_KEY" in st.secrets:
        config.GROQ_API_KEY = st.secrets["GROQ_API_KEY"]
except FileNotFoundError:
    pass  # no secrets file locally: .env (read by config.py) is used instead


def flat(rows: list[dict]) -> list[dict]:
    """Turn lists inside rows into text so the table shows them nicely."""
    return [{k: ", ".join(map(str, v)) if isinstance(v, list) else v for k, v in row.items()} for row in rows]


def show_report(report: dict):
    st.metric("Overall SEO score", f"{report['overall_score']} / 100")
    st.caption(f"{report['url']} · {report['pages_crawled']} pages crawled · "
               f"{report['links_checked']} internal links checked · {report['audited_at']}")
    for note in report["notes"]:
        st.info(note)

    st.subheader("Metrics")
    st.dataframe([{"Metric": LABELS[name], "Weight": report["weights"][name], "Score": m["score"],
                   "Result": "PASS" if m["passed"] else "FAIL", "Summary": m["summary"], "Rule": m["rule"]}
                  for name, m in report["metrics"].items()], hide_index=True, width="stretch")

    actions = report["action_list"]
    source = {"llm": "written by Groq from the numbers above",
              "fallback": "rule-based (LLM unavailable)", "none": ""}[actions["source"]]
    st.subheader("What to fix this week")
    if source:
        st.caption(source)
    if actions["source"] == "fallback" and actions.get("note"):
        st.warning(f"Why: {actions['note']}")
    elif actions["source"] == "llm" and actions.get("note"):
        st.caption(actions["note"])
    if actions["items"]:
        for item in actions["items"]:
            st.markdown(f"**{item['priority']}. {item['action']}**  \n{item['why']}")
    else:
        st.success(actions.get("note", "Nothing urgent."))

    st.subheader("Details")
    for name, m in report["metrics"].items():
        with st.expander(f"{LABELS[name]} ({len(m['details'])} rows)"):
            if m["details"]:
                st.dataframe(flat(m["details"]), hide_index=True, width="stretch")
            else:
                st.write("Nothing to show.")

    st.download_button("Download full report (JSON)", json.dumps(report, indent=2),
                       file_name="seo_report.json", mime="application/json")


st.set_page_config(page_title="SEO Audit", layout="wide")
st.title("SEO Audit")
st.write("Enter a product website. The crawler measures five SEO metrics; "
         "the LLM only writes the action list from those numbers.")

with st.form("audit"):
    url = st.text_input("Website URL", placeholder="https://example.com")
    max_pages = st.slider("Max pages to crawl", 5, 50, 20,
                          help="Bigger = more complete but slower")
    submitted = st.form_submit_button("Run audit")

if submitted:
    with st.spinner("Crawling... this can take a minute."):
        try:
            with make_client() as client:
                report = run_audit(url, client, max_pages=max_pages)
            report["id"] = storage.save_audit(report)
            st.session_state["report"] = report
        except AuditError as exc:
            st.error(exc.message)

with st.sidebar:
    st.header("Past audits")
    past = storage.list_audits(limit=10)
    if not past:
        st.caption("None yet.")
    for row in past:
        if st.button(f"{row['overall_score']} · {row['url']}", key=f"audit-{row['id']}"):
            st.session_state["report"] = storage.get_audit(row["id"])

if "report" in st.session_state:
    show_report(st.session_state["report"])
