"""Export only public note fields. Build plain HTML pages with stable relative URLs."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from html.parser import HTMLParser

HERE = Path(__file__).resolve().parents[1]
DOCS = HERE / 'docs'
STYLE_VERSION = hashlib.sha256((DOCS / 'style.css').read_bytes()).hexdigest()[:12]
DATA = HERE / 'notes.json'
TOPICS = {'speculative-decoding': '推测解码', 'interpretability': '可解释性',
          'safety': '安全', 'awards': '获奖论文'}
COLORS = {'aaai':'#d5a128', 'acl':'#247cba', 'emnlp':'#825eac',
          'iclr':'#168b7c', 'icml':'#d77545'}
SITE = 'https://fanxin-gmail.github.io/survey/'
REPO = 'https://github.com/FANXIN-Gmail/survey'
ESC = html.escape
ICONS = {
    'arrow':'M5 12h14m-6-6 6 6-6 6',
    'external':'M6 18 18 6M7 6h11v11',
    'pdf':'M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 17h6',
    'search':'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0ZM15.5 15.5 21 21',
    'speculative-decoding':'m3 6 6 6-6 6m8-12 6 6-6 6m10-12v12',
    'interpretability':'M2 12Q12-4 22 12 12 28 2 12Zm13.3 0a3.3 3.3 0 1 1-6.6 0 3.3 3.3 0 1 1 6.6 0',
    'safety':'M12 2q4 3 9 4c0 9-3 13-9 16C6 19 3 15 3 6q5-1 9-4Zm-4 10 3 3 5-6',
    'awards':'M19 9a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-12 5L5 22l7-4 7 4-2-8'
}


def icon(key):
    return (f'<svg class="icon {key}" aria-hidden="true" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" '
            f'stroke-linecap="round"><path d="{ICONS[key]}"/></svg>')


def checked(data):
    for key, rows in data.items():
        if not re.fullmatch(r'\d{4}/[a-z0-9-]+/[a-z-]+', key) or key.split('/')[-1] not in TOPICS:
            raise ValueError(key)
        if not rows or len({r['title'] for r in rows}) != len(rows):
            raise ValueError('Missing or duplicate title in ' + key)
        for row in rows:
            if set(row) != {'status','note','title','tag','url','highlight'}:
                raise ValueError('Unexpected field in '+key)
            if row['status'] not in {'abstract','reviewed','pending'} or not row['title'].strip():
                raise ValueError(key)
            if row['status']!='pending' and not row['note'].strip():
                raise ValueError('Empty note in '+key)
            u=urlsplit(row['url'])
            if row['url'] and (u.scheme!='https' or u.netloc not in {
                    'aclanthology.org','proceedings.mlr.press','proceedings.iclr.cc','ojs.aaai.org'}):
                raise ValueError('Unexpected paper URL in '+key)
    raw=unquote(json.dumps(data,ensure_ascii=False))
    if re.search(r'file:/{1,3}|/Users/|/home/|/private/|\.\./|@[^ ]+\.(com|jp)\b|Reviewed Papers/',raw,re.I):
        raise ValueError('Private/local reference in exported data')
    if not data:
        raise ValueError('No public data')


def page(name, key, content, crumbs=''):
    root='../'*len(key.split('/')) if key else './'
    canonical=SITE+(key+'/' if key else '')
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{ESC(name)}</title>
<link rel="canonical" href="{canonical}">
<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{root}style.css?v={STYLE_VERSION}">
<script defer src="{root}site.js"></script>
</head>
<body>
<main class="wrap {'reader' if key else 'home'}">
<header><nav aria-label="所在位置"><a class="brand" href="{root}"><img width="26" height="26" alt="" src="{root}favicon.svg">Survey</a>{crumbs}</nav>
<div class="elsewhere"><a href="https://fanxin-gmail.github.io/conference/">会议统计{icon('external')}</a><a href="{REPO}">GitHub{icon('external')}</a></div></header>
{content}
</main>
</body>
</html>
'''


def count(rows):
    return sum(r['status']!='pending' for r in rows)


def color(conf):
    return COLORS.get(conf,'#63778a')


def conference(conf):
    return f'<span class="conf" style="--c:{color(conf)}"><i></i>{conf.upper()}</span>'


def index(year, venues):
    chapters=[]
    annual=[]
    for conf, topics in venues.items():
        links=[]
        for topic, name in TOPICS.items():
            if topic not in topics:
                continue
            rows=topics[topic]
            n=count(rows)
            desc=f'{n} 篇' if n else '清单'
            links.append(f'<li><a href="{year}/{conf}/{topic}/" data-topic="{topic}" '
                         f'aria-label="{conf.upper()} {year} {name} {desc}"><span>{name}</span>'
                         f'<small class="{"catalog" if not n else ""}">{desc}</small>{icon("arrow")}</a></li>')
        chapters.append(f'<section class="branch" style="--c:{color(conf)}"><h3>{conference(conf)}</h3>'
                        f'<ul>{"".join(links)}</ul></section>')
    for topic,name in TOPICS.items():
        counts=[count(topics.get(topic,[])) for topics in venues.values()]
        if sum(counts):
            annual.append(f'<a class="annual" data-topic="{topic}" href="{year}/{topic}/">'
                          f'{icon(topic)}<span><strong>{name}</strong>'
                          f'<small>{sum(n>0 for n in counts)} 个会议 · {sum(counts)} 篇笔记</small></span>{icon("arrow")}</a>')
    return f'''<section class="year" id="y{year}" aria-labelledby="year-{year}">
<div class="panel">
<div class="heading"><h2>会议论文笔记</h2><span>{len(venues)} 个会议 · {sum(count(r) for t in venues.values() for r in t.values())} 篇笔记</span></div>
<h1 class="root" id="year-{year}">{year}</h1>
<div class="tree" style="--n:{len(venues)}">{"".join(chapters)}</div>
</div>
<div class="panel summaries"><div class="heading"><h2>{year} 年度专题汇总</h2></div>
<div class="annual-grid">{"".join(annual)}</div></div>
</section>'''


def richtext(text):
    parts=[]
    for block in re.split(r'\n\s*\n',text.strip()):
        if block:
            safe=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',ESC(block),flags=re.S)
            parts.append('<p>'+safe.replace('\n','<br>')+'</p>')
    return ''.join(parts)


def entry(row, pos, venue, aggregate):
    title=ESC(row['title'])
    if row['url']:
        head,space,tail=title.rpartition(' ')
        title=(f'<a href="{ESC(row["url"])}" target="_blank" rel="noopener">{head}{space}'
               f'<span class="tail">{tail}{icon("external")}</span></a>')
    ident='paper-'+hashlib.sha256((venue+row['title']).encode()).hexdigest()[:12]
    tags=[]
    if aggregate:
        tags.append(f'<span class="origin" style="--c:{color(venue)}"><i></i>{venue.upper()}</span>')
    if row['tag']:
        tags.append('<span class="tag">'+ESC(row['tag'])+'</span>')
    if row['status']=='abstract':
        tags.append('<span class="status">据摘要整理</span>')
    if row['status']=='pending' and row['note']:
        tags.append('<span class="status">清单概括 · 待整理</span>')
    meta='<div class="meta">'+''.join(tags)+'</div>' if tags else ''
    return (f'<article id="{ident}" class="{"marked" if row["highlight"] else ""}">'
            f'<a class="number" href="#{ident}" aria-label="第 {pos} 篇的固定链接">{pos:02}</a>'
            f'<div><h2 lang="en">{title}</h2>{meta}{richtext(row["note"])}</div></article>')


def notebook(key, groups, has_pdf, overview=False, catalogs=()):
    year,topic=key.split('/')[0],key.split('/')[-1]
    title=TOPICS[topic]
    source='年度专题汇总' if overview else next(iter(groups)).upper()
    root='../../' if overview else '../../../'
    crumbs=f'<span>/</span><a href="{root}#y{year}">{year}</a><span>/</span><span>{source}</span>'
    n=sum(count(r) for r in groups.values())
    pending=sum(map(len,groups.values()))-n
    total=(f'{n} 篇笔记' if n else '') + (' · ' if n and pending else '') + (f'论文清单 {pending} 篇' if pending else '')
    extra=''
    if catalogs:
        links=''.join(f'<a href="../{v}/{topic}/">{v.upper()} 论文清单{icon("arrow")}</a>' for v in catalogs)
        extra=f'<div class="also">尚无笔记{links}</div>'
    pdf=(f'<a class="open-pdf" href="notes.pdf" target="_blank" rel="noopener">{icon("pdf")}笔记 PDF{icon("external")}</a>'
         if has_pdf else '')
    items=[]
    for venue,rows in groups.items():
        for row in rows:
            items.append(entry(row,len(items)+1,venue,overview))
    subtitle='论文清单' if not n else '论文笔记'
    note=' · 暂无笔记' if not n else ''
    content=f'''<section class="panel notes">
<div class="note-heading"><div><h1>{title}</h1><div class="details">{total}{note}</div></div>{pdf}</div>
<div class="tools"><label class="search">{icon("search")}<input type="search" aria-label="检索当前专题" placeholder="搜索题名、标签或笔记"></label>
<span role="status" aria-live="polite" id="matches"></span></div>
<div class="entries">{"".join(items)}</div>
{extra}
</section>'''
    return page(f'{title} · {source} {year} {subtitle}',key,content,crumbs)


def render(data,pdfs):
    years={}
    for key,rows in sorted(data.items()):
        year,venue,topic=key.split('/')
        years.setdefault(year,{}).setdefault(venue,{})[topic]=rows
    pages={}
    for year,venues in years.items():
        for venue,topics in venues.items():
            for topic,rows in topics.items():
                key=f'{year}/{venue}/{topic}'
                pages[key+'/index.html']=notebook(key,{venue:rows},key in pdfs)
        for topic in TOPICS:
            groups={v:[r for r in t[topic] if r['status']!='pending']
                    for v,t in venues.items() if topic in t and count(t[topic])}
            if groups:
                key=f'{year}/{topic}'
                catalogs=[v for v,t in venues.items() if topic in t and not count(t[topic])]
                pages[key+'/index.html']=notebook(key,groups,False,True,catalogs)
    pages['index.html']=page('survey','', ''.join(index(y,years[y]) for y in sorted(years,reverse=True)))
    return pages


class LinkCheck(HTMLParser):
    def __init__(self, filename):
        super().__init__()
        self.path=(DOCS/filename).parent

    def handle_starttag(self, tag, attrs):
        for name,url in attrs:
            if name not in ('src','href') or url.startswith(('https://','#')):
                continue
            p=(self.path/urlsplit(url).path).resolve()
            if p.is_dir():
                p=p/'index.html'
            if DOCS not in p.parents or not p.is_file():
                raise ValueError(f'Broken link in {self.path}: {url}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--sync',action='store_true', help='read local Survey records and notebooks')
    mode.add_argument('--check',action='store_true',help='check generated files without writing')
    args=parser.parse_args()
    if args.sync:
        from collect import collect
        from notebooks import notebooks
        data=collect(HERE.parent)
        checked(data)
        pdfs=notebooks(HERE.parent,data)
    else:
        data=json.loads(DATA.read_text(encoding='utf-8'))
        checked(data)
        pdfs={p.parent.relative_to(DOCS).as_posix():p.read_bytes() for p in DOCS.rglob('notes.pdf')}
    if set(pdfs)-set(data):
        raise ValueError('Orphaned PDF')
    pages=render(data,pdfs)
    expected={p:text.encode() for p,text in pages.items()}
    expected.update({k+'/notes.pdf':blob for k,blob in pdfs.items()})
    assets={'.nojekyll','favicon.svg','style.css','site.js'}
    existing={p.relative_to(DOCS).as_posix() for p in DOCS.rglob('*') if p.is_file() and p.name!='.DS_Store'}
    extra=existing-set(expected)-assets
    if extra:
        raise ValueError(f'Unexpected or obsolete published files. Inspect before removing: {sorted(extra)}')
    if args.sync:
        DATA.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for path,content in expected.items():
        dest=DOCS/path
        if args.check:
            if dest.read_bytes()!=content:
                raise ValueError('Regenerate '+path)
        else:
            dest.parent.mkdir(exist_ok=True,parents=True)
            dest.write_bytes(content)
    for filename,text in pages.items():
        LinkCheck(filename).feed(text)
    print(f'{len(data)} conference topics, {sum(map(count,data.values()))} notes, '
          f'{len(pages)} HTML pages, {len(pdfs)} notebooks')


if __name__=='__main__':
    main()
