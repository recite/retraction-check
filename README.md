# Retraction Check: find retracted papers in your reference list

Before you submit a manuscript, paste your references into [Retraction Check](https://recite.github.io/retraction-check/). It looks for publication notices in the Retraction Watch database and links you to the evidence so you can decide whether to revise a citation. The checker downloads the index to your browser. Your reference list stays on your device.

## Try a Reference

Paste this article DOI, or select **Try an example** in the checker.

```text
10.1016/S0140-6736(97)11096-0
```

You should see two notices for the same Lancet paper, a [correction on March 6, 2004](https://doi.org/10.1016/S0140-6736(04)15715-2) and a [retraction on February 6, 2010](https://doi.org/10.1016/S0140-6736(10)60175-4). Read the notices together. An article can also have a later reinstatement.

## Check a Bibliography

Paste one reference per line, up to 100 references and 50,000 characters at a time. Join wrapped lines before pasting. A DOI is the permanent identifier that usually begins with `10.` in a citation.

- **Exact article DOI.** The original article's DOI matches a database entry. The results show every notice recorded for that DOI, in date order. The notice itself often has a different DOI.
- **Possible title match.** For references without a DOI, the checker looks for a complete article title of at least four words inside the reference. It ignores case, accents, and punctuation. Compare the linked article with your citation. Two works can share a title.
- **No match or too little information.** Check the DOI, title, and line breaks. A supplied DOI takes precedence over the title. Abbreviated or misspelled titles can go undetected. An empty result cannot establish that a paper is unretracted.

Retraction Watch tracks retractions, corrections, expressions of concern, and reinstatements. Its coverage of the last three is less complete. The footer shows the date and revision of the snapshot used for your check. [Crossref’s description of the database](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/)

For recurring checks on BibTeX or CSL-JSON files, use [recite/retract](https://github.com/recite/retract). The two projects draw from the [same Retraction Watch CSV](https://gitlab.com/crossref/retraction-watch-data). Retract can also compare approximate titles, years, authors, and journals.

## Use the Data

[Download the same JSON index the checker reads](https://recite.github.io/retraction-check/notices.json). The `source` object identifies the GitLab commit, date, and checksum of the original CSV. Each row in `records` follows the field order in `columns`. A record identifies one notice. Group by the original article DOI to collect its notices.

To format a publisher notice in APA style, ask Crossref for its citation. For example:

```sh
curl -fsSL -H 'Accept: text/x-bibliography; style=apa' \
  https://api.crossref.org/works/10.1038/nature13598/transform
```

Crossref also supplies BibTeX, RIS, and other citation styles. [Crossref’s format reference](https://www.crossref.org/documentation/retrieve-metadata/content-negotiation/)

## Run or Deploy

Install Python 3.12 or newer, uv, curl, and make. From the checkout, run:

```sh
make preview
```

Open `http://127.0.0.1:8000/`. The build verifies the source file's SHA-256 checksum against GitLab, then generates the checker and this guide in `build/site/`. To reproduce an earlier edition, pass the full data commit from the footer to `uv run --locked python build_site.py --revision COMMIT`.

`make ci-docker` runs the checks in a standard Python container. Tests compare the published rows with the source file and exercise the checker in Chromium. For a fork, select **Settings → Pages → Source → GitHub Actions**. The Pages workflow tests pull requests, publishes passing builds from the default branch, and checks the live site. A Tuesday rebuild picks up new Retraction Watch records. You can also run the workflow manually. A failed build leaves the last successful deployment available. GitHub may pause scheduled workflows in inactive public repositories.

## Project History

Ken Cor, Gaurav Sood, and Khanh Tran built the original checker at the former re-cite.org domain. The code carries the [MIT License](https://opensource.org/license/mit). Contributors agree to the [Contributor Covenant](https://www.contributor-covenant.org/version/1/4/code-of-conduct/).
