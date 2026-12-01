#!/usr/bin/env python3
"""Builds the site served by GitHub Pages.

  src/index.html            -> index.html
  src/signup.html           -> signup.html   (01plus.ai/signup, student background form)
  src/case-carvetrack.html  -> case/carvetrack.html
  src/case-template.html + cases/cases.json -> case/<slug>.html  (one page per case)
  + sitemap.xml, robots.txt, llms.txt

Sources carry no document skeleton (the landing source is also the claude.ai artifact).
Shared CSS, the embedded fonts and the SVG symbol defs are taken from src/index.html, so the
case template only holds what is specific to a case page.
"""
import json, os, re, sys, html, datetime
sys.path.insert(0, os.path.expanduser("~/Library/Python/3.9/lib/python/site-packages"))
ROOT = os.path.dirname(os.path.abspath(__file__)); os.chdir(ROOT)
SITE = "https://01plus.ai"
# Growth beacon (first-party analytics, see github.com/sunyu912/cm-growth). Empty = not shipped.
# Production value once deployed: https://growth.aira.ventures/api/t ; the preview wrapper points it at localhost.
GROWTH_ENDPOINT = os.environ.get("GROWTH_ENDPOINT", "https://cm-growth-liart.vercel.app/api/t")  # switch to https://growth.aira.ventures/api/t once its DNS is live
GROWTH_SITE = "01plus"
TODAY = datetime.date.today().isoformat()
def git_date(*paths):  # last commit date of the sources, so lastmod / dateModified only move when content does
    d = os.popen("git log -1 --format=%cs -- " + " ".join(paths)).read().strip()
    return d or TODAY
CASES_MODIFIED = git_date("cases/cases.json", "src/case-template.html")

land = open("src/index.html", encoding="utf-8").read()
carve = open("src/case-carvetrack.html", encoding="utf-8").read()
tpl = open("src/case-template.html", encoding="utf-8").read()
cases = json.load(open("cases/cases.json", encoding="utf-8"))

# ---------- pieces shared from the landing source ----------
css_all = re.search(r"<style>\n(.*?)</style>", land, re.S).group(1)
fonts = re.search(r"/\*FONTS-START\*/.*?/\*FONTS-END\*/", css_all, re.S).group(0)
base_css = css_all[css_all.index(":root{"):css_all.index("/* hero */")]
cta_css = css_all[css_all.index("/* cta */"):]
defs = re.search(r'<svg width="0" height="0" style="position:absolute" aria-hidden="true">.*?</svg>\n', land, re.S).group(0)
_hl = re.search(r'(<link rel="preconnect".*?display=swap">\n)', land, re.S); head_links = _hl.group(1) if _hl else ""
# the landing's contact panel (signup form + WeChat column) is reused verbatim on every case page
contact_html = re.search(r'<section class="cta panel wrap" id="contact">.*?</section>\n', land, re.S).group(0).replace('src="assets/', 'src="../assets/')
contact_js = land[land.index("  const leadForm="):land.index("  const allBtn=")]
contact_css = css_all[css_all.index(".cta .contact{"):css_all.index("\n", css_all.index("@media (max-width:480px){.cta .lead")) + 1]
carve = carve.replace("{{CONTACT}}", contact_html).replace("{{CONTACT_JS}}", contact_js).replace("{{CONTACT_CSS}}", contact_css)
assert "{{" not in carve, re.findall(r"\{\{\w+\}\}", carve)[:3]

ICONS = {
 "product": '<path d="M12 2.5 3.5 7v10L12 21.5l8.5-4.5V7z"/><path d="M3.5 7 12 11.5 20.5 7M12 11.5v10"/>',
 "internship": '<path d="M9 3h6M10 3v6.5L4.5 20h15L14 9.5V3"/><path d="M7 15.5h10"/>',
 "competition": '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M7 6H4v2a3 3 0 0 0 3 3M17 6h3v2a3 3 0 0 1-3 3"/>',
 "paper": '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
 "patent": '<path d="M12 3 4.5 6v6c0 4.8 3.2 8 7.5 9 4.3-1 7.5-4.2 7.5-9V6z"/><path d="m9 12 2 2 4-4"/>',
 "launch": '<path d="M12 2.5c3 2.2 5 6.2 5 10.5l-5 4-5-4c0-4.3 2-8.3 5-10.5z"/><path d="M12 21.5V17M7 13l-3 2.5 3 1.5M17 13l3 2.5-3 1.5"/><circle cx="12" cy="10" r="1.6"/>',
 "brand": '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.5"/>',
 "impact": '<path d="M12 21s-8-5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 6-8 11-8 11z"/>',
 "letter": '<path d="M3 6h18v12H3z"/><path d="m3 7 9 6 9-6"/>',
}
STEPS = [("internship","实习","INTERNSHIP"),("paper","论文","PAPER"),("competition","竞赛","COMPETITION"),("patent","专利","PATENT"),
         ("product","产品","PRODUCT"),("launch","发布","LAUNCH"),("brand","品牌","BRAND"),("impact","社会","IMPACT"),("letter","推荐","LETTER")]

# ---------- images: generated PNGs -> web JPGs ----------
def jpg(src_png, dst_jpg, width=1400, q=80):
    if not os.path.exists(src_png): return False
    if os.path.exists(dst_jpg) and os.path.getmtime(dst_jpg) >= os.path.getmtime(src_png): return True
    from PIL import Image
    im = Image.open(src_png).convert("RGB")
    im.thumbnail((width, width))
    im.save(dst_jpg, quality=q, optimize=True, progressive=True)
    return True

def webp(src, dst, width=1400, q=80):
    if not os.path.exists(src): return False
    if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src): return True
    from PIL import Image
    im = Image.open(src).convert("RGB"); im.thumbnail((width, width)); im.save(dst, "WEBP", quality=q, method=6)
    return True
def og_image(src, dst):
    """1200x630 share image from a case hero."""
    if not os.path.exists(src): return False
    if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src): return True
    from PIL import Image
    im = Image.open(src).convert("RGB"); w, h = im.size; th = round(w * 630 / 1200)
    im = im.crop((0, (h - th) // 2, w, (h - th) // 2 + th)).resize((1200, 630), Image.LANCZOS)
    im.save(dst, quality=82, optimize=True); return True

# ---------- fonts: inline in the sources (artifact), shared files on the built site ----------
FACES = [("DOUYU", 400, "douyu-400"), ("PuHui", 300, "puhui-300"), ("PuHui", 700, "puhui-700"), ("Outfit", "500 800", "outfit")]
PRELOAD = {"douyu-400", "outfit"}  # the hero headline faces; body faces load with swap so they never compete with the LCP image
def font_ver(fn):
    import hashlib
    p = f"assets/fonts/{fn}.woff2"
    return hashlib.md5(open(p, "rb").read()).hexdigest()[:8] if os.path.exists(p) else "0"
def font_css(root):
    return "".join(f'@font-face{{font-family:"{fam}";font-weight:{wt};font-style:normal;font-display:swap;src:url({root}assets/fonts/{fn}.woff2?v={font_ver(fn)}) format("woff2")}}\n' for fam, wt, fn in FACES)
def externalize_fonts(body, root):
    return re.sub(r"/\*FONTS-START\*/.*?/\*FONTS-END\*/", lambda m: font_css(root), body, flags=re.S)
def font_preloads(root):
    return "".join(f'<link rel="preload" href="{root}assets/fonts/{fn}.woff2?v={font_ver(fn)}" as="font" type="font/woff2" crossorigin>\n' for _, _, fn in FACES if fn in PRELOAD)

# ---------- document skeleton with SEO head ----------
BEACON = ("<script>(function(){try{var E=%s,S=%s,L=localStorage,SS=sessionStorage,q=new URLSearchParams(location.search),u={},K=['source','medium','campaign','content','term'];"
 "K.forEach(function(k){var v=q.get('utm_'+k);if(v)u[k]=v.slice(0,100)});var n=0,v=L.getItem('gs_v');if(!v){v=Math.random().toString(36).slice(2,10)+Date.now().toString(36);L.setItem('gs_v',v);n=1}"
 "var ss=SS.getItem('gs_s');if(!ss){ss=Math.random().toString(36).slice(2,10)+Date.now().toString(36);SS.setItem('gs_s',ss)}"
 "if(u.campaign||u.source){L.setItem('gs_u',JSON.stringify(u));L.setItem('gs_lp',location.pathname);if(!L.getItem('gs_fc'))L.setItem('gs_fc',u.campaign||u.source)}"
 "var a={};try{a=JSON.parse(L.getItem('gs_u')||'{}')}catch(e){}"
 "function send(e,x){var d={s:S,e:e,v:v,ss:ss,p:location.pathname,r:document.referrer,w:innerWidth,l:navigator.language,lp:L.getItem('gs_lp')||location.pathname,fc:L.getItem('gs_fc')||null,n:n};"
 "for(var k in a)d[k]=a[k];if(x)for(var k2 in x)d[k2]=x[k2];var b=JSON.stringify(d);"
 "if(navigator.sendBeacon)navigator.sendBeacon(E,new Blob([b],{type:'application/json'}));else fetch(E,{method:'POST',body:b,headers:{'Content-Type':'application/json'},keepalive:true}).catch(function(){})}"
 "window.gsTrack=send;send('view');"
 "document.addEventListener('click',function(ev){var t=ev.target.closest&&ev.target.closest('a[href$=\"#contact\"],a[href$=\"#signup\"],.btn.y');if(t)send('cta',{t:(t.textContent||'').trim().slice(0,40)})});"
 "var f=document.getElementById('leadForm');if(f){var st=0;f.addEventListener('focusin',function(){if(!st){st=1;send('form_start')}})}"
 "var qr=document.querySelector('.wx img');if(qr&&'IntersectionObserver' in window){var io=new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){send('qr_view');io.disconnect()}})},{threshold:.6});io.observe(qr)}"
 "}catch(e){}})();</script>\n")
def beacon():
    if not GROWTH_ENDPOINT: return ""
    return BEACON % (json.dumps(GROWTH_ENDPOINT), json.dumps(GROWTH_SITE))

def shell(body, *, title, desc, path, root, og, jsonld=None, ogtype="website", robots="index,follow,max-image-preview:large"):
    url = SITE + path
    ld = "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>\n' for j in (jsonld or []))
    return (
        '<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        f'<title>{html.escape(title)}</title>\n'
        f'<meta name="description" content="{html.escape(desc)}">\n'
        f'<link rel="canonical" href="{url}">\n'
        f'<meta name="robots" content="{robots}">\n'
        '<meta name="theme-color" content="#5040bf">\n'
        f'<meta property="og:type" content="{ogtype}">\n<meta property="og:site_name" content="01+ 名校背景提升">\n'
        f'<meta property="og:locale" content="zh_CN">\n<meta property="og:title" content="{html.escape(title)}">\n'
        f'<meta property="og:description" content="{html.escape(desc)}">\n<meta property="og:url" content="{url}">\n'
        f'<meta property="og:image" content="{SITE}/{og}">\n<meta property="og:image:alt" content="{html.escape(title)}">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{html.escape(title)}">\n<meta name="twitter:description" content="{html.escape(desc)}">\n'
        f'<meta name="twitter:image" content="{SITE}/{og}">\n'
        f'<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">\n'
        f'<link rel="icon" href="{root}assets/favicon-32.png" type="image/png" sizes="32x32">\n'
        f'<link rel="apple-touch-icon" href="{root}assets/apple-touch-icon.png">\n'
        + font_preloads(root) + ld +
        '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui}img{max-width:100%}[hidden]{display:none!important}</style>\n'
        '</head>\n<body>\n' + externalize_fonts(body, root) + '\n' + beacon() + '</body>\n</html>\n')

ORG = {"@context":"https://schema.org","@type":"EducationalOrganization","@id":SITE+"/#org","name":"01+ 名校背景提升","alternateName":["01+","01plus","01Plus","01+ 背景提升"],
       "url":SITE,"logo":SITE+"/assets/apple-touch-icon.png","description":"01+ 通过「一个项目 × 多元成果」培养模式，陪伴学员从一个真实项目出发，产出实习、论文、竞赛、专利、产品、发布、品牌、社会影响与推荐信等多元成果，申请世界名校。",
       "address":{"@type":"PostalAddress","streetAddress":"920 Roosevelt, Suite 200","addressLocality":"Irvine","addressRegion":"CA","addressCountry":"US"},
       "founder":{"@type":"Person","name":"孙宇","jobTitle":"创始人 · 计算机系终身教授"},"areaServed":["US","CN","CA"],"sameAs":["https://01plus.ai"],
       "email":"hello@01plus.ai","slogan":"一个项目，多元成果","knowsAbout":["名校背景提升","科研项目辅导","美国大学申请","青少年科创","AI 跨学科项目"]}
SERVICE = {"@context":"https://schema.org","@type":"Service","name":"01+ 名校背景提升","serviceType":"升学背景提升与科研项目辅导","url":SITE+"/#method",
       "provider":{"@id":SITE+"/#org"},"areaServed":["US","CN","CA"],
       "audience":{"@type":"EducationalAudience","educationalRole":"student","audienceType":"6–12 年级学生与大学在读学生"},
       "description":"以一个真实的核心项目为中心，陪伴学员从零到一把项目做实、做深，并围绕它产出实习、论文、竞赛、专利、产品、发布、品牌、社会影响与推荐信等多元成果。",
       "hasOfferCatalog":{"@type":"OfferCatalog","name":"多元成果","itemListElement":[{"@type":"Offer","itemOffered":{"@type":"Service","name":n}} for n in ["实习","论文","竞赛","专利","产品","发布","品牌","社会影响","推荐信"]]}}

# ---------- landing ----------
faq = re.findall(r'<details class="q">\s*<summary>(.*?)</summary>\s*<p>(.*?)</p>', land, re.S)
land_ld = [ORG, SERVICE, {"@context":"https://schema.org","@type":"WebSite","@id":SITE+"/#site","name":"01+ 名校背景提升","alternateName":"01plus","url":SITE,"inLanguage":"zh-CN","publisher":{"@id":SITE+"/#org"}},
           {"@context":"https://schema.org","@type":"ItemList","name":"01+ 学员项目案例","itemListElement":[{"@type":"ListItem","position":i+1,"name":f"{c['project']} · {c['name']} 录取{c['school']}","url":f"{SITE}/case/{c['slug']}.html"} for i,c in enumerate(cases)]}]
if faq:
    land_ld.append({"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":re.sub("<.*?>","",q).strip(),
        "acceptedAnswer":{"@type":"Answer","text":re.sub("<.*?>","",a).strip()}} for q,a in faq]})
# The admissions board, the nine outcomes and the case grid are filled by JS; most crawlers and AI bots don't run it.
# Prerender plain markup into those containers (the page's own script replaces it before first paint).
def _e(x): return html.escape(x, quote=True)
SCHOOLS = json.loads(re.search(r"const SCHOOLS=(\[.*?\]);\n", land, re.S).group(1))
OUTS = re.findall(r"\['([^']+)','([A-Z]+)','[a-z]+'\]", re.search(r"const OUT=(\[.*?\]);", land).group(1))
def prerender(page):
    tiles = "".join(f'<div class="tile"><div class="hd"><div><h3>{_e(sc["n"])}</h3><small>{_e(sc["en"])}</small></div></div><div class="n"><b>{len(sc["p"])}</b>位学生</div><ul>'
                    + "".join(f'<li>{_e(e[0])}<i>{_e(e[1])}{" · " + _e(e[2]) if e[2] else ""}</i></li>' for e in sc["p"]) + '</ul></div>' for sc in SCHOOLS)
    outs = "".join(f'<div class="o"><b>{_e(a)}</b><small>{b}</small></div>' for a, b in OUTS)
    grid = "".join(f'<a class="card" href="case/{c["slug"]}.html"><div class="t"><i>{_e(c["major"])}</i><h3>{_e(c["project"])}</h3><em>{_e(c["name"])} · {_e(c["school"])}</em></div></a>' for c in cases)
    for old, new in (('<div class="tiles" id="tiles"></div>', f'<div class="tiles" id="tiles">{tiles}</div>'),
                     ('<div class="grid" id="outs"></div>', f'<div class="grid" id="outs">{outs}</div>'),
                     ('<div class="grid" id="caseGrid"></div>', f'<div class="grid" id="caseGrid">{grid}</div>')):
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    return page
og_image("assets/hero.jpg", "assets/og-home.jpg") if not os.path.exists("assets/og-home.jpg") else None
jpg("assets/hero.jpg", "assets/hero-720.jpg", width=720, q=80); webp("assets/hero.jpg", "assets/hero.webp", width=1400, q=70); webp("assets/hero.jpg", "assets/hero-720.webp", width=720, q=70)
open("index.html","w",encoding="utf-8").write(shell(prerender(land), title="01+ 名校背景提升 · 一个项目，多元成果",
    desc="01+ 名校背景提升：陪伴学员从一个真实项目出发，产出实习、论文、竞赛、专利、产品、发布、品牌、社会影响与推荐信等多元成果。哈耶普斯麻录取率 20%，Top 30 名校录取率 90%。",
    path="/", root="", og="assets/og-home.jpg", jsonld=land_ld))
print("built index.html")

# ---------- CarveTrack film page ----------
og_image("assets/m-admit.jpg", "assets/og-carvetrack.jpg")
open("case/carvetrack.html","w",encoding="utf-8").write(shell(carve, title="示例项目计划：一个滑雪少年的 30 个月 · 01+",
    desc="以 CarveTrack 多模态滑雪传感器为例，按月展示一个项目如何从一个真实的问题出发，产出实习、产品、竞赛、论文、专利、品牌、社会影响与推荐信，最终叩开名校大门。",
    path="/case/carvetrack.html", root="../", og="assets/og-carvetrack.jpg", ogtype="article",
    jsonld=[{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"首页","item":SITE+"/"},{"@type":"ListItem","position":2,"name":"示例项目计划 · CarveTrack","item":SITE+"/case/carvetrack.html"}]}]))
print("built case/carvetrack.html")

# ---------- case pages ----------
def esc(s): return html.escape(s, quote=True)
def card(c, root):
    return (f'<a class="card" href="{root}case/{c["slug"]}.html"><div class="pic"><img src="{root}assets/cases/{c["slug"]}-cover-720.jpg" srcset="{root}assets/cases/{c["slug"]}-cover-720.jpg 720w, {root}assets/cases/{c["slug"]}-cover.jpg 1400w" sizes="(max-width:860px) 100vw, 33vw" alt="{esc(c["project"])}" loading="lazy" width="1400" height="933"></div>'
            f'<div class="t"><i>{esc(c["major"])}</i><h3>{esc(c["project"])}</h3><em style="--c:{c["color"]}">{esc(c["school"])}</em></div></a>')

for i, c in enumerate(cases):
    for k in ("hero","cover","s1","s2","s3"):
        jpg(f"assets/cases/{c['slug']}-{k}.png", f"assets/cases/{c['slug']}-{k}.jpg")
    og_image(f"assets/cases/{c['slug']}-hero.jpg", f"assets/cases/{c['slug']}-og.jpg")
    src720 = f"assets/cases/{c['slug']}-hero.png"; src720 = src720 if os.path.exists(src720) else f"assets/cases/{c['slug']}-hero.jpg"
    jpg(src720, f"assets/cases/{c['slug']}-hero-720.jpg", width=720, q=78)
    jpg(src720, f"assets/cases/{c['slug']}-hero-1080.jpg", width=1080, q=78)
    for w in (720, 1080, 1400): webp(src720, f"assets/cases/{c['slug']}-hero-{w}.webp", width=w, q=74)
    srccov = f"assets/cases/{c['slug']}-cover.png"; srccov = srccov if os.path.exists(srccov) else f"assets/cases/{c['slug']}-cover.jpg"
    jpg(srccov, f"assets/cases/{c['slug']}-cover-720.jpg", width=720, q=82)
    steps = []
    for n, (key, zh, en) in enumerate(STEPS):
        steps.append(f'<li class="st"><span class="ic"><svg viewBox="0 0 24 24">{ICONS[key]}</svg></span><div><div class="hd"><h3>{zh}</h3><i>{n+1:02d} · {en}</i></div><p>{esc(c["outcomes"][key])}</p></div></li>')
    scenes = []
    for k, zh in (("s1","科研与开发"),("s2","竞赛与展示"),("s3","落地与影响")):
        if os.path.exists(f"assets/cases/{c['slug']}-{k}.jpg"):
            jpg(f"assets/cases/{c['slug']}-{k}.jpg", f"assets/cases/{c['slug']}-{k}-720.jpg", width=720, q=78)
            scenes.append(f'<figure><img src="../assets/cases/{c["slug"]}-{k}-720.jpg" srcset="../assets/cases/{c["slug"]}-{k}-720.jpg 720w, ../assets/cases/{c["slug"]}-{k}.jpg 1400w" sizes="(max-width:860px) 50vw, 300px" alt="{esc(c["project"])} · {zh}" loading="lazy" width="1400" height="933"><figcaption>{zh}</figcaption></figure>')
    stats = "".join(f'<div class="stat"><b>{esc(a)}</b><span>{esc(b)}</span></div>' for a, b in c["stats"])
    nine = "".join(f'<li><span class="ic"><svg viewBox="0 0 24 24">{ICONS[key]}</svg></span>{zh}</li>' for key, zh, en in STEPS)
    outcomes = (f'<div class="hd"><b>9<i>/9</i></b><span>种成果全部达成</span></div><ul class="nine">{nine}</ul>'
                f'<div class="hl"><small>亮点数据</small><div class="row">{stats}</div></div>')
    seals = f'<img src="../assets/logos/{c["logo"]}.png" alt="{esc(c["schoolEn"])}">' + (f'<img src="../assets/logos/{c["logo2"]}.png" alt="">' if c.get("logo2") else "")
    others = "".join(card(cases[(i + d) % len(cases)], "../") for d in (1, 2, 3))
    page = tpl
    for k, v in {
        "FONTS": fonts, "BASE_CSS": base_css, "CTA_CSS": cta_css, "DEFS": defs, "HEAD_LINKS": head_links,
        "PROJECT": esc(c["project"]), "PROJECT_EN": esc(c["en"]), "NAME": esc(c["name"]), "MAJOR": esc(c["major"]), "MAJOR_LABEL": esc(c["major"] + ("" if c["major"].endswith("学院") else "专业")),
        "SCHOOL": esc(c["school"]), "SCHOOL_EN": esc(c["schoolEn"]), "COLOR": c["color"], "SLUG": c["slug"],
        "SUMMARY": esc(c["summary"]), "PROBLEM": esc(c["problem"]), "PROBLEM_TITLE": esc(c.get("problemTitle","从一个真实的问题开始")), "STEPS": "".join(steps), "SCENES": "".join(scenes), "STATS": stats, "OUTCOMES": outcomes,
        "SEALS": seals, "OTHERS": others, "CONTACT": contact_html, "CONTACT_JS": contact_js,
    }.items():
        page = page.replace("{{" + k + "}}", v)
    assert "{{" not in page, re.findall(r"\{\{\w+\}\}", page)[:3]
    title = f"{c['project']} · {c['name']} 录取{c['school']} · 01+ 案例"
    desc = f"{c['name']}，{c['major']}方向，{c['school']}录取。{c['summary'][:70]}…"
    ld = [{"@context":"https://schema.org","@type":"Article","headline":title,"inLanguage":"zh-CN","image":f"{SITE}/assets/cases/{c['slug']}-og.jpg",
           "author":{"@type":"Organization","name":"01+ 名校背景提升"},"publisher":ORG,"description":c["summary"],"mainEntityOfPage":f"{SITE}/case/{c['slug']}.html","datePublished":"2026-10-29","dateModified":CASES_MODIFIED,
           "about":[{"@type":"Thing","name":c["project"]},{"@type":"CollegeOrUniversity","name":c["schoolEn"]}],"keywords":[c["major"],c["school"],"名校背景提升","科研项目","美国大学申请"]},
          {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"首页","item":SITE+"/"},{"@type":"ListItem","position":2,"name":"具体案例","item":SITE+"/#cases"},{"@type":"ListItem","position":3,"name":c["project"],"item":f"{SITE}/case/{c['slug']}.html"}]}]
    open(f"case/{c['slug']}.html","w",encoding="utf-8").write(shell(page, title=title, desc=desc, path=f"/case/{c['slug']}.html", root="../",
        og=f"assets/cases/{c['slug']}-og.jpg", jsonld=ld, ogtype="article"))
print(f"built {len(cases)} case pages")

# ---------- campaign landing pages (paid traffic): go/<slug>.html, noindex, own lead referrer ----------
lp_tpl = open("src/landing-template.html", encoding="utf-8").read()
campaigns = json.load(open("campaigns/campaigns.json", encoding="utf-8"))
SEAL_ROW = [("mit","MIT"),("harvard","Harvard"),("stanford","Stanford"),("yale","Yale"),("princeton","Princeton"),("upenn","UPenn"),("columbia","Columbia"),("caltech","Caltech"),("johns-hopkins","Johns Hopkins")]
os.makedirs("go", exist_ok=True)
for g in campaigns:
    c = next(x for x in cases if x["slug"] == g["case"])
    summ = c["summary"]; cut = summ.find("，", 70); summ = (summ[:cut] + "……") if 0 < cut < len(summ) - 1 and len(summ) > 110 else summ
    page = lp_tpl
    for k, v in {
        "FONTS": fonts, "BASE_CSS": base_css, "CTA_CSS": cta_css, "DEFS": defs, "TITLE": esc(g["title"]),
        "BADGE": esc(g["badge"]), "EYEBROW": esc(g["eyebrow"]), "HEADLINE": g["headline"], "SUB": esc(g["sub"]), "CTA": esc(g["cta"]),
        "AUDIENCE": "".join(f"<li>{esc(a)}</li>" for a in g["audience"]),
        "SEALS": "".join(f'<img src="../assets/logos/{f}.png" alt="{n}" width="48" height="48" loading="lazy">' for f, n in SEAL_ROW),
        "CASE_SLUG": c["slug"], "CASE_PROJECT": esc(c["project"]), "CASE_NAME": esc(c["name"]), "CASE_SCHOOL": esc(c["school"]), "CASE_MAJOR": esc(c["major"]),
        "CASE_COLOR": c["color"], "CASE_SUMMARY": esc(summ), "CASE_STATS": "".join(f"<div><b>{esc(a)}</b><span>{esc(b)}</span></div>" for a, b in c["stats"][:2]),
        "FAQ": "".join(f"<div class=\"q\"><b>{esc(q)}</b><p>{esc(a)}</p></div>" for q, a in g["faq"]),
        "CONTACT": contact_html, "CONTACT_JS": contact_js.replace("referrer:'01plus.ai 官网表单'", f"referrer:'{g['referrer']}'"),
    }.items():
        page = page.replace("{{" + k + "}}", v)
    assert "{{" not in page, re.findall(r"\{\{\w+\}\}", page)[:3]
    assert f"referrer:'{g['referrer']}'" in page
    open(f"go/{g['slug']}.html", "w", encoding="utf-8").write(shell(page, title=g["title"], desc=g["desc"], path=f"/go/{g['slug']}.html", root="../", og="assets/og-home.jpg", robots="noindex,nofollow"))
print(f"built {len(campaigns)} campaign pages")

# ---------- student background form: 01plus.ai/signup, sent to parents before the assessment meeting ----------
su = open("src/signup.html", encoding="utf-8").read()
for k, v in {"FONTS": fonts, "BASE_CSS": base_css, "DEFS": defs, "TITLE": "学生背景信息 · 01+ 名校背景提升"}.items():
    su = su.replace("{{" + k + "}}", v)
assert "{{" not in su, re.findall(r"\{\{\w+\}\}", su)[:3]
assert "referrer:'01plus.ai 背景信息表'" in su
open("signup.html", "w", encoding="utf-8").write(shell(su, title="学生背景信息 · 01+ 名校背景提升",
    desc="01+ 名校背景提升学生背景信息：填写学生的年级、学校、兴趣与经历，顾问会在会面前完成背景评估，准备项目方向建议。",
    path="/signup", root="", og="assets/og-home.jpg", robots="noindex,follow"))
print("built signup.html")

# ---------- 404 ----------
nf = ('<nav class="nav wrap" id="nav"><div class="in"><a class="brand" href="/" aria-label="01+"><svg viewBox="0 0 425.2 425.2"><use href="#mark"/></svg><svg viewBox="0 0 505 312" fill="currentColor"><use href="#word"/></svg></a><a class="btn" href="/#contact">预约咨询</a></div></nav>'
      '<section class="wrap" style="min-height:100svh;display:grid;place-items:center;text-align:center;padding-block:6rem"><div class="in"><div class="eyebrow">404</div>'
      '<h1 style="font-size:clamp(2rem,6vw,4.5rem);margin:.6rem 0 1rem">这一页还没有从 0 走到 1</h1><p style="color:var(--fg-2);margin:0 0 1.8rem">你要找的页面不存在，或已被移动。</p>'
      '<a class="btn p" href="/">回到首页<span class="ar"></span></a></div></section>')
open("404.html","w",encoding="utf-8").write(shell('<style>'+fonts+'\n'+base_css+cta_css+'</style>\n'+defs+nf, title="页面不存在 · 01+", desc="页面不存在。", path="/404.html", root="/", og="assets/og-home.jpg"))
print("built 404.html")

# ---------- sitemap, robots, llms.txt ----------
urls = ["/", "/case/carvetrack.html"] + [f"/case/{c['slug']}.html" for c in cases]
open("sitemap.xml","w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
    "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{git_date('src/index.html') if u=='/' else git_date('src/case-carvetrack.html') if 'carvetrack' in u else CASES_MODIFIED}</lastmod><changefreq>{'weekly' if u=='/' else 'monthly'}</changefreq><priority>{'1.0' if u=='/' else '0.8'}</priority></url>\n" for u in urls) + "</urlset>\n")
AI_BOTS = ["GPTBot","OAI-SearchBot","ChatGPT-User","ClaudeBot","Claude-SearchBot","Claude-User","PerplexityBot","Perplexity-User","Google-Extended","Applebot-Extended","Bytespider","Baiduspider","bingbot","CCBot","Amazonbot","meta-externalagent"]
open("robots.txt","w").write("User-agent: *\nAllow: /\n\n# AI search and answer engines are welcome\n" + "".join(f"User-agent: {b}\n" for b in AI_BOTS) + f"Allow: /\n\nSitemap: {SITE}/sitemap.xml\n")
open("llms.txt","w",encoding="utf-8").write("# 01+ 名校背景提升\n\n> 01+ 通过「一个项目 × 多元成果」培养模式，陪伴学员从一个真实项目出发，产出实习、论文、竞赛、专利、产品、发布、品牌、社会影响与推荐信等多元成果，申请世界名校。总校位于美国加州 Irvine。\n\n"
    "## 核心数据\n- 10+ 年科创项目经验，700+ 位学员\n- 哈耶普斯麻录取率 20%；Top 30 名校录取率 90%；Top 50 名校录取率 100%\n- 2024–2026 录取名单覆盖 32 所院校，见首页\n\n## 方法\n开展调研 → 明确选题 → 制定计划 → 全程陪跑；围绕一个项目持续产出：实习、论文、竞赛、专利、产品、发布、品牌、社会影响、推荐信。\n\n## 案例\n" +
    "".join(f"- [{c['project']} · {c['name']} → {c['school']}]({SITE}/case/{c['slug']}.html)\n" for c in cases) +
    f"- [示例项目计划：CarveTrack 多模态滑雪传感器]({SITE}/case/carvetrack.html)\n\n## 联系\n微信扫码预约免费名校背景规划，获得定制策划书。地址：920 Roosevelt, Suite 200, Irvine, CA。官网 https://01plus.ai\n")
full = open("llms.txt", encoding="utf-8").read().replace("## 案例\n", "## 完整内容\n完整文本见 " + SITE + "/llms-full.txt\n\n## 案例\n")
open("llms.txt", "w", encoding="utf-8").write(full)
strip = lambda x: re.sub("<.*?>", "", x).strip()
ff = ["# 01+ 名校背景提升 · 完整内容\n", f"来源：{SITE} · 更新：{git_date('src/index.html', 'cases/cases.json')}\n",
      "## 录取结果 2024–2026\n" + "".join(f"### {sc['n']}（{sc['en']}）· {len(sc['p'])} 位学生\n" + "".join(f"- {e[0]} · {e[1]}" + (f" · {e[2]}" if e[2] else "") + "\n" for e in sc["p"]) + "\n" for sc in SCHOOLS),
      "## 案例详情\n" + "".join(f"### {c['project']}（{c['en']}）\n学员：{c['name']} · 专业方向：{c['major']} · 录取：{c['school']}（{c['schoolEn']}）\n链接：{SITE}/case/{c['slug']}.html\n\n{c['summary']}\n\n问题：{c['problem']}\n\n" + "".join(f"- {zh}：{c['outcomes'][k]}\n" for k, zh, en in STEPS) + "\n" for c in cases),
      "## 常见问题\n" + "".join(f"### {strip(q)}\n{strip(a)}\n\n" for q, a in faq)]
open("llms-full.txt", "w", encoding="utf-8").write("\n".join(ff))
print("wrote sitemap.xml, robots.txt, llms.txt, llms-full.txt")
