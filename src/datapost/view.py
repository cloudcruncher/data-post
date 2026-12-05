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
:root{color-scheme:light;--bg:#f7f5f0;--fg:#16191f;--mut:#5b6270;--card:#fff;--ln:#e2ddd2;--rule:#16191f;--ac:#0e6b55;
--acfg:#fff;--hl:#fbf6e9;--hlln:#ece2c6;--f1:12px;--f2:14px;--f3:16px;--f4:20px;--f5:28px;--f6:clamp(44px,7vw,76px);
--serif:"Iowan Old Style",Charter,"Palatino Linotype",Georgia,serif}
:root[data-theme=dark]{color-scheme:dark;--bg:#0f1216;--fg:#ebe9e4;--mut:#a3aab5;--card:#171b21;--ln:#2a3039;--rule:#ebe9e4;
--ac:#5fd0b0;--acfg:#05271d;--hl:#161b21;--hlln:#2c333d}
@media(prefers-color-scheme:dark){:root[data-theme=auto]{color-scheme:dark;--bg:#0f1216;--fg:#ebe9e4;--mut:#a3aab5;
--card:#171b21;--ln:#2a3039;--rule:#ebe9e4;--ac:#5fd0b0;--acfg:#05271d;--hl:#161b21;--hlln:#2c333d}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}html,body{overflow-x:clip}
body{margin:0;background:var(--bg);color:var(--fg);font:var(--f3)/1.6 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:inherit}main{max-width:1120px;margin:auto;padding:32px 24px 48px}.serif{font-family:var(--serif)}
:focus-visible{outline:2px solid var(--ac);outline-offset:2px}[hidden]{display:none!important}
.mast{border-top:4px solid var(--rule);border-bottom:3px double var(--rule);padding:12px 0 18px;margin-bottom:28px;
display:grid;grid-template-columns:1fr auto;align-items:end;gap:8px 24px}
.dateline{grid-column:1/-1;display:flex;justify-content:space-between;gap:12px;font-size:var(--f2);font-variant:all-small-caps;
letter-spacing:.07em;color:var(--mut);border-bottom:1px solid var(--ln);padding-bottom:8px;margin-bottom:6px}
.mast h1{margin:0;font:600 var(--f6)/1 var(--serif);letter-spacing:-.025em}
.mast .sub{margin:8px 0 0;color:var(--mut);font-size:var(--f3)}.mast .side{text-align:right;font-size:var(--f2);color:var(--mut)}
.mast .side a{color:var(--fg);text-underline-offset:3px}
.hero{background:var(--hl);border:1px solid var(--hlln);border-left:3px solid var(--ac);border-radius:12px;padding:22px 28px 16px;
margin-bottom:12px}
.hero>h2{margin:0 0 10px;font:600 var(--f4)/1.2 var(--serif)}
.note{columns:2 360px;column-gap:44px}.note>:first-child{margin-top:0}
.note h3{break-after:avoid;margin:14px 0 6px;font-size:var(--f1);letter-spacing:.08em;text-transform:uppercase;color:var(--ac)}
.note ul{margin:0 0 6px;padding-left:18px}.note li{margin:0 0 8px;break-inside:avoid;font-size:15px;line-height:1.55}
.note p{margin:0 0 8px}.note a,.tl a{color:var(--ac);text-underline-offset:2px}
.note code{font:.88em ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--card);border:1px solid var(--hlln);
border-radius:4px;padding:0 4px}
ol.tl{margin:0;padding-left:22px;columns:2 360px;column-gap:44px}ol.tl li{margin:0 0 8px;break-inside:avoid}
ol.tl small{color:var(--mut)}
.bar{position:sticky;top:0;z-index:5;margin:0 -24px;padding:10px 24px;display:flex;gap:8px;align-items:center;
background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.bar input[type=search]{flex:1;min-width:0;height:38px;padding:0 12px;border:1px solid var(--ln);border-radius:10px;
background:var(--card);color:var(--fg);font:inherit;font-size:var(--f2)}
details.tools{position:relative}details.tools>summary{list-style:none;cursor:pointer;height:38px;display:inline-flex;
align-items:center;gap:6px;padding:0 14px;border:1px solid var(--ln);border-radius:10px;background:var(--card);color:var(--fg);
font-size:var(--f2)}details.tools>summary::-webkit-details-marker{display:none}
.menu{position:absolute;right:0;top:44px;min-width:210px;background:var(--card);border:1px solid var(--ln);border-radius:12px;
padding:6px;box-shadow:0 10px 30px rgba(0,0,0,.14);display:grid;gap:2px}
.menu button,.menu label{display:flex;align-items:center;gap:8px;width:100%;min-height:36px;padding:0 10px;border:0;background:none;
color:var(--fg);font:inherit;font-size:var(--f2);text-align:left;border-radius:8px;cursor:pointer}
.menu button:hover,.menu label:hover{background:var(--bg)}.menu [aria-pressed=true]::after{content:"✓";margin-left:auto;color:var(--ac)}
.chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:4px 0 0}
.chip{border:1px solid var(--ln);background:transparent;color:var(--fg);border-radius:99px;min-height:30px;padding:3px 11px;
font:inherit;font-size:var(--f1);cursor:pointer}.chip i{font-style:normal;color:var(--mut);margin-left:5px}
.chip[aria-pressed=true]{background:var(--ac);border-color:var(--ac);color:var(--acfg)}.chip[aria-pressed=true] i{color:inherit;opacity:.8}
details.more{display:contents}details.more>summary{list-style:none;cursor:pointer;font-size:var(--f1);color:var(--mut);
padding:3px 8px;text-decoration:underline;text-underline-offset:3px}details.more>summary::-webkit-details-marker{display:none}
details.more[open]>summary{display:none}
h2.sec{display:flex;align-items:baseline;gap:12px;margin:56px 0 4px;padding-top:12px;border-top:1px solid var(--rule);
font:600 30px/1.15 var(--serif);letter-spacing:-.01em}
h2.sec .k{font:600 var(--f1) ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--ac);letter-spacing:.04em}
h2.sec .n{font:400 var(--f2) ui-sans-serif,system-ui,sans-serif;color:var(--mut);margin-left:auto}
.blurb{margin:0 0 20px;color:var(--mut);font-size:var(--f2)}
.top{display:grid;gap:16px;grid-template-columns:minmax(0,2fr) minmax(0,1fr);align-items:start}
.top .feat{grid-row:span 2;align-self:stretch}
.card{background:var(--card);border:1px solid var(--ln);border-radius:12px;padding:18px 20px;display:flex;flex-direction:column;
gap:8px;transition:border-color .15s}.card:hover{border-color:var(--ac)}
.card h3{margin:0;font-size:17px;line-height:1.3;font-weight:650}
.feat h3{font:600 var(--f5)/1.15 var(--serif);letter-spacing:-.01em;margin-top:4px}
.feat p{font-size:var(--f3)!important;-webkit-line-clamp:5!important}
.t{text-decoration:none}.t:hover{color:var(--ac);text-decoration:underline;text-underline-offset:3px}
.card p,.row p{margin:0;color:var(--mut);font-size:var(--f2);line-height:1.55;display:-webkit-box;-webkit-box-orient:vertical;
-webkit-line-clamp:3;overflow:hidden}
.card h3,.card p,.row h3,.row p,.rel .t{overflow-wrap:anywhere}
.src{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;font-size:var(--f1);color:var(--mut);letter-spacing:.02em}
.src b{font-weight:600;color:var(--fg)}
.mono{flex:none;width:20px;height:20px;border-radius:50%;display:grid;place-items:center;font:700 11px ui-sans-serif,system-ui;
background:var(--ln);color:var(--fg)}
.foot{display:flex;align-items:flex-end;justify-content:space-between;gap:8px;margin-top:auto}
.tags{display:flex;flex-wrap:wrap;gap:4px}.tags span{font-size:11.5px;border:1px solid var(--ln);border-radius:6px;padding:0 7px;
color:var(--mut)}
button.r{display:none;flex:none;border:1px solid var(--ln);background:none;color:var(--mut);border-radius:8px;width:32px;height:32px;
cursor:pointer;font-size:14px}.marks button.r{display:inline-grid;place-items:center}
.read button.r{background:var(--ac);border-color:var(--ac);color:var(--acfg)}.marks .read{opacity:.5}
ul.list{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,460px),1fr));
column-gap:40px}
.row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;padding:16px 0;border-top:1px solid var(--ln)}
.row>div{display:grid;gap:5px;min-width:0}.row h3{margin:0;font-size:var(--f3);line-height:1.35;font-weight:650}
.row p{-webkit-line-clamp:2}
ul.rels{list-style:none;margin:0;padding:0}
.rel{display:grid;grid-template-columns:auto minmax(0,1fr) auto auto;align-items:center;gap:4px 14px;padding:12px 4px;
border-top:1px solid var(--ln)}.rel .t{font-weight:600}.rel .m{display:block;font-size:var(--f1);color:var(--mut)}
.rel .m a{color:var(--mut)}
.ver{font:600 var(--f1) ui-monospace,SFMono-Regular,Menlo,monospace;font-variant-numeric:tabular-nums;border:1px solid var(--ln);
border-radius:6px;padding:1px 8px;white-space:nowrap}
.dense .card p,.dense .row p,.dense .tags{display:none}.dense .row,.dense .rel{padding:9px 0}
#empty{padding:30px;text-align:center;color:var(--mut)}
footer{margin-top:72px;border-top:3px double var(--rule);padding-top:20px;display:grid;grid-template-columns:minmax(0,1.4fr) 1fr;
gap:16px 48px;font-size:var(--f2);color:var(--mut)}
footer h2{margin:0 0 6px;font:600 var(--f4) var(--serif);color:var(--fg)}footer p{margin:0 0 6px}
footer nav{display:flex;flex-direction:column;gap:6px;align-items:flex-start}footer a{color:var(--ac);text-underline-offset:3px}
footer .keys{grid-column:1/-1;font-size:var(--f1)}kbd{font:11px ui-monospace,monospace;border:1px solid var(--ln);
border-bottom-width:2px;border-radius:4px;padding:0 4px;background:var(--card)}
ol.arch{list-style:none;margin:0;padding:0}.arch li{display:grid;grid-template-columns:140px minmax(0,1fr);gap:4px 24px;
padding:22px 0;border-top:1px solid var(--ln)}.arch .d{font:var(--f2) ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--mut)}
.arch .d b{display:block;color:var(--fg);font-family:var(--serif);font-size:var(--f4)}
.arch h2{margin:0 0 6px;font:600 22px/1.25 var(--serif)}.arch p{margin:0;color:var(--mut);font-size:var(--f2)}
.about{max-width:680px;color:var(--mut);margin:0 0 28px}.about a{color:var(--ac)}
@media(max-width:760px){main{padding:20px 16px 40px}.bar{margin:0 -16px;padding:10px 16px}.mast{grid-template-columns:1fr}
.mast .side{text-align:left}.dateline{flex-direction:column;gap:0}.hero{padding:16px}.top{grid-template-columns:minmax(0,1fr)}
.top .feat{grid-row:auto}.card{padding:14px 16px}.feat h3{font-size:24px}h2.sec{font-size:24px;margin-top:44px}
.rel{grid-template-columns:auto minmax(0,1fr) auto}.rel .ver{display:none}
.chips{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;padding-bottom:4px;
mask-image:linear-gradient(90deg,#000 88%,transparent);-webkit-mask-image:linear-gradient(90deg,#000 88%,transparent)}
.chips::-webkit-scrollbar{display:none}.chip{flex:none}details.more>summary{flex:none;white-space:nowrap}
footer{grid-template-columns:1fr}.arch li{grid-template-columns:1fr}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
"""

HEAD_JS = (
    "try{const s=JSON.parse(localStorage.getItem('databrief')||'{}');"
    "document.documentElement.dataset.theme=s.theme||'auto';"
    "if(s.marks)document.documentElement.classList.add('marks');"
    "if(s.dense)document.documentElement.classList.add('dense')}catch(e){}"
)

JS = """
const K='databrief',$=s=>[...document.querySelectorAll(s)],root=document.documentElement,by=id=>document.getElementById(id);
let st={read:{},theme:'auto',dense:false,marks:false};try{Object.assign(st,JSON.parse(localStorage.getItem(K)||'{}'))}catch(e){}
if(new URLSearchParams(location.search).has('tools'))st.marks=true;
const save=()=>{try{localStorage.setItem(K,JSON.stringify(st))}catch(e){}};
const items=$('.item'),q=by('q'),hr=by('hr'),active=new Set();
const LABEL={auto:'Theme: auto',light:'Theme: light',dark:'Theme: dark'};
function look(){root.dataset.theme=st.theme;by('th').textContent=LABEL[st.theme]||LABEL.auto;
 root.classList.toggle('dense',!!st.dense);root.classList.toggle('marks',!!st.marks);
 by('dn').setAttribute('aria-pressed',String(!!st.dense));by('mk').setAttribute('aria-pressed',String(!!st.marks));
 by('hrl').hidden=!st.marks;if(!st.marks)hr.checked=false}
function apply(){const s=q.value.trim().toLowerCase();items.forEach(c=>{const t=c.dataset.tags.split(' '),r=!!st.read[c.dataset.id];
 c.hidden=!((!active.size||t.some(x=>active.has(x)))&&(!s||c.dataset.text.includes(s))&&!(hr.checked&&r));c.classList.toggle('read',r)});
 $('section[data-sec]').forEach(sec=>{const n=sec.querySelectorAll('.item:not([hidden])').length;sec.hidden=!n;
 const b=sec.querySelector('.n');if(b)b.textContent=n+(n===1?' item':' items')});by('empty').hidden=items.some(c=>!c.hidden)}
function mark(c,on){const id=c.dataset.id;(on===undefined?!st.read[id]:on)?st.read[id]=1:delete st.read[id];save();apply()}
$('.chip').forEach(b=>b.onclick=()=>{const t=b.dataset.tag,on=!active.has(t);on?active.add(t):active.delete(t);
 b.setAttribute('aria-pressed',String(on));apply()});
items.forEach(c=>{const a=c.querySelector('a.t');if(a)a.addEventListener('click',()=>{if(st.marks)mark(c,true)});
 const r=c.querySelector('button.r');if(r)r.onclick=()=>mark(c)});
by('th').onclick=()=>{st.theme={auto:'light',light:'dark',dark:'auto'}[st.theme]||'auto';save();look()};
by('dn').onclick=()=>{st.dense=!st.dense;save();look()};by('mk').onclick=()=>{st.marks=!st.marks;save();look();apply()};
q.oninput=apply;hr.onchange=apply;
document.addEventListener('click',e=>{const d=document.querySelector('details.tools[open]');if(d&&!d.contains(e.target))d.open=false});
document.addEventListener('keydown',e=>{if(e.metaKey||e.ctrlKey||e.altKey)return;const el=document.activeElement,
 typing=/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName);if(e.key==='/'&&!typing){e.preventDefault();q.focus();return}
 if(typing){if(e.key==='Escape')q.blur();return}const vis=items.filter(c=>!c.hidden);if(!vis.length)return;
 let i=vis.indexOf(el.closest&&el.closest('.item'));
 if(e.key==='j'||e.key==='k'){e.preventDefault();i=e.key==='j'?Math.min(i+1,vis.length-1):Math.max(i-1,0);
  vis[i].focus();vis[i].scrollIntoView({block:'nearest'})}
 else if(i>=0&&(e.key==='o'||(e.key==='Enter'&&el===vis[i]))){const a=vis[i].querySelector('a.t');if(a){e.preventDefault();a.click()}}
 else if(i>=0&&e.key==='m'&&st.marks)mark(vis[i])});
look();apply();
"""

SECTIONS = (
    ("release", "Releases", "New versions of the tools data teams run every day."),
    ("platform", "Platform news", "AWS, dbt, Airflow, lakehouse and engineering blogs."),
    ("voice", "Practitioners", "People who write for data engineers."),
    ("ai", "Applied AI", "Agents, RAG and evals for data engineers."),
)
_VERSION = re.compile(r"\bv?(\d+\.\d+(?:\.\d+)*(?:[-.]?(?:post|p)\d+)?)\b")
_BOILER = re.compile(r"\s*The post .{0,300}? appeared first on .{0,120}?\.?\s*$", re.I | re.S)
_READ_BTN = '<button class="r" type="button" aria-label="Toggle read" title="Mark read (m)">✓</button>'
MAX_TAGS = 2
CHIPS_SHOWN = 7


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


def date_label(published: str) -> str:
    """Absolute, so archived issues never go stale ("Thu 3 Dec")."""
    return date.fromisoformat(published).strftime("%a %-d %b")


def version_of(title: str) -> str:
    m = _VERSION.search(title)
    return f"v{m.group(1)}" if m else ""


def short_source(source: str) -> str:
    """'Daniel Beach (Confessions of a Data Guy)' -> 'Confessions of a Data Guy'."""
    m = re.fullmatch(r"\s*(.+?)\s*\((.+)\)\s*", source)
    return m.group(2) if m else source


def clean_title(title: str, source: str) -> str:
    """Drop a repeated product name ('dbt Core dbt v1.12.8') and pip pins ('langgraph==1.2.25')."""
    t = re.sub(r"(?<=\w)==(?=\d)", " ", title.strip())
    head, _, rest = source.partition(" ")
    if rest:
        t = re.sub(rf"^({re.escape(source)})\s+{re.escape(head)}\s+", r"\1 ", t, flags=re.I)
    return t


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text).strip().lower()


def clean_summary(summary: str, title: str) -> str:
    """Strip RSS boilerplate and drop summaries that only repeat the title."""
    s = _BOILER.sub("", summary or "").strip()
    if not s or _norm(s) == _norm(title) or _norm(title).startswith(_norm(s)):
        return ""
    return s


def _attrs(it: Item) -> str:
    e = html.escape
    text = e(f"{it.title} {it.source} {it.summary} {' '.join(it.tags)}".lower())
    ident = hashlib.sha1(it.link.encode()).hexdigest()[:12]
    return f'tabindex="-1" data-id="{ident}" data-tags="{e(" ".join(it.tags + [it.kind]))}" data-text="{text}"'


def _link(href: str, text: str, cls: str = "") -> str:
    e = html.escape
    c = f' class="{cls}"' if cls else ""
    if not safe_href(href):
        return f"<span{c}>{e(text)}</span>"
    return f'<a{c} href="{e(safe_href(href))}" target="_blank" rel="noopener noreferrer">{e(text)}</a>'


def _title(it: Item) -> str:
    return _link(it.link, clean_title(it.title, it.source), "t")


def _meta(it: Item) -> str:
    e = html.escape
    return (
        f"<b>{e(short_source(it.source))}</b><span aria-hidden=true>·</span>"
        f'<time datetime="{e(it.published)}">{e(date_label(it.published))}</time>'
    )


def _tags(it: Item) -> str:
    return "".join(f"<span>{html.escape(t)}</span>" for t in it.tags[:MAX_TAGS])


def _card(it: Item, feat: bool = False) -> str:
    e, summary = html.escape, clean_summary(it.summary, it.title)
    return (
        f'<article class="item card{" feat" if feat else ""}" {_attrs(it)}>'
        f'<div class="src">{_meta(it)}</div><h3>{_title(it)}</h3>'
        f"{f'<p>{e(summary)}</p>' if summary else ''}"
        f'<div class="foot"><div class="tags">{_tags(it)}</div>{_READ_BTN}</div></article>'
    )


def _row(it: Item) -> str:
    e, summary = html.escape, clean_summary(it.summary, it.title)
    return (
        f'<li class="item row" {_attrs(it)}><div><div class="src">{_meta(it)}</div><h3>{_title(it)}</h3>'
        f"{f'<p>{e(summary)}</p>' if summary else ''}</div>{_READ_BTN}</li>"
    )


def _release_row(it: Item, also: list[Item]) -> str:
    e, ver = html.escape, version_of(it.title)
    initial = next((ch for ch in it.source if ch.isalnum()), "?").upper()
    extra = ""
    if also:
        extra = " · also " + ", ".join(_link(a.link, version_of(a.title) or a.title) for a in also)
    return (
        f'<li class="item rel" {_attrs(it)}><span class="mono" aria-hidden="true">{e(initial)}</span>'
        f'<div>{_title(it)}<span class="m">{e(short_source(it.source))} · '
        f'<time datetime="{e(it.published)}">{e(date_label(it.published))}</time>{extra}</span></div>'
        f"{f'<span class=ver>{e(ver)}</span>' if ver else '<span></span>'}{_READ_BTN}</li>"
    )


def group_releases(items: list[Item]) -> list[tuple[Item, list[Item]]]:
    """One row per product: the newest release leads, older ones from the same source are folded in."""
    groups: dict[str, list[Item]] = {}
    for it in items:
        groups.setdefault(it.source, []).append(it)
    rows = []
    for its in groups.values():
        its = sorted(its, key=lambda i: i.published, reverse=True)
        rows.append((its[0], its[1:]))
    return rows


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
        f'<meta name="description" content="{e(description)}"><meta property="og:title" content="{e(title)}">'
        f'<meta property="og:description" content="{e(description)}">{rss}<script>{HEAD_JS}</script>'
        f"<style>{CSS}</style></head><body><main>{body}</main>{script}</body></html>"
    )


def masthead(
    dateline: tuple[str, str], sub: str, byline: str, author_url: str = "", title: str = "The Data Post"
) -> str:
    e = html.escape
    who, href = e(byline), safe_href(author_url)
    if byline and href:
        who = f'<a href="{e(href)}" rel="author">{who}</a>'
    return (
        f'<header class="mast"><div class="dateline"><span>{e(dateline[0])}</span><span>{e(dateline[1])}</span></div>'
        f'<div><h1>{e(title)}</h1><p class="sub">{e(sub)}</p></div><div class="side">{who}</div></header>'
    )


def about_text(author: str = "", author_url: str = "") -> str:
    e = html.escape
    who = e(author.removeprefix("By ").split(" · ")[0]) if author else ""
    href = safe_href(author_url)
    if who and href:
        who = f'<a href="{e(href)}" rel="author">{who}</a>'
    return (
        "A weekly digest of tool releases, platform news and practitioner writing for data engineers"
        + (f", curated by {who}" if who else "")
        + ". It is built automatically every Monday from public release feeds and engineering blogs; "
        "every link goes to the original source."
    )


def footer(
    links: tuple[tuple[str, str], ...], author: str = "", author_url: str = "", extra: str = "", keys: bool = True
) -> str:
    e = html.escape
    nav = "".join(f'<a href="{e(u)}">{e(t)}</a>' for t, u in ((t, nav_href(u)) for t, u in links) if u)
    k = (
        '<div class="keys">Keys: <kbd>/</kbd> search · <kbd>j</kbd>/<kbd>k</kbd> move · <kbd>o</kbd> open</div>'
        if keys
        else ""
    )
    return (
        f"<footer><div><h2>About The Data Post</h2><p>{about_text(author, author_url)}</p>"
        f"{f'<p>{extra}</p>' if extra else ''}</div>{f'<nav aria-label=Issues>{nav}</nav>' if nav else ''}{k}</footer>"
    )


def _chips(items: list[Item]) -> str:
    e = html.escape
    counts = Counter(t for i in items for t in i.tags).most_common()

    def chip(t: str, n: int) -> str:
        return f'<button class="chip" type="button" data-tag="{e(t)}" aria-pressed="false">{e(t)}<i>{n}</i></button>'

    shown = [(t, n) for t, n in counts if n > 1][:CHIPS_SHOWN]
    more = [(t, n) for t, n in counts if (t, n) not in shown]
    out = "".join(chip(t, n) for t, n in shown)
    if more:
        out += f'<details class="more"><summary>+{len(more)} more</summary>{"".join(chip(t, n) for t, n in more)}</details>'
    return f'<div class="chips" role="group" aria-label="Filter by topic">{out}</div>'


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
    top = pick_top([i for i in items if i.kind != "release"], top_n)  # lead with articles, not changelogs
    lead = next((i for i in top if clean_summary(i.summary, i.title)), None)  # big card needs body text
    if lead:
        top = [lead] + [i for i in top if i is not lead]
    rest = [i for i in items if i not in top]
    by_kind: dict[str, list[Item]] = defaultdict(list)
    for it in rest:
        by_kind[it.kind].append(it)
    end = date.fromisoformat(day)
    window = issue_label(day, days).split(" · ", 1)[1]
    sub = f"{len(items)} links worth your week, {window}"
    dateline = (f"Week {end.isocalendar().week} · {end.strftime('%A %-d %B %Y')}", "London · weekly")
    parts = [masthead(dateline, sub, byline, author_url, title)]
    if note_md.strip():
        parts.append(
            f'<section class="hero" aria-label="This week in brief"><div class="note">{md_to_html(note_md)}</div></section>'
        )
    elif top:
        lis = "".join(
            f"<li>{_title(i)} <small>· {e(short_source(i.source))}</small></li>" for i in pick_top(items, 5, 1)
        )
        parts.append(f'<section class="hero"><h2>This week in one minute</h2><ol class="tl">{lis}</ol></section>')
    parts.append(
        '<div class="bar" role="search"><input type="search" id="q" placeholder="Search this issue (press /)" '
        'aria-label="Search this issue"><details class="tools"><summary aria-label="View options">View ▾</summary>'
        '<div class="menu"><button id="dn" type="button" aria-pressed="false">Compact list</button>'
        '<button id="mk" type="button" aria-pressed="false">Reading marks</button>'
        '<label id="hrl" hidden><input type="checkbox" id="hr"> Hide read</label>'
        '<button id="th" type="button">Theme: auto</button></div></details></div>'
    )
    parts.append(_chips(items))
    n = 0
    if top:
        n += 1
        parts.append(
            f'<section data-sec><h2 class="sec"><span class="k">{n:02d}</span>Top stories<span class="n"></span></h2>'
            '<p class="blurb">The most useful reads of the week.</p><div class="top">'
            + "".join(_card(it, idx == 0) for idx, it in enumerate(top))
            + "</div></section>"
        )
    for kind, name, blurb in SECTIONS:
        group = by_kind.get(kind)
        if not group:
            continue
        n += 1
        parts.append(
            f'<section data-sec><h2 class="sec"><span class="k">{n:02d}</span>{e(name)}<span class="n"></span></h2>'
            f'<p class="blurb">{e(blurb)}</p>'
        )
        if kind == "release":
            parts.append('<ul class="rels">' + "".join(_release_row(i, a) for i, a in group_releases(group)) + "</ul>")
        else:
            parts.append('<ul class="list">' + "".join(_row(i) for i in group) + "</ul>")
        parts.append("</section>")
    parts.append(
        '<p id="empty" hidden>Nothing matches. Clear the search or topic filters.</p>'
        if items
        else '<p id="empty">Nothing new this week.</p>'
    )
    fail = f"{len(failures)} of the sources could not be fetched this week." if failures else ""
    parts.append(footer(links, byline, author_url, fail))
    return page(f"{title} · {issue_label(day, days)}", sub, "\n".join(parts), feed_url=feed_url)
