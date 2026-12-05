"""HTML for one issue of The Data Post. Every feed string is untrusted: escape it, allow only http(s) links."""

from __future__ import annotations

import hashlib
import html
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from urllib.parse import urlsplit

from .core import Item, md_to_html

CSS = """
:root{color-scheme:light;--bg:#f7f5f0;--fg:#171a21;--mut:#5b6270;--card:#fff;--ln:#e3dfd5;--ac:#0e6b55;--acfg:#fff;
--hl:#fff8e7;--hlln:#efe2bf;--sh:0 1px 2px rgba(20,20,30,.04),0 6px 18px rgba(20,20,30,.06)}
:root[data-theme=dark]{color-scheme:dark;--bg:#101318;--fg:#ebe9e4;--mut:#a3aab5;--card:#191e26;--ln:#2a313c;--ac:#5fd0b0;
--acfg:#05271d;--hl:#1d1a12;--hlln:#3a3220;--sh:none}
@media(prefers-color-scheme:dark){:root[data-theme=auto]{color-scheme:dark;--bg:#101318;--fg:#ebe9e4;--mut:#a3aab5;
--card:#191e26;--ln:#2a313c;--ac:#5fd0b0;--acfg:#05271d;--hl:#1d1a12;--hlln:#3a3220;--sh:none}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:15.5px/1.6 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:inherit}main{max-width:1100px;margin:auto;padding:28px 20px 40px}
.serif{font-family:"Iowan Old Style",Charter,"Palatino Linotype",Georgia,serif}
.mast{border-top:4px solid var(--fg);border-bottom:1px solid var(--fg);padding:14px 0 16px;margin-bottom:22px;
display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:10px 24px}
.kick{font-size:12.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.mast h1{margin:2px 0 0;font-size:clamp(38px,6.5vw,66px);line-height:1;letter-spacing:-.02em;font-weight:700}
.mast .sub{margin:6px 0 0;color:var(--mut)}.mast .side{text-align:right;font-size:13px;color:var(--mut)}
.pill{display:inline-block;border:1px solid var(--ln);border-radius:99px;padding:2px 10px;font-size:12px;font-weight:600;
background:var(--card);color:var(--mut)}
.hero{background:var(--hl);border:1px solid var(--hlln);border-radius:16px;padding:18px 24px 14px;margin-bottom:28px}
.hero>h2{margin:0 0 6px;font-size:22px}
.note{columns:2 380px;column-gap:40px}.note h3{break-after:avoid;margin:12px 0 4px;font-size:12.5px;letter-spacing:.07em;
text-transform:uppercase;color:var(--ac)}.note ul{margin:0 0 6px;padding-left:18px}.note li{margin:0 0 7px;break-inside:avoid}
.note p{margin:0 0 8px}.note code{font:.9em ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--card);border:1px solid var(--hlln);border-radius:4px;padding:0 4px}.note a,.tl a{color:var(--ac);text-underline-offset:2px}
ol.tl{margin:0;padding-left:22px;columns:2 380px;column-gap:40px}ol.tl li{margin:0 0 8px;break-inside:avoid}
ol.tl small{color:var(--mut)}
h2.sec{display:flex;align-items:baseline;gap:10px;margin:34px 0 2px;font-size:24px}
h2.sec .n{font:600 12px ui-sans-serif,system-ui,sans-serif;background:var(--ln);border-radius:99px;padding:2px 9px;color:var(--mut)}
.blurb{margin:0 0 14px;color:var(--mut);font-size:14px}
.bar{position:sticky;top:0;z-index:5;margin:0 -20px;padding:10px 20px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;
background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);
border-bottom:1px solid var(--ln)}
.bar input[type=search]{flex:1 1 220px;min-width:0;padding:8px 12px;border:1px solid var(--ln);border-radius:10px;
background:var(--card);color:var(--fg);font:inherit;font-size:14px}
.chips{display:flex;flex-wrap:wrap;gap:6px;flex:1 1 100%;order:3}
.chip,.tb{border:1px solid var(--ln);background:var(--card);color:var(--fg);border-radius:99px;padding:4px 11px;font:inherit;
font-size:13px;cursor:pointer;line-height:1.3}
.chip i{font-style:normal;color:var(--mut);margin-left:5px;font-size:12px}
.chip[aria-pressed=true]{background:var(--ac);border-color:var(--ac);color:var(--acfg)}.chip[aria-pressed=true] i{color:inherit;opacity:.8}
.tb[aria-pressed=true]{border-color:var(--ac);color:var(--ac)}
:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.top{display:grid;gap:14px;grid-template-columns:repeat(3,minmax(0,1fr))}
.top .feat{grid-column:span 2}.top .feat h3{font-size:clamp(22px,2.6vw,30px);line-height:1.2}
.top .feat p{font-size:15.5px;-webkit-line-clamp:8}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}
.card{background:var(--card);border:1px solid var(--ln);border-radius:14px;padding:16px 18px;display:flex;flex-direction:column;
gap:8px;box-shadow:var(--sh);transition:transform .15s,border-color .15s}
.card:hover{border-color:var(--ac);transform:translateY(-1px)}
.card h3{margin:0;font-size:17px;line-height:1.3;font-weight:650}
.t{text-decoration:none}.t:hover{color:var(--ac);text-decoration:underline;text-underline-offset:3px}
.card p{margin:0;color:var(--mut);font-size:14px;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:4;overflow:hidden}
.src{display:flex;align-items:center;gap:7px;font-size:12.5px;color:var(--mut);min-width:0}
.src b{font-weight:600;color:var(--fg);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mono{flex:none;width:24px;height:24px;border-radius:7px;display:grid;place-items:center;font:700 12px ui-sans-serif,system-ui;
color:#fff;background:hsl(var(--h) 52% 38%)}
.foot{display:flex;align-items:flex-end;justify-content:space-between;gap:8px;margin-top:auto;padding-top:2px}
.tags{display:flex;flex-wrap:wrap;gap:4px}.tags span{font-size:11.5px;background:var(--bg);border:1px solid var(--ln);
border-radius:6px;padding:0 7px;color:var(--mut)}
button.r{flex:none;border:1px solid var(--ln);background:none;color:var(--mut);border-radius:8px;width:28px;height:28px;
cursor:pointer;font-size:14px}.read button.r{background:var(--ac);border-color:var(--ac);color:var(--acfg)}
.read{opacity:.5}.read:hover,.read:focus-within{opacity:.85}
ul.rels{list-style:none;margin:0;padding:0;background:var(--card);border:1px solid var(--ln);border-radius:14px;box-shadow:var(--sh)}
.rel{display:grid;grid-template-columns:auto minmax(0,1fr) auto auto;align-items:center;gap:6px 12px;padding:10px 14px;
border-top:1px solid var(--ln)}.rel:first-child{border-top:0}
.rel .t{font-weight:600}.rel .m{display:block;font-size:12.5px;color:var(--mut)}
.ver{font:600 12px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--bg);border:1px solid var(--ln);border-radius:6px;
padding:1px 7px;white-space:nowrap}
.dense .grid,.dense .top{grid-template-columns:1fr;gap:0;background:var(--card);border:1px solid var(--ln);border-radius:14px;overflow:hidden}
.dense .card{border:0;border-top:1px solid var(--ln);border-radius:0;box-shadow:none;padding:10px 14px;flex-direction:row;
align-items:center;flex-wrap:wrap;gap:4px 12px;transform:none}.dense .card:first-child{border-top:0}
.dense .card p,.dense .tags{display:none}.dense .card h3,.dense .top .feat h3{font-size:15px;flex:1 1 300px;order:2}
.dense .src{order:1;flex:0 0 230px}.dense .foot{order:3;margin:0;padding:0}.dense .top .feat{grid-column:auto;grid-row:auto}
#empty{padding:30px;text-align:center;color:var(--mut)}
footer{margin-top:44px;color:var(--mut);font-size:13px;border-top:1px solid var(--ln);padding-top:14px;display:grid;gap:6px}
footer nav{display:flex;flex-wrap:wrap;gap:14px}footer a{color:var(--ac)}kbd{font:11px ui-monospace,monospace;border:1px solid var(--ln);
border-bottom-width:2px;border-radius:4px;padding:0 4px;background:var(--card)}
[hidden]{display:none!important}
@media(max-width:760px){.top{grid-template-columns:1fr}.top .feat{grid-column:auto;grid-row:auto}.mast .side{text-align:left}
.rel{grid-template-columns:auto minmax(0,1fr) auto}.rel .ver{display:none}.dense .src{flex-basis:100%}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
"""

HEAD_JS = (
    "try{document.documentElement.dataset.theme="
    "JSON.parse(localStorage.getItem('databrief')||'{}').theme||'auto'}catch(e){}"
)

JS = """
const K='databrief',$=s=>[...document.querySelectorAll(s)],root=document.documentElement;
let st={read:{},theme:'auto',dense:false};try{Object.assign(st,JSON.parse(localStorage.getItem(K)||'{}'))}catch(e){}
const save=()=>{try{localStorage.setItem(K,JSON.stringify(st))}catch(e){}};
const items=$('.item'),q=document.getElementById('q'),hr=document.getElementById('hr'),th=document.getElementById('th'),
dn=document.getElementById('dn'),active=new Set();
const LABEL={auto:'\\u25D0 Auto',light:'\\u2600 Light',dark:'\\u263E Dark'};
function look(){root.dataset.theme=st.theme;th.textContent=LABEL[st.theme]||LABEL.auto;root.classList.toggle('dense',!!st.dense);
 dn.setAttribute('aria-pressed',String(!!st.dense))}
function apply(){const s=q.value.trim().toLowerCase();items.forEach(c=>{const t=c.dataset.tags.split(' '),r=!!st.read[c.dataset.id];
 c.hidden=!((!active.size||t.some(x=>active.has(x)))&&(!s||c.dataset.text.includes(s))&&!(hr.checked&&r));c.classList.toggle('read',r)});
 $('section[data-sec]').forEach(sec=>{const n=sec.querySelectorAll('.item:not([hidden])').length;sec.hidden=!n;
 const b=sec.querySelector('.n');if(b)b.textContent=n});document.getElementById('empty').hidden=items.some(c=>!c.hidden)}
function mark(c,on){const id=c.dataset.id;(on===undefined?!st.read[id]:on)?st.read[id]=1:delete st.read[id];save();apply()}
$('.chip').forEach(b=>b.onclick=()=>{const t=b.dataset.tag,on=!active.has(t);on?active.add(t):active.delete(t);
 b.setAttribute('aria-pressed',String(on));apply()});
items.forEach(c=>{const a=c.querySelector('a.t');if(a)a.addEventListener('click',()=>mark(c,true));
 c.querySelector('button.r').onclick=()=>mark(c)});
th.onclick=()=>{st.theme={auto:'light',light:'dark',dark:'auto'}[st.theme]||'auto';save();look()};
dn.onclick=()=>{st.dense=!st.dense;save();look()};q.oninput=apply;hr.onchange=apply;
document.addEventListener('keydown',e=>{if(e.metaKey||e.ctrlKey||e.altKey)return;const el=document.activeElement,
 typing=/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName);if(e.key==='/'&&!typing){e.preventDefault();q.focus();return}
 if(typing){if(e.key==='Escape')q.blur();return}const vis=items.filter(c=>!c.hidden);if(!vis.length)return;
 let i=vis.indexOf(el.closest&&el.closest('.item'));
 if(e.key==='j'||e.key==='k'){e.preventDefault();i=e.key==='j'?Math.min(i+1,vis.length-1):Math.max(i-1,0);
  vis[i].focus();vis[i].scrollIntoView({block:'nearest'})}
 else if(i>=0&&(e.key==='o'||(e.key==='Enter'&&el===vis[i]))){const a=vis[i].querySelector('a.t');if(a){e.preventDefault();a.click()}}
 else if(i>=0&&e.key==='m')mark(vis[i])});
look();apply();
"""

SECTIONS = (
    ("release", "Releases", "New versions of the tools data teams run every day."),
    ("platform", "Platform news", "AWS, dbt, Airflow, lakehouse and engineering blogs."),
    ("voice", "Practitioners", "People who write for data engineers."),
    ("ai", "Applied AI", "Agents, RAG and evals for data engineers."),
)
_VERSION = re.compile(r"\bv?(\d+\.\d+(?:\.\d+)*(?:[-.]?(?:post|p)\d+)?)\b")
_READ_BTN = '<button class="r" type="button" aria-label="Toggle read" title="Mark read (m)">✓</button>'


def safe_href(url: str) -> str:
    """Only http(s) links reach the page; feed text is untrusted."""
    try:
        scheme = urlsplit(url.strip()).scheme.lower()
    except ValueError:
        return ""
    return url.strip() if scheme in ("http", "https") else ""


def nav_href(url: str) -> str:
    """Site-relative links pass; absolute ones must be http(s)."""
    return url if ":" not in url.split("/")[0] else safe_href(url)


def issue_label(day: str, days: int) -> str:
    end = date.fromisoformat(day)
    start = end - timedelta(days=days)
    fmt = "%-d %b" if start.year == end.year else "%-d %b %Y"
    return f"Week {end.isocalendar().week} · {start.strftime(fmt)} – {end.strftime('%-d %b %Y')}"


def age_label(published: str, day: str) -> str:
    n = (date.fromisoformat(day) - date.fromisoformat(published)).days
    return "today" if n <= 0 else ("yesterday" if n == 1 else f"{n}d ago")


def version_of(title: str) -> str:
    m = _VERSION.search(title)
    return f"v{m.group(1)}" if m else ""


def _hue(source: str) -> int:
    return int(hashlib.sha1(source.encode()).hexdigest()[:4], 16) % 360


def _mono(source: str) -> str:
    initial = next((ch for ch in source if ch.isalnum()), "?").upper()
    return f'<span class="mono" style="--h:{_hue(source)}" aria-hidden="true">{html.escape(initial)}</span>'


def _when(it: Item, day: str) -> str:
    e = html.escape
    return f'<time datetime="{e(it.published)}">{e(age_label(it.published, day))}</time>'


def _attrs(it: Item) -> str:
    e = html.escape
    text = e(f"{it.title} {it.source} {it.summary} {' '.join(it.tags)}".lower())
    ident = hashlib.sha1(it.link.encode()).hexdigest()[:12]
    return f'tabindex="-1" data-id="{ident}" data-tags="{e(" ".join(it.tags + [it.kind]))}" data-text="{text}"'


def _title(it: Item) -> str:
    e, href = html.escape, safe_href(it.link)
    if not href:
        return f'<span class="t">{e(it.title)}</span>'
    return f'<a class="t" href="{e(href)}" target="_blank" rel="noopener noreferrer">{e(it.title)}</a>'


def _card(it: Item, day: str, feat: bool = False) -> str:
    e = html.escape
    tags = "".join(f"<span>{e(t)}</span>" for t in it.tags)
    return (
        f'<article class="item card{" feat" if feat else ""}" {_attrs(it)}>'
        f'<div class="src">{_mono(it.source)}<b>{e(it.source)}</b><span aria-hidden=true>·</span>{_when(it, day)}</div>'
        f"<h3{' class=serif' if feat else ''}>{_title(it)}</h3>"
        f"{f'<p>{e(it.summary)}</p>' if it.summary else ''}"
        f'<div class="foot"><div class="tags">{tags}</div>{_READ_BTN}</div></article>'
    )


def _release_row(it: Item, day: str) -> str:
    e, ver = html.escape, version_of(it.title)
    return (
        f'<li class="item rel" {_attrs(it)}>{_mono(it.source)}'
        f'<div>{_title(it)}<span class="m">{e(it.source)} · {_when(it, day)}</span></div>'
        f"{f'<span class=ver>{e(ver)}</span>' if ver else '<span></span>'}{_READ_BTN}</li>"
    )


def pick_top(items: list[Item], n: int = 5, per_source: int = 2) -> list[Item]:
    """Highest-scoring items, at most `per_source` from one feed so a firehose cannot fill the page."""
    out: list[Item] = []
    per: Counter[str] = Counter()
    for it in items:
        if len(out) >= n:
            break
        if per[it.source] < per_source:
            out.append(it)
            per[it.source] += 1
    return out


def page(title: str, description: str, body: str, *, interactive: bool = True, feed_url: str = "") -> str:
    e = html.escape
    rss = (
        f'<link rel="alternate" type="application/rss+xml" title="{e(title)}" href="{e(feed_url)}">' if feed_url else ""
    )
    script = f"<script>{JS}</script>" if interactive else ""
    return (
        f'<!doctype html><html lang="en" data-theme="auto"><head><meta charset="utf-8"><title>{e(title)}</title>'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<meta name="description" content="{e(description)}">{rss}<script>{HEAD_JS}</script><style>{CSS}</style>'
        f"</head><body><main>{body}</main>{script}</body></html>"
    )


def masthead(kicker: str, sub: str, byline: str, author_url: str = "", title: str = "The Data Post") -> str:
    e = html.escape
    who = e(byline)
    href = safe_href(author_url)
    if byline and href:
        who = f'<a href="{e(href)}" rel="author">{who}</a>'
    return (
        f'<header class="mast"><div><div class="kick">{e(kicker)}</div><h1 class="serif">{e(title)}</h1>'
        f'<p class="sub">{e(sub)}</p></div><div class="side">{who}</div></header>'
    )


def footer(links: tuple[tuple[str, str], ...], extra: str = "", keys: bool = True) -> str:
    e = html.escape
    nav = "".join(f'<a href="{e(u)}">{e(t)}</a>' for t, u in ((t, nav_href(u)) for t, u in links) if u)
    k = (
        "<div>Keys: <kbd>/</kbd> search · <kbd>j</kbd>/<kbd>k</kbd> move · <kbd>o</kbd> open · "
        "<kbd>m</kbd> mark read</div>"
        if keys
        else ""
    )
    return (
        f"<footer>{f'<nav>{nav}</nav>' if nav else ''}<div>Built automatically every Monday from public release "
        f"feeds and blogs. Links go to the original sources. {extra}</div>{k}</footer>"
    )


def render(
    items: list[Item],
    failures: list[str],
    day: str,
    days: int,
    note_md: str = "",
    *,
    title: str = "The Data Post",
    byline: str = "",
    author_url: str = "",
    links: tuple[tuple[str, str], ...] = (),
    feed_url: str = "",
    top_n: int = 5,
) -> str:
    """One issue as a self-contained, interactive page."""
    e = html.escape
    top = pick_top(items, top_n)
    rest = [i for i in items if i not in top]
    chips = "".join(
        f'<button class="chip" type="button" data-tag="{e(t)}" aria-pressed="false">{e(t)}<i>{n}</i></button>'
        for t, n in Counter(t for i in items for t in i.tags).most_common()
    )
    by_kind: dict[str, list[Item]] = defaultdict(list)
    for it in rest:
        by_kind[it.kind].append(it)
    sub = f"{len(items)} picks from the last {days} days for data engineers"
    parts = [masthead(issue_label(day, days), sub, byline, author_url, title)]
    if note_md.strip():
        parts.append(
            f'<section class="hero" aria-label="Editor\'s note"><div class="note">{md_to_html(note_md)}</div></section>'
        )
    elif top:
        lis = "".join(f"<li>{_title(i)} <small>· {e(i.source)}</small></li>" for i in pick_top(items, 5, 1))
        parts.append(
            f'<section class="hero"><h2 class="serif">This week in one minute</h2><ol class="tl">{lis}</ol></section>'
        )
    parts.append(
        '<div class="bar" role="search"><input type="search" id="q" placeholder="Search this issue (press /)" '
        'aria-label="Search this issue">'
        '<button class="tb" id="dn" type="button" aria-pressed="false" title="Compact list">☰ Compact</button>'
        '<label class="tb"><input type="checkbox" id="hr"> Hide read</label>'
        '<button class="tb" id="th" type="button" title="Theme">◐ Auto</button>'
        f'<div class="chips" aria-label="Filter by topic">{chips}</div></div>'
    )
    if top:
        parts.append(
            f'<section data-sec><h2 class="sec serif">Top stories <span class="n">{len(top)}</span></h2>'
            '<p class="blurb">The most useful reads of the week.</p><div class="top">'
            + "".join(_card(it, day, idx == 0) for idx, it in enumerate(top))
            + "</div></section>"
        )
    for kind, name, blurb in SECTIONS:
        group = by_kind.get(kind)
        if not group:
            continue
        parts.append(
            f'<section data-sec><h2 class="sec serif">{e(name)} <span class="n">{len(group)}</span></h2>'
            f'<p class="blurb">{e(blurb)}</p>'
        )
        if kind == "release":
            parts.append('<ul class="rels">' + "".join(_release_row(i, day) for i in group) + "</ul>")
        else:
            parts.append('<div class="grid">' + "".join(_card(i, day) for i in group) + "</div>")
        parts.append("</section>")
    parts.append(
        '<p id="empty" hidden>Nothing matches. Clear the search or topic filters.</p>'
        if items
        else '<p id="empty">Nothing new this week.</p>'
    )
    fail = f"{len(failures)} of the sources could not be fetched this week." if failures else ""
    parts.append(footer(links, fail))
    return page(f"{title} · {issue_label(day, days)}", sub, "\n".join(parts), feed_url=feed_url)
