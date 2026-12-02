#!/usr/bin/env python3
"""Builds location landing pages from content/locations/*.json (called by tools/publish.py).
JSON keys:
  path        URL path without slashes at the ends, e.g. "property-investment/victoria" or "property-investment/victoria/geelong"
  name        place name, e.g. "Victoria"
  kind        "state" | "city" | "suburb"
  parent      path of the parent location page (states: "property-investment")
  state       state/territory name (for areaServed), e.g. "Victoria"
  title       <title> (50-62 chars, no site name)
  description meta description (140-155 chars)
  h1, lede    page heading and one-paragraph intro shown in the hero
  img, img_alt  image under uploads/ or img/
  body        HTML (p, h2, h3, ul, ol, li, strong, em, a, table, blockquote); links relative to the site root written as "/x/" are rewritten
  faq         [{"q": "...", "a": "..."}]  (plain text answers)
  sources     [{"name": "...", "url": "...", "date": "..."}]
  updated     YYYY-MM-DD
The hub page /property-investment/ is generated from all state pages.
"""
import json, re, pathlib, html, datetime
ROOT=pathlib.Path(__file__).resolve().parent.parent; BASE="https://rockwellfinancial.com.au/"
DISC=('<h6>General information only. This page does not take into account your objectives, financial situation or needs and is not '
      'financial, tax or legal advice. Figures are from the sources listed and can change. Consider seeking advice from a licensed professional before acting.</h6>')
def esc(s): return html.escape(s, quote=True)
tpl=(ROOT/"tools/article_template.html").read_text()
locs=[json.loads(p.read_text()) for p in sorted((ROOT/"content/locations").glob("*.json")) if not p.name.startswith("_")]
by_path={l["path"]:l for l in locs}

def rel(depth, body):
    pre="../"*depth
    return re.sub(r'href="/(?!/)', f'href="{pre}', body)

def render(l, depth):
    url=BASE+l["path"]+"/"
    pre="../"*depth
    crumbs=[("Home",""),("Property investment","property-investment/")]
    chain=[]; p=l.get("parent")
    while p and p in by_path: chain.insert(0,by_path[p]); p=by_path[p].get("parent")
    crumbs+= [(c["name"],c["path"]+"/") for c in chain]
    kids=sorted([c for c in locs if c.get("parent")==l["path"]], key=lambda c:c["name"])
    sibs=sorted([c for c in locs if c.get("parent")==l.get("parent") and c["path"]!=l["path"]], key=lambda c:c["name"])
    faq=l.get("faq",[])
    faq_html=("<h2>Frequently asked questions</h2>"+"".join(f"<h3>{esc(f['q'])}</h3><p>{esc(f['a'])}</p>" for f in faq)) if faq else ""
    kids_html=("<h2>Areas in "+esc(l["name"])+"</h2><ul>"+"".join(f'<li><a href="{pre}{c["path"]}/">Property investment in {esc(c["name"])}</a></li>' for c in kids)+"</ul>") if kids else ""
    src=l.get("sources",[])
    src_html=('<p style="font-size:14px;color:#5b6b66"><b>Sources:</b> '+"; ".join(f'<a href="{esc(s["url"])}" rel="nofollow noopener">{esc(s["name"])}</a>'+(f' ({esc(s["date"])})' if s.get("date") else "") for s in src)+"</p>") if src else ""
    upd=l.get("updated",datetime.date.today().isoformat())
    body=rel(depth,l["body"])+kids_html+faq_html+src_html+f'<p style="font-size:14px;color:#5b6b66">Last updated {datetime.date.fromisoformat(upd).strftime("%B %-d, %Y")}.</p>'+DISC
    area={"@type":"State" if l["kind"]=="state" else "City" if l["kind"]=="city" else "Place","name":l["name"]+("" if l["kind"]=="state" else ", "+l.get("state",""))}
    graph=[{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i+1,"name":n,"item":BASE+u} for i,(n,u) in enumerate(crumbs+[(l["name"],l["path"]+"/")])]},
           {"@type":"Service","name":"Property investment guidance in "+l["name"],"serviceType":"Property investment strategy","url":url,"description":l["description"],
            "areaServed":area,"provider":{"@type":"Organization","name":"Rockwell Financial","url":BASE,"logo":BASE+"brand/logo.png"}},
           {"@type":"WebPage","name":l["title"],"url":url,"inLanguage":"en-AU","dateModified":upd,"author":{"@type":"Person","name":"Moudi El Houli","url":BASE+"about/"}}]
    if faq: graph.append({"@type":"FAQPage","mainEntity":[{"@type":"Question","name":f["q"],"acceptedAnswer":{"@type":"Answer","text":f["a"]}} for f in faq]})
    ld={"@context":"https://schema.org","@graph":graph}
    crumb_html="".join(f'<a href="{pre}{u}">{esc(n)}</a><span>/</span>' for n,u in crumbs)+f'<span style="opacity:.7">{esc(l["name"])}</span>'
    side_links="".join(f'<a href="{pre}{c["path"]}/">{esc(c["name"])}</a>' for c in (kids or sibs)[:12]) or f'<a href="{pre}property-investment/">All locations</a>'
    t=tpl.replace('data-base="../"',f'data-base="{pre}"')
    t=re.sub(r'(href|src|action)="\.\./', lambda m: f'{m.group(1)}="{pre}', t)
    t=(t.replace("{{TITLE_ESC}}",esc(l["title"])).replace("{{DESC_ESC}}",esc(l["description"])).replace("{{URL}}",url)
        .replace("{{IMG_ABS}}",BASE+l["img"]).replace("{{JSONLD}}",json.dumps(ld,ensure_ascii=False).replace("</","<\\/"))
        .replace("{{TITLE_HTML}}",esc(l["h1"])).replace("{{IMG}}",l["img"]).replace("{{IMG_ALT_ESC}}",esc(l.get("img_alt",l["h1"])))
        .replace("{{BODY}}",body).replace("{{MORE}}",side_links).replace('<meta property="og:type" content="article">','<meta property="og:type" content="website">'))
    # hero: breadcrumbs + lede instead of byline/date; no author box; not an "article" for the insights listing
    t=re.sub(r'<div class="crumbs">.*?</div>',f'<div class="crumbs">{crumb_html}</div>',t,count=1,flags=re.S)
    t=re.sub(r'<div class="meta">.*?</div>',f'<p class="lede" style="font-size:19px;max-width:760px;margin-top:14px">{esc(l["lede"])}</p>',t,count=1,flags=re.S)
    t=re.sub(r'<div class="author-box".*?</div></div>','',t,count=1,flags=re.S)
    t=t.replace("<h4>More articles</h4>",f"<h4>{'Areas in '+esc(l['name']) if kids else 'Nearby locations'}</h4>")
    t=t.replace('<aside class="side">','<aside class="side loc">')
    cr=l.get("img_credit","")
    if cr.count("|")>=3:
        _,u,lic,au=[x.strip() for x in cr.split("|")[:4]]
        cap=f'<p style="font-size:12px;color:#5b6b66;margin:6px 0 18px">Photo: <a href="{esc(u)}" rel="nofollow noopener">{esc(au or "Wikimedia Commons")}</a>, {esc(lic)}, via Wikimedia Commons</p>'
        t=re.sub(r'(<img[^>]*class="featured"[^>]*>)',lambda m:m.group(1)+cap,t,count=1)
    t=t.replace(f'<a class="btn btn-ghost" href="{pre}insights/">More insights</a>',f'<a class="btn btn-ghost" href="{pre}property-investment/">All locations</a>')
    out=ROOT/l["path"]; out.mkdir(parents=True,exist_ok=True); (out/"index.html").write_text(t)

for l in locs: render(l, l["path"].count("/")+1)

# hub
states=sorted([l for l in locs if l["kind"]=="state"], key=lambda l:l["name"])
cities=sorted([l for l in locs if l["kind"]=="city"], key=lambda l:l["name"])
hub=dict(path="property-investment",name="Australia",kind="hub",title="Property Investment Across Australia | State Guides",
         description="Property investment guides for every Australian state and territory: market conditions, stamp duty, land tax and what they mean for your goals.",
         h1="Property investment across Australia",lede="Every state has its own market, taxes and rules. Pick your state or territory to see what investing there looks like right now.",
         img=(states[0]["img"] if states else "uploads/about-new.png"),img_alt="Australian homes",
         body=("<p>Rockwell Financial helps everyday families use property to work towards mortgage reduction, tax savings, retirement and long-term wealth. "
               "Property markets, stamp duty, land tax and first home buyer rules differ from state to state, so we have put together a guide for each.</p>"
               "<h2>State and territory guides</h2><ul>"+"".join(f'<li><a href="/{s["path"]}/">{esc(s["name"])}</a>: {esc(s["description"])}</li>' for s in states)+"</ul>"
               +(("<h2>City guides</h2><ul>"+"".join(f'<li><a href="/{c["path"]}/">{esc(c["name"])}</a></li>' for c in cities)+"</ul>") if cities else "")
               +'<p>Not sure where to start? <a href="/book/">Book a free consultation</a> and we will walk you through it.</p>'),
         faq=[],sources=[],updated=datetime.date.today().isoformat())
if states:
    by_path["property-investment"]=hub; locs.append(hub); render(hub,1)
(ROOT/"content/locations/_urls.json").write_text(json.dumps(sorted(l["path"]+"/" for l in locs),indent=1))
print(f"locations: {len(locs)} pages")
