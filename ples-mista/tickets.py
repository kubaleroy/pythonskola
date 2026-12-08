"""Who has how many seated tickets, read from the class's Excel workbook.

The workbook (listky_4L.xlsx on SharePoint) has three sheets:

    Data      the class list: "Celé jméno" and the totals per person
    Formulář  entries typed straight into the sheet: Jméno | Stání | Sezení
    Form1     answers from Microsoft Forms: ... | Completion time | ... | Jméno | ... | Lístky na sezení

Only the last entry of each name counts, and an answer from Forms wins over the
sheet (that's what the workbook itself says). The totals in "Data" are Excel
formulas that may not be recalculated when Forms adds a row, so they're
worked out here from the entries instead.

Standard library only. `load(source)` takes a SharePoint share link ("anyone with
the link"), an https link straight to an .xlsx file, or a local .xlsx path.
"""

import http.cookiejar
import io
import os
import re
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET

MAX_DOWNLOAD = 5 * 1024 * 1024    # the real file is ~20 kB
MAX_XML = 20 * 1024 * 1024        # per sheet, after unzipping
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def norm(name):
    """How names are compared: spaces and capital letters don't matter."""
    return " ".join(str(name or "").split()).casefold()


# ---------- getting the file ----------

def _read_limited(response):
    data = response.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise ValueError("the ticket file is too big")
    return data


def download(url, timeout=20):
    """Bytes of the workbook behind a SharePoint share link (or a direct .xlsx link)."""
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", "Mozilla/5.0 (ples-mista ticket sync)")]
    with opener.open(url, timeout=timeout) as r:
        final = urllib.parse.urlparse(r.geturl())
        data = _read_limited(r)
    if data[:2] == b"PK":  # already the file itself
        return data
    # A share link sets a guest cookie and lands on the Excel web page
    # (.../_layouts/15/Doc.aspx?sourcedoc={id}); the file is at download.aspx?UniqueId=id.
    if final.netloc != urllib.parse.urlparse(url).netloc:
        raise ValueError(f"the share link led to another site ({final.netloc})")
    doc = urllib.parse.parse_qs(final.query).get("sourcedoc", [""])[0].strip("{}")
    base = re.match(r"(.*/_layouts/15/)", final.path)
    if not base or not re.fullmatch(r"[0-9a-fA-F-]{36}", doc):
        raise ValueError("the share link didn't open an Excel file (is it shared with 'anyone with the link'?)")
    file_url = f"{final.scheme}://{final.netloc}{base.group(1)}download.aspx?UniqueId={doc}"
    with opener.open(file_url, timeout=timeout) as r:
        data = _read_limited(r)
    if data[:2] != b"PK":
        raise ValueError("SharePoint didn't send the Excel file")
    return data


# ---------- reading the workbook ----------

def _col(ref):
    return re.match(r"[A-Z]+", ref).group(0)


def read_sheets(data):
    """{sheet name: [(row number, {column letter: text})]} for every sheet."""
    z = zipfile.ZipFile(io.BytesIO(data))

    def xml(name):
        info = z.getinfo(name)
        if info.file_size > MAX_XML:
            raise ValueError(f"{name} is too big")
        return ET.fromstring(z.read(name))

    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        shared = ["".join(t.text or "" for t in si.iter(NS + "t")) for si in xml("xl/sharedStrings.xml").findall(NS + "si")]
    targets = {r.get("Id"): r.get("Target") for r in xml("xl/_rels/workbook.xml.rels")}
    sheets = {}
    for s in xml("xl/workbook.xml").find(NS + "sheets"):
        target = targets[s.get(REL_NS + "id")].lstrip("/")
        path = target if target.startswith("xl/") else "xl/" + target
        rows = []
        for row in xml(path).iter(NS + "row"):
            cells = {}
            for c in row.findall(NS + "c"):
                v, kind = c.find(NS + "v"), c.get("t")
                if kind == "inlineStr":
                    text = "".join(t.text or "" for t in c.iter(NS + "t"))
                elif v is None:
                    continue
                elif kind == "s":
                    text = shared[int(v.text)]
                else:
                    text = v.text or ""
                if text.strip():
                    cells[_col(c.get("r"))] = text.strip()
            rows.append((int(row.get("r")), cells))
        sheets[s.get("name")] = rows
    return sheets


def _number(text):
    try:
        return max(0, int(float(text)))
    except (TypeError, ValueError):
        return 0


def _table(rows, *wanted):
    """Finds the header row that has all `wanted` titles; yields {title: text} for rows below it."""
    for i, (_, cells) in enumerate(rows[:20]):
        titles = {norm(v): k for k, v in cells.items()}
        if all(norm(w) in titles for w in wanted):
            cols = {w: titles[norm(w)] for w in wanted}
            for _, below in rows[i + 1:]:
                yield {w: below.get(c, "") for w, c in cols.items()}
            return


def seated_tickets(data):
    """{name as written: number of seated tickets} from the workbook bytes."""
    sheets = read_sheets(data)
    names, roster_total = {}, {}
    manual, forms = {}, {}  # norm name -> seats, last entry wins
    for rows in sheets.values():
        for r in _table(rows, "Celé jméno", "Sezení"):
            if r["Celé jméno"] and norm(r["Celé jméno"]) != "celkem":
                names.setdefault(norm(r["Celé jméno"]), " ".join(r["Celé jméno"].split()))
                roster_total[norm(r["Celé jméno"])] = _number(r["Sezení"])
        entries = sorted((r for r in _table(rows, "Lístky na sezení", "Jméno", "Completion time") if r["Jméno"]),
                         key=lambda r: float(r["Completion time"] or 0))
        for r in entries:
            names.setdefault(norm(r["Jméno"]), " ".join(r["Jméno"].split()))
            forms[norm(r["Jméno"])] = _number(r["Lístky na sezení"])
        if not any(norm(v) == "celé jméno" for _, cells in rows[:20] for v in cells.values()):
            for r in _table(rows, "Jméno", "Stání", "Sezení"):
                if r["Jméno"] and (r["Stání"] or r["Sezení"]):
                    names.setdefault(norm(r["Jméno"]), " ".join(r["Jméno"].split()))
                    manual[norm(r["Jméno"])] = _number(r["Sezení"])
    if not names:
        raise ValueError("no names found in the workbook")
    if not forms and not manual:  # no entry sheets: use the totals as they are
        return {names[k]: roster_total.get(k, 0) for k in names}
    return {names[k]: forms.get(k, manual.get(k, 0)) for k in names}


def load(source):
    """Seated tickets per name from a share link, an .xlsx link or a local .xlsx file."""
    if os.path.exists(source):
        with open(source, "rb") as f:
            return seated_tickets(f.read())
    if not source.startswith("https://"):
        raise ValueError("the ticket source must be an https:// link or an existing file")
    return seated_tickets(download(source))
