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
GROWTH_ENDPOINT = os.environ.get("GROWTH_ENDPOINT", "https://growth.aira.ventures/api/t")  # own domain: *.vercel.app is unreachable from mainland China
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
contact_js = land[land.index("  const leadForm="):land.index("  const board=")]  # stop before the admissions-board code, which only exists on the landing page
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

def shell(body, *, title, desc, path, root, og, jsonld=None, ogtype="website", robots="index,follow,max-image-preview:large", lang="zh-CN", head=""):
    url = SITE + path
    ld = "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>\n' for j in (jsonld or []))
    return (
        f'<!doctype html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        f'<title>{html.escape(title)}</title>\n'
        f'<meta name="description" content="{html.escape(desc)}">\n'
        f'<link rel="canonical" href="{url}">\n'
        f'<meta name="robots" content="{robots}">\n'
        '<meta name="theme-color" content="#5040bf">\n'
        f'<meta property="og:type" content="{ogtype}">\n<meta property="og:site_name" content="01+ 名校背景提升">\n'
        f'<meta property="og:locale" content="{lang.replace("-","_") if lang!="en" else "en_US"}">\n<meta property="og:title" content="{html.escape(title)}">\n'
        f'<meta property="og:description" content="{html.escape(desc)}">\n<meta property="og:url" content="{url}">\n'
        f'<meta property="og:image" content="{SITE}/{og}">\n<meta property="og:image:alt" content="{html.escape(title)}">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{html.escape(title)}">\n<meta name="twitter:description" content="{html.escape(desc)}">\n'
        f'<meta name="twitter:image" content="{SITE}/{og}">\n'
        f'<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">\n'
        f'<link rel="icon" href="{root}assets/favicon-32.png" type="image/png" sizes="32x32">\n'
        f'<link rel="apple-touch-icon" href="{root}assets/apple-touch-icon.png">\n'
        + head + font_preloads(root) + ld +
        '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui}img{max-width:100%}[hidden]{display:none!important}</style>\n'
        '</head>\n<body>\n' + externalize_fonts(body, root) + '\n' + beacon() + '</body>\n</html>\n')

HREFLANG = f'<link rel="alternate" hreflang="zh-CN" href="{SITE}/">\n<link rel="alternate" hreflang="en" href="{SITE}/en/">\n<link rel="alternate" hreflang="x-default" href="{SITE}/">\n'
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
strip_tags = strip = lambda x: re.sub("<.*?>", "", x).strip()
faq = re.findall(r'<details class="q"[^>]*>\s*<summary>(.*?)</summary>\s*<p>(.*?)</p>', land, re.S)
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
open("index.html","w",encoding="utf-8").write(shell(prerender(land), title="01+ 名校背景提升（01plus）· 高中生科研项目与美本申请背景提升", head=HREFLANG,
    desc="01+ 名校背景提升（01plus）：陪伴 6–12 年级学生从一个真实的科研项目出发，产出实习、论文、竞赛、专利、产品等多元成果，申请美国名校。2024–2026 届学员录取 MIT、哈佛、斯坦福等 32 所院校。总校位于加州 Irvine。",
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

# ---------- document pages: guides, admissions, about, English overview ----------
page_tpl = open("src/page-template.html", encoding="utf-8").read()
def bc(*items):  # breadcrumb JSON-LD from (name, path) pairs
    return {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i+1,"name":n,"item":SITE+u} for i,(n,u) in enumerate(items)]}
def doc_page(out, *, root, title, desc, h1, lead, meta, crumb, body, back=("首页", None), jsonld=None, og="assets/og-home.jpg", ogtype="article", lang="zh-CN", head="", contact=True):
    page = page_tpl
    for k, v in {"FONTS": fonts, "BASE_CSS": base_css, "CTA_CSS": cta_css, "DEFS": defs, "HEAD_LINKS": head_links, "TITLE": esc(title), "ROOT": root or "./",
                 "BACK": back[0], "BACK_HREF": back[1] or (root or "./"), "CRUMB": crumb, "H1": h1, "LEAD": lead, "META": meta, "BODY": body,
                 "CONTACT": (contact_html if root else contact_html.replace('src="../assets/', 'src="assets/')) if contact else "", "CONTACT_JS": contact_js if contact else ""}.items():
        page = page.replace("{{" + k + "}}", v)
    page = page.replace('href="./index.html', 'href="index.html').replace('src="./assets', 'src="assets').replace('href="./', 'href="')
    assert "{{" not in page, re.findall(r"\{\{\w+\}\}", page)[:3]
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    path = "/" + out.replace("index.html", "")
    open(out, "w", encoding="utf-8").write(shell(page, title=title, desc=desc, path=path, root=root, og=og, jsonld=jsonld, ogtype=ogtype, lang=lang, head=head))
    return path
def faq_ld(pairs): return {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in pairs]}
def case_cards(slugs, root):
    by = {c["slug"]: c for c in cases}
    return '<ul class="cards">' + "".join(f'<li><a href="{root}case/{s}.html"><b>{esc(by[s]["project"])}</b><span>{esc(by[s]["name"])} · {esc(by[s]["major"])} · 录取{esc(by[s]["school"])}</span></a></li>' for s in slugs) + '</ul>'
DOC_URLS = []

# guides: guides/<slug>.html = one JSON comment line (title, h1, desc, lead, faq, cases, order) + the article body
guides = []
for fn in sorted(os.listdir("guides")):
    raw = open(f"guides/{fn}", encoding="utf-8").read()
    m = re.match(r"<!--(\{.*?\})-->\n", raw, re.S)
    g = json.loads(m.group(1)); g["slug"] = fn[:-5]; g["body"] = raw[m.end():]; g["updated"] = git_date(f"guides/{fn}")
    g["published"] = os.popen(f"git log --diff-filter=A --format=%cs -- guides/{fn}").read().split()[-1:] or [TODAY]; g["published"] = g["published"][0]
    guides.append(g)
# data piece: the admissions list analysed by field and by what the students built (numbers come from the list itself)
_P = [(e[0], e[1], e[2], sc["n"]) for sc in SCHOOLS for e in sc["p"]]
_F = [("计算机与数据", ["计算机科学","数据科学","人工智能","网络安全","软件工程"]), ("工程", ["生物医学工程","电气工程","机械工程","电子工程","工程","机器人"]),
      ("自然科学与数学", ["生物学","化学","数学","物理学","神经科学","应用数学"]), ("商科与经济", ["商学","经济学","金融","经济金融","金融数学"])]
_rows, _rest = [], [e for e in _P]
for name, ms in _F:
    hit = [e for e in _P if e[2] in ms]; _rest = [e for e in _rest if e not in hit]
    _rows.append((name, hit))
_rows.append(("人文社科、艺术与其他", _rest))
_pct = lambda n: f"{round(100 * n / len(_P))}%"
_built = sum(1 for e in _P if re.search("平台|系统|应用|工具|助手|游戏|智能体|手套|机械臂|机器人|设备|网站", e[0]))
_biz = [e for e in _P if e[2] in _F[3][1]]
_top = sorted(SCHOOLS, key=lambda sc: -len(sc["p"]))[:5]
_an_lead = f"我们把 01+ 学员 2024–2026 届的 {len(_P)} 条录取记录按专业方向和项目内容做了统计。三个结论：{_pct(len(_rows[0][1]))} 的录取集中在计算机与数据方向，其余近七成来自工程、自然科学、商科与经济等方向；{_pct(_built)} 的项目是一个做出来的产品或系统，而不是一份报告；申请商科和经济的学生，同样是用一个真实的技术或运营项目来证明自己。"
guides.append({"order": 8, "cat": "选择", "slug": "admissions-analysis", "updated": git_date("src/index.html"), "published": "2026-12-01",
    "title": f"{len(_P)} 条名校录取记录的统计：学员申请什么专业，做了什么项目", "h1": f"{len(_P)} 条名校录取记录里，学员都做了什么项目？",
    "desc": f"01+ 对 2024–2026 届 {len(_P)} 条录取记录的统计：{len(SCHOOLS)} 所院校、{len(set(e[2] for e in _P if e[2]))} 个专业方向。按领域的分布、项目的共同特征，以及商科学生做什么项目。",
    "lead": _an_lead, "cases": ["task-platform", "street-medicine", "peer-support"],
    "faq": [["这些数字是怎么统计的？", f"全部来自 01+ 官网公布的 2024–2026 届录取名单，共 {len(_P)} 条记录、{len(SCHOOLS)} 所院校。同一位学员被多所学校录取时按多条记录计算。专业方向按学员申请的方向归入五个领域。"],
            ["是不是只有想学计算机的学生才适合做项目？", f"不是。计算机与数据方向占 {_pct(len(_rows[0][1]))}，其余来自工程、自然科学、商科与经济、人文社科等方向。项目的形式会随方向变化，方法是相同的。"],
            ["完整的名单在哪里看？", "在本站的录取结果页，按学校和专业方向列出了每一条记录对应的项目。"]],
    "body": ('<div class="key"><p><b>一句话：</b>不同专业的学生，都是用一个做出来的真实项目来说明自己，只是项目的形式不同。</p></div>'
        '<h2>按领域的分布</h2><div class="tw"><table><tr><th>领域</th><th>录取记录</th><th>占比</th><th>项目举例</th></tr>'
        + "".join(f'<tr><td>{n}</td><td>{len(h)}</td><td>{_pct(len(h))}</td><td>{esc("、".join(x[0] for x in h[:3]))}</td></tr>' for n, h in _rows) + '</table></div>'
        f'<p>名单一共覆盖 {len(set(e[2] for e in _P if e[2]))} 个具体的专业方向。记录最多的五所学校是：' + "、".join(f'{sc["n"]}（{len(sc["p"])}）' for sc in _top) + '。</p>'
        f'<h2>项目的共同特征：做出来的东西</h2><p>{len(_P)} 个项目里，有 {_built} 个（{_pct(_built)}）从名称就能看出是一个可以运行、可以被使用的成果：平台、系统、应用、工具或硬件装置。这和「写一篇综述」或「参加一次夏校」是不同性质的经历：它有使用者，有可以演示的结果，也更容易延伸出论文、竞赛和专利。</p>'
        f'<h2>商科和经济方向的学生做什么</h2><p>申请商科与经济方向的 {len(_biz)} 条记录，对应的项目包括：' + esc("、".join(dict.fromkeys(x[0] for x in _biz[:8]))) + '。它们的共同点是从一个真实的经营或社会问题出发，做出一个可以使用的产品。</p>'
        '<h2>这对选题意味着什么</h2><ul><li><b>方向不设限。</b>无论想读什么专业，都可以找到一个能做出来的项目。</li><li><b>先想清楚谁会用。</b>有使用者的项目，才有数据、反馈和故事。</li><li><b>做出来再谈成果。</b>论文、竞赛、专利都是从一个完成的项目延伸出来的。</li></ul>'
        '<p>完整名单见<a href="../admissions.html">录取结果</a>，选题方法见<a href="choosing-a-research-project.html">高中生科研项目怎么选</a>。</p>')})
guides.sort(key=lambda g: g["order"])
# hub sections, in reading order; every guide names one of them in its "cat"
GCATS = [("入门", "先弄清楚", "背景提升是什么，一个项目还是多项活动，以及每个年级、每个月该做什么。"),
         ("项目", "选题与做项目", "选什么项目、不同方向怎么做，以及用 AI 工具时的边界。"),
         ("成果", "成果与申请材料", "论文、竞赛、专利，以及怎样把它们写进活动列表。"),
         ("选择", "判断与数据", "怎样判断一家机构，以及 01+ 学员录取记录的统计。")]
assert all(g.get("cat") in [c[0] for c in GCATS] for g in guides), [g["slug"] for g in guides if g.get("cat") not in [c[0] for c in GCATS]]
for g in guides:
    others = ([o for o in guides if o is not g and o["cat"] == g["cat"]] + [o for o in guides if o["cat"] != g["cat"]])[:6]
    body = (g["body"]
        + '<h2>相关案例</h2>' + case_cards(g["cases"], "../")
        + '<h2>常见问题</h2>' + "".join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in g["faq"])
        + '<h2>继续阅读</h2><ul class="cards">' + "".join(f'<li><a href="{o["slug"]}.html"><b>{esc(o["h1"])}</b></a></li>' for o in others) + '</ul>'
        + f'<p>全部 {len(guides)} 篇见<a href="./">升学指南</a>。</p>')
    url = f"/guide/{g['slug']}.html"
    ld = [{"@context":"https://schema.org","@type":"Article","headline":g["title"],"description":g["desc"],"inLanguage":"zh-CN","image":SITE+"/assets/og-home.jpg",
           "author":{"@id":SITE+"/#org"},"publisher":ORG,"mainEntityOfPage":SITE+url,"datePublished":g["published"],"dateModified":g["updated"]},
          faq_ld(g["faq"]), bc(("首页","/"),("升学指南","/guide/"),(g["h1"],url))]
    DOC_URLS.append((doc_page(f"guide/{g['slug']}.html", root="../", title=g["title"] + " · 01+", desc=g["desc"], h1=esc(g["h1"]), lead=esc(g["lead"]),
        meta=f'<span>01+ 名校背景提升 教研团队</span><span>更新于 {g["updated"]}</span>', crumb='<a href="../">首页</a> › <a href="./">升学指南</a>', back=("升学指南", "./"), body=body, jsonld=ld), g["updated"]))
gdesc = "01+ 升学指南：用问答的方式讲清楚美本申请背景提升的关键问题，包括背景提升是什么、申请时间线、科研项目怎么选、计算机与 AI 方向的项目、论文发表、科创竞赛、专利申请，以及活动列表怎么写。"
DOC_URLS.append((doc_page("guide/index.html", root="../", title="升学指南：美本申请背景提升的关键问题 · 01+", desc=gdesc, h1="升学指南", lead=esc(gdesc.split("：",1)[1]),
    meta=f'<span>共 {len(guides)} 篇</span><span>更新于 {max(g["updated"] for g in guides)}</span>', crumb='<a href="../">首页</a>', ogtype="website",
    body="".join(f'<h2 id="{dict(入门="start", 项目="projects", 成果="results", 选择="choosing")[k]}">{t}</h2><p>{d}</p><ul class="cards">' + "".join(f'<li><a href="{g["slug"]}.html"><b>{esc(g["h1"])}</b><span>{esc(g["desc"])}</span></a></li>' for g in guides if g["cat"] == k) + '</ul>' for k, t, d in GCATS),
    jsonld=[{"@context":"https://schema.org","@type":"CollectionPage","name":"01+ 升学指南","url":SITE+"/guide/","inLanguage":"zh-CN","hasPart":[{"@type":"Article","headline":g["title"],"url":f"{SITE}/guide/{g['slug']}.html"} for g in guides]}, bc(("首页","/"),("升学指南","/guide/"))]), max(g["updated"] for g in guides)))
print(f"built {len(guides)} guides + index")

# admissions: the full 2024–2026 list, by school and by major
N_ST = sum(len(sc["p"]) for sc in SCHOOLS); HOME_MOD = git_date("src/index.html")
majors = {}
for sc in SCHOOLS:
    for e in sc["p"]:
        if e[2]: majors.setdefault(e[2], []).append((e[0], e[1], sc["n"]))
mj = sorted(majors.items(), key=lambda kv: -len(kv[1]))
adm_body = (f'<div class="key"><p><b>概览：</b>2024–2026 届，01+ 学员共 {N_ST} 人次被 {len(SCHOOLS)} 所院校录取。下面按学校列出每位学员的核心项目与专业方向，学员仅以英文名呈现。</p></div>'
    '<h2>按学校</h2>' + "".join(f'<section class="school"><h3>{esc(sc["n"])}<small>{esc(sc["en"])} · {len(sc["p"])} 位学生</small></h3><ul>'
        + "".join(f'<li>{esc(e[0])} <i>· {esc(e[1])}{" · " + esc(e[2]) if e[2] else ""}</i></li>' for e in sc["p"]) + '</ul></section>' for sc in SCHOOLS)
    + '<h2>按专业方向</h2><div class="tw"><table><tr><th>专业方向</th><th>人次</th><th>项目举例</th></tr>'
    + "".join(f'<tr><td>{esc(m)}</td><td>{len(v)}</td><td>{esc("、".join(x[0] for x in v[:3]))}</td></tr>' for m, v in mj) + '</table></div>'
    + '<h2>看项目是怎样做出来的</h2>' + case_cards([c["slug"] for c in cases[:6]], ""))
adesc = f"01+ 名校背景提升 2024–2026 届录取结果：{N_ST} 人次被 MIT、哈佛、斯坦福、耶鲁、普林斯顿等 {len(SCHOOLS)} 所院校录取。按学校和专业方向列出每位学员的核心项目。"
DOC_URLS.append((doc_page("admissions.html", root="", title="录取结果 2024–2026：32 所院校录取名单与学员项目 · 01+".replace("32", str(len(SCHOOLS))), desc=adesc, h1="录取结果 2024–2026",
    lead=f"01+ 学员 2024–2026 届的完整录取名单：{len(SCHOOLS)} 所院校，{N_ST} 人次。每一条都对应一个学员自己做出来的核心项目。",
    meta=f'<span>01+ 名校背景提升</span><span>更新于 {HOME_MOD}</span>', crumb='<a href="./">首页</a>', body=adm_body, ogtype="website",
    jsonld=[{"@context":"https://schema.org","@type":"ItemList","name":"01+ 2024–2026 届录取院校","numberOfItems":len(SCHOOLS),"itemListElement":[{"@type":"ListItem","position":i+1,"name":f"{sc['n']}（{sc['en']}）· {len(sc['p'])} 位学生"} for i,sc in enumerate(SCHOOLS)]}, bc(("首页","/"),("录取结果","/admissions.html"))]), HOME_MOD))
print("built admissions.html")

# about: who 01+ is, the method, the founder (text taken from the landing page so the two never drift)
f_quote = re.sub("<.*?>", "", re.search(r'<blockquote class="reveal">(.*?)</blockquote>', land, re.S).group(1)).strip()
f_roles = [re.sub("<.*?>", "", x).strip() for x in re.findall(r"<li[^>]*>(.*?)</li>", re.search(r'<div class="who reveal">.*?</ul>', land, re.S).group(0))]
faq_by = {strip_tags(q): strip_tags(a) for q, a in faq}
about_body = ('<h2>01+ 是什么</h2><p>' + esc(faq_by["01+ 名校背景提升是什么？"]) + '</p>'
    '<h2>方法：一个项目 × 多元成果</h2><p>' + esc(faq_by["「一个项目 × 多元成果」具体怎么做？"]) + '</p>'
    '<div class="tw"><table><tr><th>步骤</th><th>做什么</th></tr><tr><td>开展调研</td><td>系统收集与分析资料，深入理解一个真实问题，为选题打下扎实依据。</td></tr><tr><td>明确选题</td><td>基于目标、专业方向与调研结果，确定清晰、合理、可行的项目方向。</td></tr><tr><td>制定计划</td><td>分阶段的实施计划与里程碑，明确时间节点与任务，确保项目持续推进、真正落地。</td></tr><tr><td>全程陪跑</td><td>从想法到成果的整个过程，导师全程指导，全面提升创新力、执行力与领导力。</td></tr></table></div>'
    '<p>九类成果：' + "、".join(zh for _, zh, _ in STEPS) + '。</p>'
    '<h2>创始人</h2><div class="who"><img src="assets/founder.jpg" alt="孙宇教授" width="300" height="300" loading="lazy"><div><h3>孙宇 教授</h3><p>“' + esc(f_quote) + '”</p></div></div><ul>' + "".join(f"<li>{esc(r)}</li>" for r in f_roles) + '</ul>'
    '<h2>适合谁</h2><p>' + esc(faq_by["适合哪些阶段的学生？"]) + '</p>'
    f'<h2>结果</h2><p>2024–2026 届，01+ 学员共 {N_ST} 人次被 {len(SCHOOLS)} 所院校录取，完整名单见<a href="admissions.html">录取结果</a>。每位学员的项目过程见<a href="./#cases">案例</a>。</p>'
    '<h2>名称与联系方式</h2><ul><li>全称：01+ 名校背景提升；英文与域名写法：01plus（01plus.ai）。</li><li>总校：美国加州 Irvine。</li><li>邮箱：hello@01plus.ai</li><li>预约咨询：在本页底部留下信息，或微信扫码联系顾问。</li></ul>')
PERSON = {"@context":"https://schema.org","@type":"Person","@id":SITE+"/about.html#founder","name":"孙宇","alternateName":"Yu Sun","jobTitle":"01+ 创始人","image":SITE+"/assets/founder.jpg","worksFor":{"@id":SITE+"/#org"},"description":"；".join(f_roles)}
abdesc = "关于 01+ 名校背景提升（01plus）：总校位于美国加州 Irvine，采用「一个项目 × 多元成果」培养模式，由孙宇教授创办，陪伴学生从一个真实项目出发申请世界名校。"
DOC_URLS.append((doc_page("about.html", root="", title="关于 01+ 名校背景提升（01plus）：机构、方法与创始人", desc=abdesc, h1="关于 01+ 名校背景提升",
    lead="01+（01plus）是一家专注名校申请背景提升的教育机构，总校位于美国加州 Irvine。我们陪伴学生把一个真实的项目做实、做深，并围绕它产出多元成果。",
    meta=f'<span>01+ 名校背景提升</span><span>更新于 {HOME_MOD}</span>', crumb='<a href="./">首页</a>', body=about_body, ogtype="website",
    jsonld=[{"@context":"https://schema.org","@type":"AboutPage","name":"关于 01+ 名校背景提升","url":SITE+"/about.html","inLanguage":"zh-CN","about":{"@id":SITE+"/#org"}}, PERSON, bc(("首页","/"),("关于 01+","/about.html"))]), HOME_MOD))
print("built about.html")

# English overview (one page; the cases themselves stay in Chinese)
en = open("src/en.html", encoding="utf-8").read()
en_cases = '<ul class="cards">' + "".join(f'<li><a href="../case/{c["slug"]}.html" hreflang="zh-CN"><b>{esc(c["en"])}</b><span>{esc(c["name"])} · admitted to {esc(c["schoolEn"])}</span></a></li>' for c in cases) + '</ul>'
en_schools = ", ".join(f'{sc["en"]} ({len(sc["p"])})' for sc in SCHOOLS)
en = en.replace("{{N_ST}}", str(N_ST)).replace("{{N_SCH}}", str(len(SCHOOLS))).replace("{{CASES}}", en_cases).replace("{{SCHOOLS}}", esc(en_schools))
em = re.match(r"<!--(\{.*?\})-->\n", en, re.S); ej = json.loads(em.group(1)); en = en[em.end():]
ej = {k: v.replace("{{N_ST}}", str(N_ST)).replace("{{N_SCH}}", str(len(SCHOOLS))) if isinstance(v, str) else v for k, v in ej.items()}
en_ld = [dict(ORG, description=ej["desc"]), faq_ld(ej["faq"]), {"@context":"https://schema.org","@type":"WebPage","name":ej["title"],"url":SITE+"/en/","inLanguage":"en","about":{"@id":SITE+"/#org"}}]
en_body = en + '<h2>Questions</h2>' + "".join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in ej["faq"])
doc_page("en/index.html", root="../", title=ej["title"], desc=ej["desc"], h1=esc(ej["h1"]), lead=esc(ej["lead"]), meta=f'<span>01+ (01plus)</span><span>Updated {git_date("src/en.html")}</span>',
    crumb='<a href="../" hreflang="zh-CN">中文首页</a>', back=("中文", "../"), body=en_body, jsonld=en_ld, ogtype="website", lang="en", head=HREFLANG.replace(f'href="{SITE}/">\n<link rel="alternate" hreflang="en"', f'href="{SITE}/">\n<link rel="alternate" hreflang="en"'), contact=False)
_p = open("en/index.html", encoding="utf-8").read()
for a, b in (("预约咨询", "Contact"), ("快速导航", "Links"), ("我们的方法", "Method"), (">案例<", ">Cases<"), (">录取结果<", ">Admissions<"), (">升学指南<", ">Guides (Chinese)<"), (">关于 01+<", ">About (Chinese)<"),
             ("名校背景提升 · <span style=\"white-space:nowrap\">一个项目，多元成果</span>", "One project, many outcomes"), ("<p>以真实项目为核心的名校背景提升：AI X 跨学科，硬核成绩，真实定制，全程陪跑</p>", "<p>Project-based background building for selective college admissions.</p>"), ("© 2026 01+ 名校背景提升", "© 2026 01+ (01plus)")):
    _p = _p.replace(a, b)
open("en/index.html", "w", encoding="utf-8").write(_p)
DOC_URLS.append(("/en/", git_date("src/en.html")))
print("built en/index.html")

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
    "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{git_date('src/index.html') if u=='/' else git_date('src/case-carvetrack.html') if 'carvetrack' in u else CASES_MODIFIED}</lastmod><changefreq>{'weekly' if u=='/' else 'monthly'}</changefreq><priority>{'1.0' if u=='/' else '0.8'}</priority></url>\n" for u in urls)
    + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>\n" for u, d in DOC_URLS) + "</urlset>\n")
AI_BOTS = ["GPTBot","OAI-SearchBot","ChatGPT-User","ClaudeBot","Claude-SearchBot","Claude-User","PerplexityBot","Perplexity-User","Google-Extended","Applebot-Extended","Bytespider","Baiduspider","bingbot","CCBot","Amazonbot","meta-externalagent"]
open("robots.txt","w").write("User-agent: *\nAllow: /\n\n# AI search and answer engines are welcome\n" + "".join(f"User-agent: {b}\n" for b in AI_BOTS) + f"Allow: /\n\nSitemap: {SITE}/sitemap.xml\n")
open("llms.txt","w",encoding="utf-8").write("# 01+ 名校背景提升\n\n> 01+ 通过「一个项目 × 多元成果」培养模式，陪伴学员从一个真实项目出发，产出实习、论文、竞赛、专利、产品、发布、品牌、社会影响与推荐信等多元成果，申请世界名校。总校位于美国加州 Irvine。\n\n"
    "## 核心数据\n- 10+ 年科创项目经验，700+ 位学员\n- 哈耶普斯麻录取率 20%；Top 30 名校录取率 90%；Top 50 名校录取率 100%\n- 2024–2026 录取名单覆盖 32 所院校，见首页\n\n## 方法\n开展调研 → 明确选题 → 制定计划 → 全程陪跑；围绕一个项目持续产出：实习、论文、竞赛、专利、产品、发布、品牌、社会影响、推荐信。\n\n## 案例\n" +
    "".join(f"- [{c['project']} · {c['name']} → {c['school']}]({SITE}/case/{c['slug']}.html)\n" for c in cases) +
    f"- [示例项目计划：CarveTrack 多模态滑雪传感器]({SITE}/case/carvetrack.html)\n\n## 联系\n微信扫码预约免费名校背景规划，获得定制策划书。地址：920 Roosevelt, Suite 200, Irvine, CA。官网 https://01plus.ai\n")
full = open("llms.txt", encoding="utf-8").read().replace("## 案例\n", "## 完整内容\n完整文本见 " + SITE + "/llms-full.txt\n\n## 主要页面\n"
    + f"- [录取结果 2024–2026]({SITE}/admissions.html)\n- [关于 01+ 与创始人]({SITE}/about.html)\n- [English overview]({SITE}/en/)\n\n## 升学指南\n"
    + "".join(f"- [{g['h1']}]({SITE}/guide/{g['slug']}.html)：{g['desc']}\n" for g in guides) + "\n## 案例\n")
open("llms.txt", "w", encoding="utf-8").write(full)
ff = ["# 01+ 名校背景提升 · 完整内容\n", f"来源：{SITE} · 更新：{git_date('src/index.html', 'cases/cases.json')}\n",
      "## 录取结果 2024–2026\n" + "".join(f"### {sc['n']}（{sc['en']}）· {len(sc['p'])} 位学生\n" + "".join(f"- {e[0]} · {e[1]}" + (f" · {e[2]}" if e[2] else "") + "\n" for e in sc["p"]) + "\n" for sc in SCHOOLS),
      "## 案例详情\n" + "".join(f"### {c['project']}（{c['en']}）\n学员：{c['name']} · 专业方向：{c['major']} · 录取：{c['school']}（{c['schoolEn']}）\n链接：{SITE}/case/{c['slug']}.html\n\n{c['summary']}\n\n问题：{c['problem']}\n\n" + "".join(f"- {zh}：{c['outcomes'][k]}\n" for k, zh, en in STEPS) + "\n" for c in cases),
      "## 常见问题\n" + "".join(f"### {strip(q)}\n{strip(a)}\n\n" for q, a in faq),
      "## 升学指南\n" + "".join(f"### {g['h1']}\n链接：{SITE}/guide/{g['slug']}.html\n\n{g['lead']}\n\n" + re.sub(r"\n{3,}", "\n\n", re.sub(r"<(h2|h3)>", "\n#### ", re.sub(r"</(p|li|h2|h3|tr|div)>", "\n", g["body"])).replace("</td><td>", " | ").replace("</th><th>", " | ")).replace("<li>", "- ") .strip() + "\n\n" for g in guides)]
ff[-1] = re.sub(r"<[^>]+>", "", ff[-1])
open("llms-full.txt", "w", encoding="utf-8").write("\n".join(ff))
print("wrote sitemap.xml, robots.txt, llms.txt, llms-full.txt")
