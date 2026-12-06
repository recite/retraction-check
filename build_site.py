"""Build the public checker from an identified Retraction Watch CSV."""

import argparse
import csv
import hashlib
import html
import json
import re
import shutil
import subprocess
from datetime import date, datetime
from pathlib import Path
from urllib.parse import unquote

import markdown

SOURCE = "https://gitlab.com/crossref/retraction-watch-data"
API = "https://gitlab.com/api/v4/projects/crossref%2Fretraction-watch-data/repository"
BUILD = Path("build")
SITE = BUILD / "site"
NATURES = {"Retraction", "Correction", "Expression of concern", "Reinstatement"}
FIELDS = {
    "Record ID",
    "Title",
    "OriginalPaperDOI",
    "RetractionDOI",
    "RetractionNature",
    "RetractionDate",
    "RetractionPubMedID",
}


def fetch(*args):
    return subprocess.check_output(
        [
            "curl",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--retry",
            "3",
            "--max-time",
            "180",
            *args,
        ]
    )


def get_snapshot(ref):
    if ref != "main" and not re.fullmatch(r"[0-9a-f]{40}", ref):
        raise ValueError("Use a full GitLab commit ID")
    headers = fetch("--head", f"{API}/files/retraction_watch.csv?ref={ref}").decode()
    fields = dict(
        line.lower().split(": ", 1) for line in headers.splitlines() if ": " in line
    )
    revision = fields["x-gitlab-last-commit-id"]
    digest = fields["x-gitlab-content-sha256"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or not re.fullmatch(
        r"[0-9a-f]{64}", digest
    ):
        raise ValueError("Invalid GitLab file metadata")
    commit = json.loads(fetch(f"{API}/commits/{revision}"))
    if commit["id"] != revision:
        raise ValueError("Unexpected source revision")
    source_date = date.fromisoformat(commit["committed_date"][:10]).isoformat()
    csv_path = BUILD / f"{revision}.csv"
    if not csv_path.exists():
        fetch(
            "--output", str(csv_path), f"{SOURCE}/-/raw/{revision}/retraction_watch.csv"
        )
    with csv_path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != digest:
        csv_path.unlink()
        raise ValueError("CSV checksum differs from the GitLab file")
    return csv_path, {"revision": revision, "date": source_date, "sha256": digest}


def doi(value):
    value = unquote(value.strip()).casefold()
    value = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value)
    return value if re.fullmatch(r"10\.\d{4,9}/\S+", value) else ""


def read_notices(stream):
    reader = csv.DictReader(stream)
    if not FIELDS.issubset(reader.fieldnames or []):
        raise ValueError("Missing required Retraction Watch columns")
    records = []
    seen = set()
    for row in reader:
        if None in row or any(row[k] is None for k in FIELDS):
            raise ValueError(f"Malformed CSV row {reader.line_num}")
        rid = row["Record ID"]
        nature = row["RetractionNature"].strip()
        title = html.unescape(
            re.sub(
                r"</?(?:i|b|sub|sup|em|strong)\b[^>]*>", "", row["Title"], flags=re.I
            )
        ).strip()
        if not rid.isdecimal() or rid in seen or not title or nature not in NATURES:
            raise ValueError(
                f"Invalid or duplicate notice at CSV row {reader.line_num}"
            )
        seen.add(rid)
        published = datetime.strptime(row["RetractionDate"], "%m/%d/%Y %H:%M").date()
        pmid = row["RetractionPubMedID"].strip()
        records.append(
            [
                rid,
                title,
                doi(row["OriginalPaperDOI"]),
                nature,
                published.isoformat(),
                doi(row["RetractionDOI"]),
                pmid if pmid.isdecimal() and int(pmid) > 0 else "",
            ]
        )
    if not records:
        raise ValueError("The source contains no notices")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="main", help="GitLab data commit")
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    csv_path, metadata = get_snapshot(args.revision)
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        records = read_notices(stream)
    shutil.copytree("web", SITE, dirs_exist_ok=True)
    (SITE / "notices.json").write_text(
        json.dumps(
            {
                "source": metadata,
                "columns": [
                    "record_id",
                    "title",
                    "article_doi",
                    "notice_type",
                    "notice_date",
                    "notice_doi",
                    "notice_pmid",
                ],
                "records": records,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    guide = SITE / "guide"
    guide.mkdir(exist_ok=True)
    content = markdown.markdown(
        Path("README.md").read_text(), extensions=["fenced_code"]
    )
    (guide / "index.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Guide · Retraction Check</title>"
        '<link rel="stylesheet" href="../style.css">'
        '<main><nav><a href="../">Open the checker</a></nav>'
        + content
        + "</main></html>",
        encoding="utf-8",
    )
    print(f"Built {len(records):,} notices from {metadata['date']} ({csv_path.stem})")


if __name__ == "__main__":
    main()
