r"""Extracts bibliographic metadata from PDFs and formats citations
according to Oamk's referencing guide (Harvard style, Finnish).

Usage:  python extract_metadata.py <folder>
        python extract_metadata.py .\sources

Writes <folder>/metadata.json. Already processed files are skipped,
so you can fix errors by hand in the JSON and they stay fixed.
After a manual fix, delete the "citation*" and "reference" fields of
that file and run again: they are rebuilt from your corrected data.
"""
import json
import sys
from datetime import date
from pathlib import Path

from pypdf import PdfReader

from ai import CHAT_MODEL, client

SCHEMA = {
    "type": "object",
    "properties": {
        "type": {"type": "string",
                 "enum": ["journal_article", "conference_paper", "preprint",
                          "thesis", "book", "report", "web"]},
        "title": {"type": "string"},
        "authors": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "surname": {"type": "string"},
                    "given_names": {"type": "string"},
                },
                "required": ["surname", "given_names"],
                "additionalProperties": False,
            },
        },
        "year": {"type": ["integer", "null"]},
        "publication": {"type": ["string", "null"],
                        "description": "Journal name, conference proceedings title, "
                                       "or university and degree programme for a thesis"},
        "thesis_type": {"type": ["string", "null"],
                        "description": "For theses only, in Finnish: 'Pro gradu -tutkielma', "
                                       "'Diplomityö', 'Väitöskirja', 'Opinnäytetyö' or "
                                       "'Kandidaatintutkielma'"},
        "volume": {"type": ["string", "null"]},
        "issue": {"type": ["string", "null"]},
        "pages": {"type": ["string", "null"], "description": "Page range, e.g. '1104-1123'"},
        "publisher": {"type": ["string", "null"]},
        "doi": {"type": ["string", "null"]},
        "url": {"type": ["string", "null"], "description": "e.g. arXiv or repository link"},
    },
    "required": ["type", "title", "authors", "year", "publication", "thesis_type",
                 "volume", "issue", "pages", "publisher", "doi", "url"],
    "additionalProperties": False,
}

INSTRUCTIONS = (
    "Extract the bibliographic information of the publication from the text. "
    "If a field cannot be found in the text, use null. Do not guess. "
    "A paper on arXiv that is not marked as published elsewhere is a preprint."
)

def first_pages_text(path, pages=2, max_chars=6000):
    reader = PdfReader(path)
    text = " ".join((p.extract_text() or "") for p in reader.pages[:pages])
    return " ".join(text.split())[:max_chars]

def broken(meta):
    texts = [meta["title"], meta["publication"] or "", meta["publisher"] or "", meta["pages"] or ""]
    texts += [a["surname"] + a["given_names"] for a in meta["authors"]]
    return any(ord(ch) < 32 for text in texts for ch in text)

def extract(path, attempts=3):
    text = first_pages_text(path)
    for attempt in range(attempts): 
        response = client.chat.completions.create(
            model=CHAT_MODEL,
            messages=[
                {"role": "system", "content": INSTRUCTIONS},
                {"role": "user", "content": first_pages_text(path)},
            ],
            response_format={"type": "json_schema",
                            "json_schema": {"name": "metadata", "schema": SCHEMA, "strict": True}},                      
        )
        meta = json.loads(response.choices[0].message.content)
        if not broken(meta):
            return meta
        print(f"  retry {path.name}: broken characters in model output")
    print(f"  WARNING {path.name}: still broken, fix it by hand in metadata.json")
    return meta
#---- Oamk Format ----"

def year_text(meta):
    return str(meta["year"]) if meta["year"] else "s.a."

def join_names(names):
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " & " + names[-1]

def in_text_citations(meta):
    surnames = [a["surname"] for a in meta["authors"]]
    year = year_text(meta)

    if not surnames:
        lead = meta["title"]
        return f"{lead} {year}", f"{lead} {year}"
    if len(surnames) <= 2:
        text = f"{join_names(surnames)} {year}"
        return text, text
    later = f"{surnames[0]} ym. {year}"
    if len(surnames) <= 5:
        return f"{join_names(surnames)} {year}", later
    return later, later

def initials(given_names):
    parts = []
    for word in given_names.split():
        parts.append("-".join(p[0] + "." for p in word.split("-") if p))
    return " ".join(parts)


def reference_entry(meta, accessed):
    """Builds a reference list entry in Oamk's Harvard format."""
    authors = [f"{a['surname']}, {initials(a['given_names'])}".strip(", ")
               for a in meta["authors"]]
    lead = join_names(authors) if authors else meta["title"]
    year = year_text(meta)
    parts = [f"{lead} {year}" + ("" if year.endswith(".") else ".")]
    if authors:
        parts.append(f"{meta['title']}.")

    kind = meta["type"]
    pages = meta["pages"].replace("-", "–") if meta["pages"] else None

    if kind == "journal_article":
        details = [meta["publication"], meta["volume"], meta["issue"],
                   f"s. {pages}" if pages else None]
        parts.append(", ".join(d for d in details if d) + ".")
    elif kind == "conference_paper":
        # Not covered by Oamk's page; follows the edited-collection pattern
        chapter = f"Teoksessa {meta['publication']}" if meta["publication"] else "Teoksessa"
        parts.append(chapter + (f", s. {pages}." if pages else "."))
        if meta["publisher"]:
            parts.append(f"{meta['publisher']}.")
    elif kind == "thesis":
        if meta["thesis_type"]:
            parts.append(f"{meta['thesis_type']}.")
        if meta["publication"]:
            parts.append(f"{meta['publication']}.")
    elif kind == "preprint":
        parts.append(f"{meta['publication'] or 'arXiv'}.")
    else:  # book, report, web
        for field in ("publication", "publisher"):
            if meta[field]:
                parts.append(f"{meta[field]}.")

    link = f"https://doi.org/{meta['doi']}" if meta["doi"] else meta["url"]
    if link:
        parts.append(f"Luettavissa: {link}.")
        parts.append(f"Luettu: {accessed}.")
    return " ".join(parts)


def add_formatting(meta, accessed):
    first, later = in_text_citations(meta)
    meta["citation_first"] = first
    meta["citation"] = later
    meta["reference"] = reference_entry(meta, accessed)
    return meta


# ---------- main ----------

def main(folder):
    folder = Path(folder)
    out = folder / "metadata.json"
    data = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    today = date.today()
    accessed = f"{today.day}.{today.month}.{today.year}"

    for pdf in sorted(folder.glob("*.pdf")):
        if pdf.name in data:
            meta = data[pdf.name]
            if "reference" not in meta:  # fixed by hand -> rebuild formatting only
                add_formatting(meta, meta.get("accessed", accessed))
                print(f"  fmt   {pdf.name}")
            else:
                print(f"  skip  {pdf.name}")
            continue
        meta = extract(pdf)
        meta["accessed"] = accessed
        data[pdf.name] = add_formatting(meta, accessed)
        print(f"  ok    {pdf.name}  ->  ({meta['citation']})")
        # Save after every file so a crash does not lose earlier results
        out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(data)} sources in {out}")
    print("\nLähdeluettelo:\n")
    for meta in sorted(data.values(), key=lambda m: m["reference"]):
        print(meta["reference"] + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])