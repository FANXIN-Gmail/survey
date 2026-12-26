"""Collect public note fields from Survey's local conference archives."""

from pathlib import Path
import re
import subprocess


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


def _record(title, tag, note, url, status="reviewed", highlight=False):
    return dict(title=title, tag=tag, note=note, url=url, status=status, highlight=highlight)


def _plain(text):
    return LINK.sub(r"\1", SPAN.sub("", text)).replace("**", "").strip()


def _tables(text):
    """Return title to proceedings mappings plus explicitly indexed reading lists."""
    urls, pending = {}, []
    group = ""
    for line in text.splitlines():
        if line.startswith("## "):
            group = line[3:].split(" · ")[0].strip()
        if not line.startswith("|"):
            continue
        link = PAPER.search(line)
        if not link:
            continue
        url = link.group()
        cells = [s.strip() for s in line.strip("| ").split("|")]
        if cells[0].isdigit() and group in {"直接相关", "安全应用", "相邻研究"}:
            # ACL Safety is a screening list, not a personal notebook.
            pending.append(_record(_plain(cells[2]), group, "", url, "pending"))
            continue
        title = _plain(cells[0].split(" · [本地 PDF]")[0])
        urls[title] = url
        if len(cells) == 4 and cells[0].startswith("[") and "proceedings.mlr.press" in cells[0]:
            # ICML speculative decoding has a tag and a screening rationale.
            pending.append(_record(title, _plain(cells[1]), cells[3], url, "pending"))
    return urls, pending


def _readme(path):
    text = path.read_text(encoding="utf-8")
    urls, pending = _tables(text)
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
            notes.append(_record(title, tag, note, url, status, bool(RED.search(block))))
    reviewed = {row["title"] for row in notes}
    return notes + [row for row in pending if row["title"] not in reviewed]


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


def collect(root: Path) -> dict:
    """Return year/conference/topic keys with ordered notes and pending entries."""
    result = {}
    for venue in sorted(root.iterdir()):
        match = re.fullmatch(r"([A-Za-z0-9-]+) (\d{4})", venue.name)
        if not match or not venue.is_dir():
            continue
        conference, year = match.groups()
        for name, slug in TOPICS.items():
            folder = venue / name
            readme = folder / "README.md"
            if readme.is_file():
                rows = _readme(readme)
            elif conference == "ACL" and slug == "speculative-decoding" and folder.is_dir():
                rows = _acl_pdf(folder)
            else:
                continue
            seen = set()
            for row in rows:
                title = row["title"]
                if not title or title in seen or (not row["note"] and row["status"] != "pending"):
                    raise ValueError(f"Duplicate or incomplete note in {folder}: {title}")
                seen.add(title)
            if rows:
                result[f"{year}/{conference.lower()}/{slug}"] = rows
    return result
