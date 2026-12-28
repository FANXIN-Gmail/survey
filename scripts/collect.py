"""Collect public note fields from Survey's local conference archives."""

from pathlib import Path
import re
import subprocess
import unicodedata


TOPICS = {
    "Speculative Decoding": "speculative-decoding",
    "Interpretability": "interpretability",
    "Safety": "safety",
    "Award Papers": "awards",
}
SPAN = re.compile(r"</?span\b[^>]*>", re.I)
RED = re.compile(r'<span\b[^>]*color:\s*(?:#b22222|#f00|#ff0000|red)\b', re.I)
LINK = re.compile(r"\[([^\n]*?)\]\((<[^>\n]+>|[^)\n]+)\)")
# Prefer the proceedings entry over the local PDF, download and presentation links.
PAPER = re.compile(
    r"https://(?:ojs\.aaai\.org/index\.php/AAAI/article/view/|"
    r"proceedings\.mlr\.press/|proceedings\.iclr\.cc/paper_files/paper/\d+/hash/|"
    r"aclanthology\.org/)[^)\s>]+"
)


_STYLE_TAG = re.compile(r"</?(?:strong|b|em|i|u|s|del|mark|span|font)\b[^>]*>", re.I)
_EMPHASIS = re.compile(
    r"(\*{2,3}|~~)(.+?)\1(?!\*)"
    r"|(?<!\*)\*(?=\S)([^*]+?)(?<!\s)\*(?!\*)"
    r"|(?<![A-Za-z0-9_])(_{1,3})(?=\S)(.+?)(?<!\s)\4(?![A-Za-z0-9_])", re.S
)
_LITERAL = re.compile(r"`[^`\n]+`|\$[^$\n]+\$|https?://[^\s<>*，。；！？（）]+|\x00")
_INITIAL = re.compile(r"(?<![A-Za-z0-9_])(?<![A-Za-z]['’])[a-z]")


def normalize_note(text):
    """Format prose only. Keep internal capitals, identifiers and literal spans intact."""
    text = _STYLE_TAG.sub("", text)
    # A single emphasis span can contain an equation or code as well as prose.
    literals = iter(_LITERAL.findall(text))
    text = _LITERAL.sub("\x00", text)
    while _EMPHASIS.search(text):
        text = _EMPHASIS.sub(lambda m: m[2] or m[3] or m[5], text)
    text = _INITIAL.sub(lambda m: m[0].upper(), text)
    return re.sub("\x00", lambda _: next(literals), text)


def _record(title, tag, note, url, status="reviewed", highlight=False):
    return dict(title=title, tag=tag, note=normalize_note(note), url=url, status=status, highlight=highlight)


def _plain(text):
    return LINK.sub(r"\1", SPAN.sub("", text)).replace("**", "").strip()


def _paper_urls(text):
    """Tables supply official links only. Screening summaries stay local."""
    urls = {}
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        link = PAPER.search(line)
        if not link:
            continue
        url = link.group()
        first = line.strip("| ").split("|", 1)[0]
        title = _plain(first.split(" · [本地 PDF]")[0])
        urls[title] = url
    return urls


def _readme(path):
    text = path.read_text(encoding="utf-8")
    urls = _paper_urls(text)
    section = re.search(r"^## 论文笔记[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    notes = []
    if section:
        for block in re.split(r"^### +", section[1], flags=re.M)[1:]:
            heading, _, body = block.partition("\n")
            title = _plain(heading)
            link = PAPER.search(body)
            url = link.group() if link else urls.get(title, "")
            tag, lines = "", []
            for line in SPAN.sub("", body).splitlines():
                if line.startswith(("标签：", "标签:")):
                    tag = _plain(line[3:])
                elif not line.startswith(("[本地 PDF]", "[论文页]", "来源：")):
                    lines.append(LINK.sub(r"\1", line).rstrip())
            note = "\n".join(lines).strip()
            status = "abstract" if title.startswith("AdaPLD:") and "官方摘要补写" in text else "reviewed"
            notes.append(_record(title, tag, note, url, status, bool(RED.search(heading))))
    return notes


def _acl_pdf(folder):
    """The legacy ACL notebook has no README. Keep its order and paragraph breaks."""
    pdf = folder / "Speculative Decoding Notes.pdf"
    if not pdf.is_file():
        pdf = folder / "Notes" / pdf.name
    text = subprocess.check_output(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], encoding="utf-8"
    )
    # The English/Chinese pairs in the ACL 2026 corpus follow Anthology IDs.
    # Only the verified edition and exact title matches may supply a link.
    corpus = folder.parent / "ACL2026.txt"
    urls = {}
    if folder.parent.name == "ACL 2026" and corpus.is_file():
        titles = corpus.read_text(encoding="utf-8").splitlines()[::2]
        urls = {t: f"https://aclanthology.org/2026.acl-long.{i}/"
                for i, t in enumerate(titles, 1)}
    notes = []
    for page in text.split("\f"):
        page = re.sub(r"^ACL \d{4} · 推测解码论文笔记.*", "", page).strip()
        for block in re.split(r"\n{3,}", page):
            if not block:
                continue
            heading, detail = block.split("\n标签：", 1)
            title = " ".join(heading.splitlines())
            tag, note = detail.split("\n", 1)
            note = re.sub(r"(?<!\n)\n(?!\n)", "", note.strip())
            notes.append(_record(title, tag.strip(), note, urls.get(title, "")))
    return notes


def _title_key(title):
    # Older filenames omit the colon or replace it with a spaced dash.
    text = unicodedata.normalize("NFKC", title).casefold().replace("‐", "-")
    return " ".join(text.replace(":", " ").replace(" - ", " ").split())


def collect(root: Path) -> dict:
    """Publish notes only for papers archived in the same topic's Reviewed Papers."""
    root = root.resolve()
    result = {}
    for venue in sorted(root.iterdir()):
        match = re.fullmatch(r"([A-Za-z0-9-]+) (\d{4})", venue.name)
        if not match or not venue.is_dir():
            continue
        conference, year = match.groups()
        for name, slug in TOPICS.items():
            folder = venue / name
            archive = folder / "Reviewed Papers"
            if not archive.is_dir() or archive.resolve() != archive:
                continue
            reviewed = {_title_key(p.stem) for p in archive.glob("*.pdf")
                        if p.is_file() and not p.is_symlink()}
            if not reviewed:
                continue
            readme = folder / "README.md"
            if readme.is_file():
                rows = _readme(readme)
            elif conference == "ACL" and slug == "speculative-decoding" and folder.is_dir():
                rows = _acl_pdf(folder)
            else:
                continue
            rows = [row for row in rows if _title_key(row["title"]) in reviewed]
            seen = set()
            for row in rows:
                if slug != "speculative-decoding":
                    row.pop("tag", None)
                title = _title_key(row["title"])
                if not title or title in seen or not row["note"]:
                    raise ValueError(f"Duplicate or incomplete note in {folder}: {title}")
                seen.add(title)
            if rows:
                result[f"{year}/{conference.lower()}/{slug}"] = rows
    return result
