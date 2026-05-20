"""Step 0 inspection: list databases, collections, and tenant_info samples.

Run with:
    uv run python -m app.scripts.inspect_mongo
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bson import ObjectId
from dotenv import load_dotenv
from pymongo import MongoClient


def _json_default(value: Any) -> Any:
    if isinstance(value, ObjectId):
        return f"ObjectId({value})"
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _describe_value(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "string"
    if isinstance(value, ObjectId):
        return "ObjectId"
    if isinstance(value, datetime):
        return "datetime"
    if isinstance(value, list):
        if not value:
            return "array(empty)"
        return f"array<{_describe_value(value[0])}>"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _describe_doc(doc: dict, prefix: str = "") -> list[str]:
    lines: list[str] = []
    for key, value in doc.items():
        path = f"{prefix}{key}"
        lines.append(f"- `{path}`: {_describe_value(value)}")
        if isinstance(value, dict):
            lines.extend(_describe_doc(value, prefix=f"{path}."))
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            lines.extend(_describe_doc(value[0], prefix=f"{path}[0]."))
    return lines


def main() -> None:
    load_dotenv()
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        raise SystemExit("MONGODB_URI not set in .env")

    client: MongoClient = MongoClient(uri, serverSelectionTimeoutMS=15000)
    # Force a server check up front so we fail fast on bad URIs.
    client.admin.command("ping")

    md: list[str] = []
    md.append("# MongoDB Inspection Report")
    md.append("")
    md.append(f"_Generated: {datetime.now(timezone.utc).isoformat()}_")
    md.append("")

    md.append("## Databases and collections")
    md.append("")
    db_names = [n for n in client.list_database_names() if n not in {"admin", "local", "config"}]
    for db_name in db_names:
        md.append(f"### `{db_name}`")
        md.append("")
        db = client[db_name]
        for coll in sorted(db.list_collection_names()):
            try:
                count = db[coll].estimated_document_count()
            except Exception:
                count = "?"
            md.append(f"- `{coll}` ({count} docs)")
        md.append("")

    # Probe likely tenant collection names across all databases.
    candidate_names = ["tenant_info", "tenants", "tenant", "tenant_plugins"]
    md.append("## Tenant collection probe")
    md.append("")
    md.append(f"Probing for: {', '.join(f'`{c}`' for c in candidate_names)}")
    md.append("")

    matches: list[tuple[str, str]] = []
    for db_name in db_names:
        db = client[db_name]
        existing = set(db.list_collection_names())
        for cand in candidate_names:
            if cand in existing:
                matches.append((db_name, cand))

    if not matches:
        md.append("**No tenant-like collection found in any database.**")
        md.append("")
    else:
        for db_name, coll_name in matches:
            db = client[db_name]
            coll = db[coll_name]
            md.append(f"### `{db_name}.{coll_name}`")
            md.append("")
            md.append(f"Total documents: {coll.estimated_document_count()}")
            md.append("")

            samples = list(coll.find().limit(3))
            if not samples:
                md.append("No documents found.")
                md.append("")
                continue

            md.append("#### Field structure (from first sample)")
            md.append("")
            md.extend(_describe_doc(samples[0]))
            md.append("")

            md.append("#### Sample documents (up to 3)")
            md.append("")
            for i, doc in enumerate(samples, start=1):
                md.append(f"**Sample {i}:**")
                md.append("")
                md.append("```json")
                md.append(json.dumps(doc, indent=2, default=_json_default))
                md.append("```")
                md.append("")

            md.append("#### Top-level keys (all samples)")
            md.append("")
            keys: set[str] = set()
            for doc in samples:
                keys.update(doc.keys())
            for key in sorted(keys):
                md.append(f"- `{key}`")
            md.append("")

    report = "\n".join(md)
    out = Path(__file__).resolve().parents[2] / "mongo_inspection.md"
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nReport written to: {out}")


if __name__ == "__main__":
    main()
