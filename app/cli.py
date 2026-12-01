"""Command line: audit a site and save the JSON and a Markdown report (used for RESULTS.md).

    python -m app.cli https://example.com --max-pages 40 --out reports/example
"""
import argparse
import json
import sys
from pathlib import Path

from app import storage
from app.audit import AuditError, make_client, run_audit


def to_markdown(report: dict) -> str:
    lines = [f"# SEO report: {report['url']}", "",
             f"Audited {report['audited_at']} - {report['pages_crawled']} pages crawled, "
             f"{report['links_checked']} internal links checked.", "",
             f"**Overall score: {report['overall_score']} / 100**", "",
             "| Metric | Weight | Score | Result | Summary |", "|---|---|---|---|---|"]
    for name, m in report["metrics"].items():
        lines.append(f"| {name} | {report['weights'][name]} | {m['score']} | "
                     f"{'PASS' if m['passed'] else 'FAIL'} | {m['summary']} |")
    if report["notes"]:
        lines += ["", "Notes:"] + [f"- {n}" for n in report["notes"]]
    actions = report["action_list"]
    lines += ["", f"## Action list (source: {actions['source']})", ""]
    lines += [f"{a['priority']}. **{a['action']}** {a['why']}" for a in actions["items"]] or [actions.get("note", "")]

    lines += ["", "## Pages failing title/meta", "", "| Page | Title len | Meta len |", "|---|---|---|"]
    for d in report["metrics"]["title_meta"]["details"]:
        if not (d["title_ok"] and d["meta_ok"]):
            lines.append(f"| {d['page']} | {d['title_length']} | {d['meta_length']} |")
    lines += ["", "## Broken internal links", ""]
    broken = report["metrics"]["broken_links"]["details"]
    lines += [f"- {b['link']} -> HTTP {b['status']} (found on {', '.join(b['found_on'])})" for b in broken] or ["None found."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="SEO audit of a website")
    parser.add_argument("url")
    parser.add_argument("--max-pages", type=int, default=30)
    parser.add_argument("--out", default=None, help="file prefix; writes <out>.json and <out>.md")
    args = parser.parse_args(argv)

    try:
        with make_client() as client:
            report = run_audit(args.url, client, max_pages=args.max_pages)
    except AuditError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return 1

    report["id"] = storage.save_audit(report)
    markdown = to_markdown(report)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(f"{args.out}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        Path(f"{args.out}.md").write_text(markdown, encoding="utf-8")
        print(f"Saved {args.out}.json and {args.out}.md")
    print(markdown)
    return 0


if __name__ == "__main__":
    sys.exit(main())
