#!/usr/bin/env python3
"""Static site generator for the packing-machine export inquiry website.

    python3 build.py            -> ./dist      (production: clean URLs, upload to your host)
    python3 build.py --preview  -> ./preview   (links point to index.html, for local/file preview)
"""
import os, sys, json, shutil, html, re, struct, zlib
from config import SITE
from data import CATEGORIES, PRODUCTS, APPLICATIONS, GLOBAL_FAQ, POSTS

PREVIEW = "--preview" in sys.argv
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "preview" if PREVIEW else "dist")
B = SITE["brand"]
D = SITE["domain"].rstrip("/")
E = html.escape
def has(v): return bool(v) and "[" not in str(v)
EMAIL = SITE["email"] if has(SITE["email"]) else ""
LEGAL = SITE["legal_name"] if has(SITE["legal_name"]) else SITE["brand"]
CONTACT_TXT = (f"email {EMAIL}, " if EMAIL else "") + f"WhatsApp {SITE['phone']}"

def email_off(fragment):
    """Stop Cloudflare Email Address Obfuscation rewriting this HTML into /cdn-cgi/ links.

    Cloudflare leaves emails in <head>, JSON-LD <script>, and most attributes alone,
    but rewrites visible addresses and mailto: hrefs. Those rewritten hrefs are
    /cdn-cgi/l/email-protection#… ; crawlers drop the fragment and request
    /cdn-cgi/l/email-protection, which 404s. Wrapping with Cloudflare's documented
    comments keeps the real mailto: link in the HTML Ahrefs and other bots fetch.
    """
    return f"<!--email_off-->{fragment}<!--/email_off-->"

def email_link():
    if not EMAIL:
        return ""
    return email_off(f'<a href="mailto:{E(EMAIL)}">{E(EMAIL)}</a>')

CAT = {c["slug"]: c for c in CATEGORIES}
PROD = {p["slug"]: p for p in PRODUCTS}
SITEMAP = []

IMG_SIZES = {}
try:
    from PIL import Image
    for f in os.listdir(os.path.join(ROOT, "assets", "img")):
        with Image.open(os.path.join(ROOT, "assets", "img", f)) as im:
            IMG_SIZES[f.rsplit(".", 1)[0]] = im.size
except Exception:
    pass

# ---------------------------------------------------------------- helpers
def url(path):
    """absolute canonical URL for a site path like 'products/x/'"""
    return D + "/" + path.lstrip("/")

class Page:
    def __init__(self, path):
        self.path = path.strip("/")                  # '' for home, 'products/x' etc.
        self.depth = 0 if self.path == "" else self.path.count("/") + 1
    def rel(self, target):
        """relative link from this page to target site path"""
        target = target.strip("/")
        up = "../" * self.depth
        if target == "":
            return (up or "./") + ("index.html" if PREVIEW else "")
        if "." in target.split("/")[-1]:             # a file
            return up + target
        return up + target + ("/index.html" if PREVIEW else "/")

def img_tag(pg, name, alt, cls="", eager=False, sizes=None):
    if not name:
        return '<div class="noimg">Factory photo coming soon<small>Request real running video</small></div>'
    w, h = IMG_SIZES.get(name, (800, 800))
    load = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    return f'<img src="{pg.rel("assets/img/"+name+".webp")}" alt="{E(alt)}" width="{w}" height="{h}" {load} class="{cls}">'

def wa_link(topic):
    from urllib.parse import quote
    return f"https://wa.me/{SITE['whatsapp']}?text=" + quote(f"Hello {B}, I'm interested in: {topic}. Please send me details and price.")

def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "</script>"

ORG_ID = D + "/#organization"
LOGO_URL = url("assets/logo.png")
# build_txt() draws this file at 512×512. Google's logo guidance asks for at least 112×112.
LOGO_PX = 512

def org_ld():
    """Organization node shared by every page (same @id).

    Only verified facts from config.py are included. The registered legal name,
    street address, email and social profiles are still placeholders, so legalName,
    PostalAddress, email and sameAs are omitted rather than published half-filled.
    A country-only PostalAddress is an incomplete address and is not a substitute.
    """
    contact = {"@type": "ContactPoint", "contactType": "sales", "telephone": SITE["phone"],
               "url": D + "/contact/", "availableLanguage": ["English", "Chinese"],
               "areaServed": "Worldwide"}
    if has(SITE["email"]):
        contact["email"] = SITE["email"]
    o = {"@type": ["Organization", "Manufacturer"], "@id": ORG_ID, "name": B, "url": D + "/",
         "logo": {"@type": "ImageObject", "url": LOGO_URL, "contentUrl": LOGO_URL,
                  "width": LOGO_PX, "height": LOGO_PX},
         "image": LOGO_URL, "telephone": SITE["phone"], "contactPoint": contact,
         "description": f"{B} designs and manufactures automatic packing machines and complete packaging lines for powder, granules, liquids and solid products.",
         "areaServed": "Worldwide",
         "knowsAbout": ["packing machine", "vertical form fill seal machine", "multihead weigher", "stick pack machine", "sachet packing machine", "premade pouch packing machine", "flow wrap machine", "filling and capping line"]}
    # legalName is only for a registered name that differs from the brand.
    if has(SITE["legal_name"]) and SITE["legal_name"] != B:
        o["legalName"] = SITE["legal_name"]
    if has(SITE["address"]):
        o["address"] = {"@type": "PostalAddress", "streetAddress": SITE["address"], "addressLocality": SITE["city"],
                        "addressRegion": SITE["region"], "postalCode": SITE["postal"], "addressCountry": SITE["country"]}
    if has(SITE["email"]):
        o["email"] = SITE["email"]
    if has(SITE["founded"]):
        o["foundingDate"] = SITE["founded"]
    same = [v for v in SITE["social"].values() if v]
    if same:
        o["sameAs"] = same
    return o

def product_model_ld(p, full=False):
    """Datasheet for one machine family. Not a Google Product snippet.

    Google product snippets require @type Product plus offers (a real numeric
    price), review, or aggregateRating. This catalogue is quote-only: there is
    no public price, and price 0 would mean the machine is free. Reviews and
    ratings are not published. Google does not treat schema.org subtypes as
    Product snippets unless Product is also declared, so the node is a
    ProductModel (a vendor specification) and never a Product.
    """
    path = "products/" + p["slug"] + "/"
    node = {"@type": "ProductModel", "@id": url(path) + "#product", "name": p["name"],
            "description": p["lead"], "sku": p["models"], "mpn": p["models"], "model": p["models"],
            "material": p.get("material", "SUS304 stainless steel (SUS316L optional)"),
            "category": CAT[p["cat"]]["name"], "brand": {"@type": "Brand", "name": B},
            "manufacturer": {"@id": ORG_ID}, "url": url(path)}
    imgs = ([p["img"]] + list(p.get("gallery") or [])) if p.get("img") else []
    if not full:
        imgs = imgs[:1]
    if imgs:
        node["image"] = [url("assets/img/" + n + ".webp") for n in imgs]
    if full:
        props = [{"@type": "PropertyValue", "name": k, "value": v} for k, v in p["facts"]]
        if not any(k.lower() in ("material", "contact parts") for k, _ in p["facts"]):
            props.append({"@type": "PropertyValue", "name": "Material", "value": p.get("material", "SUS304 / SUS316L stainless steel")})
        props.append({"@type": "PropertyValue", "name": "Warranty", "value": "18-month machine warranty (wear parts excluded) with lifetime technical support"})
        node["additionalProperty"] = props
    return node

def model_list_item(p, i):
    return {"@type": "ListItem", "position": i + 1, "name": p["name"],
            "url": url("products/" + p["slug"] + "/"), "item": product_model_ld(p)}

def crumbs_ld(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": url(p)} for i, (n, p) in enumerate(items)]}

def crumbs_html(pg, items):
    lis = []
    for i, (n, p) in enumerate(items):
        if i == len(items) - 1:
            lis.append(f'<li aria-current="page">{E(n)}</li>')
        else:
            lis.append(f'<li><a href="{pg.rel(p)}">{E(n)}</a></li>')
    return f'<nav class="crumbs wrap" aria-label="Breadcrumb"><ol>{"".join(lis)}</ol></nav>'

def faq_ld(faqs):
    return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}

def faq_html(faqs):
    return "".join(f'<details class="faq"><summary>{E(q)}</summary><div class="a"><p>{E(a)}</p></div></details>' for q, a in faqs)

LOGO_SVG = '<svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true"><rect width="34" height="34" rx="7" fill="#e4572e"/><path d="M9 10h16v4H9zM9 16h10v4H9zM9 22h16v4H9z" fill="#fff"/></svg>'
WA_SVG = '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 3C9 3 3.3 8.6 3.3 15.6c0 2.4.7 4.7 1.9 6.7L3 29l6.9-2.2c1.9 1 4 1.6 6.1 1.6 7 0 12.7-5.7 12.7-12.7S23 3 16 3zm0 23.1c-2 0-3.9-.6-5.5-1.6l-.4-.2-4.1 1.3 1.3-4-.3-.4c-1.1-1.7-1.7-3.6-1.7-5.6C5.3 9.8 10.1 5 16 5s10.6 4.8 10.6 10.6S21.9 26.1 16 26.1zm5.8-7.9c-.3-.2-1.9-.9-2.2-1-.3-.1-.5-.2-.7.2-.2.3-.8 1-1 1.2-.2.2-.4.2-.7.1-.3-.2-1.3-.5-2.5-1.6-.9-.8-1.6-1.8-1.7-2.1-.2-.3 0-.5.1-.6l.5-.6c.2-.2.2-.3.3-.5.1-.2 0-.4 0-.6l-1-2.4c-.3-.6-.5-.5-.7-.5h-.6c-.2 0-.6.1-.9.4-.3.3-1.2 1.1-1.2 2.8s1.2 3.2 1.4 3.5c.2.2 2.4 3.6 5.7 5 .8.4 1.4.6 1.9.7.8.3 1.5.2 2.1.1.6-.1 1.9-.8 2.2-1.5.3-.7.3-1.4.2-1.5-.1-.1-.3-.2-.6-.4z"/></svg>'
# Brand icons (Simple Icons paths, CC0). Fill comes from CSS (.social svg).
FB_SVG = '<svg width="22" height="22" viewBox="0 0 24 24" fill="#dfe6eb" aria-hidden="true"><path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/></svg>'
YT_SVG = '<svg width="22" height="22" viewBox="0 0 24 24" fill="#dfe6eb" aria-hidden="true"><path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>'
TT_SVG = '<svg width="22" height="22" viewBox="0 0 24 24" fill="#dfe6eb" aria-hidden="true"><path d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"/></svg>'
LI_SVG = '<svg width="22" height="22" viewBox="0 0 24 24" fill="#dfe6eb" aria-hidden="true"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/></svg>'
SOCIAL_ICONS = (("facebook", "Facebook", FB_SVG), ("youtube", "YouTube", YT_SVG), ("tiktok", "TikTok", TT_SVG), ("linkedin", "LinkedIn", LI_SVG))

def social_html():
    """Visible footer social icons. Only channels with a URL in config show up."""
    out = []
    for key, label, icon in SOCIAL_ICONS:
        url = SITE["social"].get(key)
        if url:
            out.append(f'<a href="{E(url)}" target="_blank" rel="noopener" aria-label="{label}">{icon}</a>')
    return f'<div class="social" style="display:flex;gap:16px;margin-top:18px">{"".join(out)}</div>' if out else ""

CORE_NAV_LINKS = [
    ("All Packing Machines", "products"),
    ("Vertical Form Fill Seal Machine", "products/vertical-form-fill-seal-packing-machine"),
    ("Multi-function Vertical Snack Packer", "products/vffs-multihead-weigher-packing-machine"),
    ("Full-auto Coffee Powder Sealing Machine", "products/auger-powder-vertical-packing-machine"),
    ("Vertical Sachet Liquid Packaging Machine", "products/liquid-paste-vertical-packing-machine"),
    ("Automated Pouch Packaging Equipment", "products/premade-pouch-packing-machine"),
    ("Multi-Lane Stick Pack Machine", "products/multi-lane-stick-pack-machine"),
    ("Multi-Lane 4-Side Seal Sachet Machine", "products/multi-lane-4-side-seal-powder-packing-machine"),
    ("Single-Lane Sachet Powder Machine", "products/single-lane-sachet-powder-packing-machine"),
    ("Horizontal Flow Wrap Machine", "products/horizontal-flow-wrap-machine"),
    ("Liquid & Sauce Filling Capping Line", "products/liquid-filling-capping-line"),
    ("Granule & Powder Jar Filling Line", "products/granule-jar-filling-line"),
    ("Nicotine Pouch Packing Machine", "products/nicotine-pouch-packing-machine"),
    ("Piston Liquid & Paste Filler", "products/piston-liquid-paste-filling-machine"),
    ("Round Bottle Labeling Machine", "products/round-bottle-labeling-machine"),
    ("Automatic Screw Capper", "products/automatic-screw-capping-machine"),
    ("Date Coding Machines", "products/date-coding-marking-machine"),
    ("Fully Automatic Granule Packaging Machine", "products/25kg-granule-bagging-line"),
    ("Check Weigher Machine & Auxiliaries", "products/packing-machine-auxiliary-equipment"),
]

def header(pg, active=""):
    nav = [("Products", "products"), ("Applications", "applications"), ("About", "about"), ("Blog", "blog"), ("FAQ", "faq"), ("Contact", "contact")]
    sub_lis = "".join(f'<li><a href="{pg.rel(target)}">{E(label)}</a></li>' for label, target in CORE_NAV_LINKS)
    lis_parts = []
    for n, p in nav:
        cur = ' aria-current="page"' if active == p else ""
        if p == "products":
            lis_parts.append(f'<li class="has-sub"><a href="{pg.rel(p)}"{cur}>{n}</a><ul class="subnav" aria-label="Packing machine models">{sub_lis}</ul></li>')
        else:
            lis_parts.append(f'<li><a href="{pg.rel(p)}"{cur}>{n}</a></li>')
    lis = "".join(lis_parts)
    return f'''<a class="skip" href="#main">Skip to content</a>
<div class="topbar"><div class="wrap"><span>Factory-direct packing machines · Free sample testing</span>{email_link()}<a href="https://wa.me/{SITE["whatsapp"]}" rel="nofollow">WhatsApp {E(SITE["phone"])}</a></div></div>
<header class="site"><div class="wrap">
<a class="logo" href="{pg.rel("")}" aria-label="{E(B)} home">{LOGO_SVG}<span>{E(B)}</span></a>
<button class="menu-btn" aria-expanded="false" aria-controls="mainnav" onclick="var n=document.getElementById('mainnav');var o=n.classList.toggle('open');this.setAttribute('aria-expanded',o)">Menu</button>
<nav class="main" id="mainnav" aria-label="Main"><ul>{lis}<li><a class="btn btn-primary" href="{pg.rel("contact")}#quote">Get a Quote</a></li></ul></nav>
</div></header>'''

def footer(pg, topic="your packing machine"):
    cats = "".join(f'<li><a href="{pg.rel("products/"+c["slug"])}">{E(c["short"])}</a></li>' for c in CATEGORIES)
    machines = "".join(f'<li><a href="{pg.rel(target)}">{E(label)}</a></li>' for label, target in CORE_NAV_LINKS[1:])
    apps = "".join(f'<li><a href="{pg.rel("applications/"+a["slug"])}">{E(a["name"])}</a></li>' for a in APPLICATIONS)
    return f'''<footer class="site"><div class="wrap"><div class="fgrid">
<div><a class="logo" href="{pg.rel("")}" style="color:#fff">{LOGO_SVG}<span>{E(B)}</span></a>
<p style="margin-top:14px">{E(SITE["tagline"])} — powder, granule, liquid and solid product packing, from single machines to turnkey lines.</p>
<address style="font-style:normal">{E(LEGAL)}<br>{E(SITE["address"])+"<br>" if has(SITE["address"]) else "China<br>"}
{f'Email: {email_link()}<br>' if EMAIL else ""}Tel / WhatsApp: <a href="tel:{SITE["phone"].replace(" ","")}">{E(SITE["phone"])}</a>{"<br>WeChat: "+E(SITE["wechat"]) if has(SITE["wechat"]) else ""}</address>{social_html()}</div>
<div><h3>Categories</h3><ul><li><a href="{pg.rel("products")}">All Packing Machines</a></li>{cats}</ul></div>
<div><h3>Core Machines</h3><ul>{machines}</ul></div>
<div><h3>Applications</h3><ul>{apps}</ul></div>
<div><h3>Company</h3><ul><li><a href="{pg.rel("about")}">About us</a></li><li><a href="{pg.rel("faq")}">FAQ</a></li><li><a href="{pg.rel("blog")}">Buying guides</a></li><li><a href="{pg.rel("contact")}">Contact &amp; quote</a></li><li><a href="{pg.rel("privacy-policy")}">Privacy policy</a></li><li><a href="{pg.rel("sitemap.xml")}">Sitemap</a></li></ul></div>
</div><div class="legal"><span>© 2026 {E(LEGAL)}. All rights reserved.</span><span>Made in China · Exported worldwide</span></div></div></footer>
<a class="wa" href="{wa_link(topic)}" aria-label="Chat on WhatsApp" rel="nofollow" data-track="whatsapp_float">{WA_SVG}</a>
<nav class="mbar" aria-label="Quick contact"><a class="mb-wa" href="{wa_link(topic)}" rel="nofollow" data-track="whatsapp_bar">{WA_SVG}<span>WhatsApp</span></a><a class="mb-q" href="#quote" data-track="quote_bar">Get a Quote</a></nav>'''

def quote_form(pg, product="", heading="Get a free quote & machine recommendation"):
    opts = "".join(f'<option{" selected" if p["name"] == product else ""}>{E(p["name"])}</option>' for p in PRODUCTS)
    return f'''<div class="quote" id="quote"><h2>{E(heading)}</h2>
<p>Tell us your product, pack weight and speed. An engineer replies within 24 hours with a recommended configuration, layout and price. Free product testing with video.</p>
<form class="inq" method="POST" action="{SITE["form_endpoint"] or "#"}" data-wa="{SITE["whatsapp"]}" data-endpoint="{"1" if has(SITE["form_endpoint"]) else ""}">
<label>Your name *<input name="name" required autocomplete="name"></label>
<label>Email<input type="email" name="email" autocomplete="email" inputmode="email" aria-describedby="contact-hint"></label>
<label>WhatsApp / phone<input type="tel" name="phone" autocomplete="tel" inputmode="tel" aria-describedby="contact-hint"></label>
<label>Country *<input name="country" required autocomplete="country-name"></label>
<p class="full hint" id="contact-hint">Please enter an email address or a WhatsApp / phone number — we need at least one so we can reply.</p>
<label class="full">Machine of interest<select name="machine"><option value="">Not sure — please recommend</option>{opts}</select></label>
<label>Product to pack *<input name="product" required placeholder="e.g. coffee powder, peanuts, ketchup"></label>
<label>Weight / volume per pack<input name="pack_weight" placeholder="e.g. 10 g, 500 g, 1 kg, 30 ml"></label>
<label>Required speed<input name="speed" placeholder="e.g. 40 bags/min or 20,000 bags/day"></label>
<label>Pack type<select name="pack_type"><option value="">Select…</option><option>Stick pack</option><option>Sachet (3/4-side seal)</option><option>Pillow bag (back seal)</option><option>Gusset / stand-up bag from film</option><option>Premade zipper / doypack pouch</option><option>Flat-bottom pouch</option><option>Spout pouch</option><option>Bottle / jar / can</option><option>20–30 kg bag</option><option>Flow-wrapped item</option><option>Not sure</option></select></label>
<label class="full">Voltage &amp; other requirements<textarea name="message" rows="4" placeholder="Voltage (e.g. 220V 1-phase / 380V 3-phase 50Hz), bag size, budget, delivery date, photos link…"></textarea></label>
<input class="hp" name="_gotcha" tabindex="-1" autocomplete="off" aria-hidden="true">
<input type="hidden" name="page" value="">
<div class="full"><button class="btn btn-primary" type="submit">{"Send inquiry" if has(SITE["form_endpoint"]) else "Send inquiry via WhatsApp"}</button> <small>&nbsp;We reply within 24 h. Your data is only used to answer your inquiry.</small></div>
<div class="form-msg" role="status" aria-live="polite"></div>
</form></div>'''

# Inquiry submit:
# - form_endpoint empty, or the POST fails → WhatsApp with the inquiry text (existing fallback).
# - form_endpoint set and the POST succeeds → confirm in place. /thank-you/ stays the noindex
#   page a form host can redirect to once an endpoint is configured. No endpoint is invented here.
# - f.reset() restores hidden inputs to the HTML default (page starts as ""), so the page URL
#   is stored as defaultValue and written back after a successful reset for a second submit.
# gtag() runs only when window.gtag is a function, so an empty ga4_id cannot throw.
FORM_JS = r"""<script>
function track(name, params){
 if(typeof window.gtag==='function') window.gtag('event', name, params||{});
}
document.querySelectorAll('form.inq').forEach(function(f){
 f.page.defaultValue=location.href;
 f.page.value=location.href;
 function clearContactError(){
  var msg=f.querySelector('.form-msg');
  msg.textContent=''; msg.className='form-msg';
  f.email.classList.remove('is-invalid'); f.phone.classList.remove('is-invalid');
  f.email.removeAttribute('aria-invalid'); f.phone.removeAttribute('aria-invalid');
 }
 f.addEventListener('input',function(){
  if(!f.querySelector('.form-msg').classList.contains('is-error')) return;
  if(f.email.value.trim()||f.phone.value.trim()) clearContactError();
 });
 f.addEventListener('submit',function(e){
  e.preventDefault(); if(f._gotcha.value) return;
  var msg=f.querySelector('.form-msg'), email=f.email.value.trim(), phone=f.phone.value.trim();
  f.email.value=email; f.phone.value=phone;
  if(!email && !phone){
   msg.className='form-msg is-error';
   msg.textContent='Please enter an email address or a WhatsApp / phone number so we can reply.';
   f.email.classList.add('is-invalid'); f.phone.classList.add('is-invalid');
   f.email.setAttribute('aria-invalid','true'); f.phone.setAttribute('aria-invalid','true');
   f.email.focus();
   return;
  }
  clearContactError();
  f.page.value=location.href;
  var d=new FormData(f);
  var toWA=function(){var lab={name:'Name',email:'Email',phone:'Phone',country:'Country',machine:'Machine',product:'Product',pack_weight:'Pack weight',speed:'Speed',pack_type:'Pack type',message:'Notes',page:'Page'};
    var t='Hello, I would like a quote.\n';d.forEach(function(v,k){if(v&&lab[k])t+=lab[k]+': '+v+'\n'});
    msg.textContent='Opening WhatsApp… If nothing happens, message us at +'+f.dataset.wa+'.';
    track('generate_lead',{method:'whatsapp'});
    window.location.href='https://wa.me/'+f.dataset.wa+'?text='+encodeURIComponent(t);};
  var fallback=toWA;
  if(!f.dataset.endpoint){toWA();return;}
  msg.textContent='Sending…';
  fetch(f.action,{method:'POST',body:d,headers:{'Accept':'application/json'}}).then(function(r){
   if(r.ok){msg.textContent='Thank you! We will reply within 24 hours.';f.reset();
     f.page.value=location.href;
     track('generate_lead');}
   else{fallback();}}).catch(fallback);
 });
});
document.addEventListener('click',function(e){
 var t=e.target, a=t.closest?t.closest('a'):null; if(!a) return;
 if(a.href&&a.href.indexOf('wa.me/')>-1){track('whatsapp_click',{link_location:a.dataset.track||'inline'});}
 else if(a.getAttribute('href')&&a.getAttribute('href').indexOf('#quote')>-1){track('quote_cta_click',{link_location:a.dataset.track||'inline'});}});
document.querySelectorAll('.thumbs button').forEach(function(b){b.addEventListener('click',function(){
 var m=document.querySelector('.p-media .main img');m.src=b.dataset.src;m.alt=b.dataset.alt;
 document.querySelectorAll('.thumbs button').forEach(function(x){x.setAttribute('aria-pressed',x===b)});});});
document.addEventListener('click',function(e){
 var q=e.target.closest?e.target.closest('[data-quote-machine]'):null; if(!q) return;
 var sel=document.querySelector('form.inq select[name="machine"]'); if(!sel) return;
 var val=q.dataset.quoteMachine;
 for(var i=0;i<sel.options.length;i++){if(sel.options[i].text===val||sel.options[i].value===val){sel.selectedIndex=i;break;}}
});
if(window.matchMedia&&window.matchMedia('(max-width:960px)').matches){
 document.querySelectorAll('details.side-box[data-side="apps"]').forEach(function(d){d.removeAttribute('open');});
}
(function(){
 var grid=document.getElementById('cat-grid'); if(!grid) return;
 var cards=Array.prototype.slice.call(grid.querySelectorAll('.pcard')), total=cards.length;
 var qInput=document.getElementById('cat-q'), form=document.getElementById('cat-search-form');
 var sortSel=document.getElementById('cat-sort'), countEl=document.getElementById('cat-count');
 var emptyEl=document.getElementById('cat-empty'), chips=document.querySelectorAll('.cat-chips .chip');
 var activeTag='all';
 function applyCatalog(){
  var raw=(qInput?qInput.value:'').trim().toLowerCase();
  var tokens=raw?raw.split(/\s+/):[];
  var visible=0;
  cards.forEach(function(c){
   var tags=(c.dataset.tags||'').split(' ');
   var tagOk=activeTag==='all'||tags.indexOf(activeTag)>-1;
   var hay=c.dataset.search||'';
   var textOk=tokens.every(function(t){return hay.indexOf(t)>-1;});
   var show=tagOk&&textOk;
   c.classList.toggle('is-hidden',!show);
   if(show) visible++;
  });
  if(countEl) countEl.textContent='Showing '+visible+' of '+total+' machines';
  if(emptyEl) emptyEl.hidden=visible>0;
 }
 function sortCatalog(){
  var mode=sortSel?sortSel.value:'featured';
  var sorted=cards.slice().sort(function(a,b){
   if(mode==='name') return a.dataset.name.localeCompare(b.dataset.name);
   if(mode==='cat') return a.dataset.catName.localeCompare(b.dataset.catName)||(Number(a.dataset.order)-Number(b.dataset.order));
   return Number(a.dataset.order)-Number(b.dataset.order);
  });
  sorted.forEach(function(c){grid.appendChild(c);});
 }
 function resetCatalog(){
  if(qInput) qInput.value='';
  activeTag='all';
  chips.forEach(function(ch){ch.classList.toggle('is-active',ch.dataset.filter==='all');});
  if(sortSel){sortSel.value='featured';sortCatalog();}
  applyCatalog();
 }
 if(form) form.addEventListener('submit',function(e){e.preventDefault();applyCatalog();});
 if(qInput) qInput.addEventListener('input',applyCatalog);
 if(sortSel) sortSel.addEventListener('change',sortCatalog);
 chips.forEach(function(ch){ch.addEventListener('click',function(){
  activeTag=ch.dataset.filter||'all';
  chips.forEach(function(x){x.classList.toggle('is-active',x===ch);});
  applyCatalog();
 });});
 var r1=document.getElementById('cat-reset'), r2=document.getElementById('cat-empty-reset');
 if(r1) r1.addEventListener('click',resetCatalog);
 if(r2) r2.addEventListener('click',resetCatalog);
})();
</script>"""

def layout(pg, title, desc, body, schema=None, active="", og_img="fl-cover", og_type="website", noindex=False, canonical=True):
    canon = url(pg.path + "/" if pg.path else "")
    parts = title.split(" | ")
    while len(" | ".join(parts)) > 60 and len(parts) > 2:
        parts.pop(-2)                      # drop middle segment (e.g. model list) first
    if len(" | ".join(parts)) > 60 and len(parts) == 2:
        parts = parts[:1]                  # then drop the brand suffix
    title = " | ".join(parts)
    ga = ""
    if SITE["ga4_id"]:
        ga = f'<script async src="https://www.googletagmanager.com/gtag/js?id={SITE["ga4_id"]}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag("js",new Date());gtag("config","{SITE["ga4_id"]}");</script>'
    ver = ""
    if SITE["gsc_verification"]: ver += f'<meta name="google-site-verification" content="{SITE["gsc_verification"]}">'
    if SITE["bing_verification"]: ver += f'<meta name="msvalidate.01" content="{SITE["bing_verification"]}">'
    graph = [org_ld()] + (schema or [])
    sch = ld({"@context": "https://schema.org", "@graph": graph})
    robots = "noindex,follow" if noindex else "index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    if not noindex:
        SITEMAP.append((canon, og_img))
    # 404.html is served for missing URLs, so a canonical (or og:url) of /404/ is itself a 404.
    if canonical:
        canon_tags = f'<link rel="canonical" href="{canon}">\n<link rel="alternate" hreflang="en" href="{canon}">\n<link rel="alternate" hreflang="x-default" href="{canon}">\n'
        og_url = f'<meta property="og:url" content="{canon}">'
    else:
        canon_tags = ""
        og_url = ""
    icons = f'''<link rel="icon" href="{pg.rel("favicon.ico")}" sizes="16x16 32x32 48x48">
<link rel="icon" href="{pg.rel("assets/favicon.svg")}" type="image/svg+xml">
<link rel="apple-touch-icon" href="{pg.rel("apple-touch-icon.png")}" sizes="180x180">'''
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<meta name="robots" content="{robots}">
{canon_tags}<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="{E(B)}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">
{og_url}<meta property="og:image" content="{url("assets/img/"+og_img+".webp")}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#1d3346">
{ver}
{icons}
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{pg.rel("assets/style.css")}?v={SITE["lastmod"]}">
{sch}
{ga}
</head>
<body>
{header(pg, active)}
<main id="main">
{body}
</main>
{footer(pg, title.split(" | ")[0])}
{FORM_JS}
</body>
</html>'''

def write(pg, content):
    d = os.path.join(OUT, pg.path)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
        f.write(content)

def product_card(pg, p):
    return f'''<a class="card" href="{pg.rel("products/"+p["slug"])}"><div class="ph">{img_tag(pg, p["img"], p["name"])}</div>
<div class="bd"><span class="tag">{E(CAT[p["cat"]]["short"])}</span><h3>{E(p["short"])}</h3><p>{E(p["lead"])}</p><span class="more">View specs →</span></div></a>'''

def _product_filter_tags(p):
    text = f'{p["slug"]} {p["cat"]} {p["name"]} {p["applications"]}'.lower()
    tags = []
    if any(k in text for k in ("powder", "flour", "coffee", "spice", "protein", "nicotine", "snus")):
        tags.append("powder")
    if any(k in text for k in ("granule", "snack", "weigher", "sugar", "nut", "chip", "stick", "nicotine", "snus")):
        tags.append("granule")
    if any(k in text for k in ("liquid", "sauce", "paste", "ketchup", "honey", "oil", "juice", "vinegar")):
        tags.append("liquid")
    if "flow-wrap" in p["slug"] or any(k in text for k in ("bakery", "bread", "candy", "biscuit")):
        tags.append("solid")
    if p["cat"] == "filling-capping-lines":
        tags.append("filling")
    if p["cat"] in ("labeling-machines", "capping-sealing-machines"):
        tags.append("finish")
    if p["cat"] in ("coding-end-of-line-machines", "weighing-bagging-auxiliary-equipment"):
        tags.append("aux")
    return " ".join(tags)

def catalog_card(pg, p, idx):
    specs = "".join(f'<li><strong>{E(k)}:</strong> {E(v)}</li>' for k, v in p.get("facts", [])[:2])
    search_hay = f'{p["name"]} {p["short"]} {p["models"]} {p["applications"]} {CAT[p["cat"]]["name"]}'.lower()
    return f'''<article class="card pcard" data-order="{idx}" data-cat="{E(p["cat"])}" data-cat-name="{E(CAT[p["cat"]]["short"])}" data-name="{E(p["short"].lower())}" data-tags="{E(_product_filter_tags(p))}" data-search="{E(search_hay)}"><a class="ph" href="{pg.rel("products/"+p["slug"])}">{img_tag(pg, p["img"], p["name"])}</a>
<div class="bd"><div class="pcard-top"><span class="tag">{E(CAT[p["cat"]]["short"])}</span><span class="pcard-model">{E(p["models"])}</span></div>
<h3><a href="{pg.rel("products/"+p["slug"])}">{E(p["short"])}</a></h3>
<ul class="pcard-specs">{specs}</ul>
<div class="pcard-actions"><a class="more" style="margin-top:0;padding-top:0" href="{pg.rel("products/"+p["slug"])}">View specs →</a><a class="btn-mini" href="#quote" data-quote-machine="{E(p["name"])}">Get quote</a></div></div></article>'''

def catalog_sidebar(pg, active_cat=""):
    all_cur = ' aria-current="page"' if not active_cat else ""
    cat_lis = [f'<li><a href="{pg.rel("products")}"{all_cur}><span>All Packing Machines</span><span class="cnt">{len(PRODUCTS)}</span></a></li>']
    for c in CATEGORIES:
        cnt = sum(1 for p in PRODUCTS if p["cat"] == c["slug"])
        cur = ' aria-current="page"' if active_cat == c["slug"] else ""
        cat_lis.append(f'<li><a href="{pg.rel("products/"+c["slug"])}"{cur}><span>{E(c["short"])}</span><span class="cnt">{cnt}</span></a></li>')
    app_map = {a["slug"]: a for a in APPLICATIONS}
    side_apps = ["food-packaging-line", "powder-packing-solutions", "snack-granule-packing-solutions",
                 "liquid-sauce-packing-solutions", "protein-powder-packing-solutions", "ketchup-sauce-sachet-packing-solutions"]
    app_lis = "".join(f'<li><a href="{pg.rel("applications/"+s)}"><span>{E(app_map[s]["name"])}</span></a></li>' for s in side_apps if s in app_map)
    app_lis += f'<li><a href="{pg.rel("applications")}"><span>All Applications →</span></a></li>'
    return f'''<aside class="cat-side" aria-label="Product catalog navigation">
<details class="side-box" open data-side="cats"><summary>Product Categories</summary><ul class="side-list">{"".join(cat_lis)}</ul></details>
<details class="side-box" open data-side="apps"><summary>Popular Solutions</summary><ul class="side-list">{app_lis}</ul></details>
<div class="side-box"><div class="side-cta"><h3>Need a recommendation?</h3><p>Send your product, pack weight and speed for a 24 h quote &amp; free sample test video.</p><a class="btn btn-primary" href="#quote">Get a Free Quote</a><a class="btn btn-ghost" href="{wa_link("Packing machine recommendation")}" rel="nofollow" data-track="whatsapp_sidebar">WhatsApp Us</a></div></div>
</aside>'''

HOME_CAT_LINKS = {
    "multi-lane-sachet-stick-pack-machines": [
        ("multi-lane 4-side seal powder sachet machine", "products/multi-lane-4-side-seal-powder-packing-machine"),
        ("multi-lane stick pack machine", "products/multi-lane-stick-pack-machine"),
        ("nicotine pouch packing machine", "products/nicotine-pouch-packing-machine"),
    ],
    "vertical-form-fill-seal-machines": [
        ("vertical form fill seal machine", "products/vertical-form-fill-seal-packing-machine"),
        ("full-auto coffee powder sealing machine", "products/auger-powder-vertical-packing-machine"),
        ("vertical sachet liquid packaging machine", "products/liquid-paste-vertical-packing-machine"),
        ("multi-function vertical snack packer", "products/vffs-multihead-weigher-packing-machine"),
    ],
    "premade-pouch-packing-machines": [
        ("automated pouch packaging equipment", "products/premade-pouch-packing-machine"),
    ],
    "flow-wrap-pillow-packing-machines": [
        ("horizontal flow wrap machine", "products/horizontal-flow-wrap-machine"),
    ],
    "filling-capping-lines": [
        ("piston liquid & paste filler", "products/piston-liquid-paste-filling-machine"),
        ("servo auger powder filler", "products/auger-powder-filling-machine"),
        ("liquid bottle filling and capping line", "products/liquid-filling-capping-line"),
    ],
    "weighing-bagging-auxiliary-equipment": [
        ("fully automatic granule packaging machine", "products/25kg-granule-bagging-line"),
        ("check weigher machine", "products/packing-machine-auxiliary-equipment"),
    ],
    "labeling-machines": [
        ("round bottle labeling machine", "products/round-bottle-labeling-machine"),
        ("flat & double-side labeller", "products/flat-double-side-labeling-machine"),
        ("shrink sleeve labeling machine", "products/shrink-sleeve-labeling-machine"),
    ],
    "capping-sealing-machines": [
        ("automatic screw capper", "products/automatic-screw-capping-machine"),
        ("induction foil sealer", "products/induction-foil-sealing-machine"),
        ("band & can sealing machine", "products/continuous-band-can-sealing-machine"),
    ],
    "coding-end-of-line-machines": [
        ("date coding machines", "products/date-coding-marking-machine"),
        ("carton erector & case sealer", "products/carton-erector-sealing-machine"),
    ],
}

HOME_APP_LINKS = {
    "powder-packing-solutions": [
        ("full-auto coffee powder sealing machine", "products/auger-powder-vertical-packing-machine"),
        ("multi-lane 4-side seal sachet machine", "products/multi-lane-4-side-seal-powder-packing-machine"),
    ],
    "snack-granule-packing-solutions": [
        ("multi-function vertical snack packer", "products/vffs-multihead-weigher-packing-machine"),
        ("vertical granule sealing equipment", "products/vertical-form-fill-seal-packing-machine"),
    ],
    "liquid-sauce-packing-solutions": [
        ("vertical sachet liquid packaging machine", "products/liquid-paste-vertical-packing-machine"),
        ("liquid filling and capping line", "products/liquid-filling-capping-line"),
    ],
    "bakery-candy-flow-wrap-solutions": [
        ("horizontal flow wrap machine", "products/horizontal-flow-wrap-machine"),
        ("check weigher machine", "products/packing-machine-auxiliary-equipment"),
    ],
    "frozen-food-packing-solutions": [
        ("multi-function vertical snack packer", "products/vffs-multihead-weigher-packing-machine"),
        ("vertical form fill seal machine", "products/vertical-form-fill-seal-packing-machine"),
    ],
    "coffee-milk-tea-stick-packing-solutions": [
        ("multi-lane stick pack machine", "products/multi-lane-stick-pack-machine"),
        ("automated pouch packaging equipment", "products/premade-pouch-packing-machine"),
    ],
    "spice-seasoning-powder-packing-solutions": [
        ("single-lane sachet powder machine", "products/single-lane-sachet-powder-packing-machine"),
        ("full-auto coffee powder sealing machine", "products/auger-powder-vertical-packing-machine"),
    ],
    "chips-snack-packing-solutions": [
        ("multi-function vertical snack packer", "products/vffs-multihead-weigher-packing-machine"),
        ("check weigher machine", "products/packing-machine-auxiliary-equipment"),
    ],
    "sugar-stick-sachet-packing-solutions": [
        ("multi-lane stick pack machine", "products/multi-lane-stick-pack-machine"),
        ("fully automatic granule packaging machine", "products/25kg-granule-bagging-line"),
    ],
    "protein-powder-packing-solutions": [
        ("full-auto coffee powder sealing machine", "products/auger-powder-vertical-packing-machine"),
        ("automated pouch packaging equipment", "products/premade-pouch-packing-machine"),
    ],
    "ketchup-sauce-sachet-packing-solutions": [
        ("vertical sachet liquid packaging machine", "products/liquid-paste-vertical-packing-machine"),
        ("liquid filling and capping line", "products/liquid-filling-capping-line"),
    ],
    "food-packaging-line": [
        ("vertical form fill seal system", "products/vertical-form-fill-seal-packing-machine"),
        ("check weigher machine", "products/packing-machine-auxiliary-equipment"),
    ],
    "nicotine-pouch-packing-solutions": [
        ("nicotine pouch packing machine", "products/nicotine-pouch-packing-machine"),
        ("round bottle labeling machine", "products/round-bottle-labeling-machine"),
    ],
}

def trust_bar():
    return '<ul class="trust-bar" aria-label="Key buyer assurances"><li>Free sample test with video</li><li>110 / 220 / 380–440 V (50/60 Hz)</li><li>SUS304 / SUS316L build</li><li>18-month warranty · 24 h quote</li></ul>'

def _inline_links(pg, items):
    return " · ".join(f'<a href="{pg.rel(target)}">{E(label)}</a>' for label, target in items)

# ---------------------------------------------------------------- pages
def build_home():
    pg = Page("")
    cats = "".join(f'''<article class="card"><a class="ph" href="{pg.rel("products/"+c["slug"])}">{img_tag(pg, c["img"], c["name"])}</a>
<div class="bd"><h3><a href="{pg.rel("products/"+c["slug"])}">{E(c["short"])}</a></h3><p>{E(c["summary"])}</p><p class="card-links"><strong>Core models:</strong> {_inline_links(pg, HOME_CAT_LINKS[c["slug"]])}</p><a class="more" href="{pg.rel("products/"+c["slug"])}">Explore →</a></div></article>''' for c in CATEGORIES)
    apps = "".join(f'''<article class="card"><div class="bd"><h3><a href="{pg.rel("applications/"+a["slug"])}">{E(a["name"])}</a></h3><p>{E(a["lead"])}</p><p class="card-links"><strong>Recommended:</strong> {_inline_links(pg, HOME_APP_LINKS.get(a["slug"], [(PROD[s]["short"].lower(), "products/" + s) for s in a["products"][:2]]))}</p><a class="more" href="{pg.rel("applications/"+a["slug"])}">See solutions →</a></div></article>''' for a in APPLICATIONS)
    featured_slugs = [
        "vertical-form-fill-seal-packing-machine",
        "auger-powder-vertical-packing-machine",
        "liquid-paste-vertical-packing-machine",
        "vffs-multihead-weigher-packing-machine",
        "premade-pouch-packing-machine",
        "packing-machine-auxiliary-equipment",
    ]
    featured_cards = "".join(product_card(pg, PROD[s]) for s in featured_slugs)
    v = PROD["multi-lane-4-side-seal-powder-packing-machine"]["video"]
    faqs = GLOBAL_FAQ[:5]
    body = f'''
<section class="hero"><div class="wrap">
<div><span class="eyebrow">Packing machine manufacturer · China</span>
<h1>Automatic Packing Machines &amp; Turnkey Packaging Lines</h1>
<p class="lead">{E(B)} builds <a href="{pg.rel("products")}">automatic packing machines</a>, <a href="{pg.rel("products/vertical-form-fill-seal-packing-machine")}">vertical form fill seal system</a> units and complete <a href="{pg.rel("applications/food-packaging-line")}">food packaging line</a> systems — plus stick-pack, sachet, <a href="{pg.rel("products/premade-pouch-packing-machine")}">automated pouch packaging equipment</a>, flow-wrap and <a href="{pg.rel("products/packing-machine-auxiliary-equipment")}">check weigher machine</a> modules — tested with your product before shipment.</p>
<div class="cta-row"><a class="btn btn-primary" href="#quote">Get a free quote in 24 h</a><a class="btn btn-ghost" href="{pg.rel("products")}">Browse machines</a></div>
<ul class="ticks"><li>Free sample test with video</li><li>SUS304 / 316L food-grade build</li><li>Voltage built to your country</li><li>18-month warranty &amp; on-site installation</li></ul>
</div>
<div class="hero-img">{img_tag(pg, "fl-cover", "Multi-lane stick pack and sachet packing machines", eager=True)}</div>
</div></section>

<section style="padding-top:24px"><div class="wrap">
<div class="stats"><div><b>30+</b><span>Machine models</span></div><div><b>2–16</b><span>Lanes on multi-lane machines</span></div><div><b>18 months</b><span>Machine warranty</span></div><div><b>24 h</b><span>Quotation reply</span></div></div>
</div></section>

<section><div class="wrap">
<span class="eyebrow">Product range</span><h2>Packing machines for every product and pack format</h2>
<p class="muted prose">Choose by pack format: small sachets and sticks, bags made from roll film on a <a href="{pg.rel("products/vertical-form-fill-seal-packing-machine")}">vertical form fill seal machine</a>, premade pouches, flow-wrapped items, bottles and jars, or 25 kg bags.</p>
<div class="grid g3" style="margin-top:28px">{cats}</div>
</div></section>

<section class="alt"><div class="wrap">
<span class="eyebrow">Featured models</span><h2>Core automatic packing machines &amp; auxiliary equipment</h2>
<div class="grid g3" style="margin-top:24px">{featured_cards}</div>
</div></section>

<section><div class="wrap split">
<div><span class="eyebrow">See it running</span><h2>4-lane 4-side seal powder sachet machine</h2>
<p>The FL-M500 packs powder into four lanes of flat four-side-sealed sachets at 25–40 cuts per lane per minute, with auger dosing, servo film pulling and film-break detection. Every machine is run-tested like this before it ships.</p>
<a class="btn btn-primary" href="{pg.rel("products/multi-lane-4-side-seal-powder-packing-machine")}">View specifications</a></div>
<div class="video-box"><video controls preload="none" playsinline poster="{pg.rel("assets/img/"+v["poster"]+".webp")}" width="1280" height="720"><source src="{pg.rel("assets/video/"+v["file"])}" type="video/mp4"></video></div>
</div></section>

<section class="alt"><div class="wrap">
<span class="eyebrow">How we work</span><h2>From your sample to a running line</h2>
<ol class="steps" style="margin-top:24px">
<li><h3>Tell us your product</h3><p class="muted">Product, pack weight, speed, pack type and voltage.</p></li>
<li><h3>Free test &amp; proposal</h3><p class="muted">We test your sample, send video, layout drawing and quotation.</p></li>
<li><h3>Build &amp; FAT</h3><p class="muted">Machine built and factory-acceptance tested with your film and product.</p></li>
<li><h3>Ship &amp; install</h3><p class="muted">Export packing, on-site or video installation, training and spare parts.</p></li>
</ol></div></section>

<section><div class="wrap">
<span class="eyebrow">Applications</span><h2>Solutions by industry</h2>
<div class="grid g3" style="margin-top:24px">{apps}</div>
</div></section>

<section class="alt"><div class="wrap prose">
<span class="eyebrow">FAQ</span><h2>Buying a packing machine — common questions</h2>
{faq_html(faqs)}
<p><a class="link" href="{pg.rel("faq")}">See all FAQs →</a></p>
</div></section>

<section><div class="wrap">{quote_form(pg)}</div></section>'''
    schema = [{"@type": "WebSite", "@id": D + "/#website", "url": D + "/", "name": B, "publisher": {"@id": ORG_ID}, "inLanguage": "en"},
              faq_ld(faqs)]
    write(pg, layout(pg, f"Automatic Packing Machine Manufacturer in China | {B}",
          f"{B} builds sachet, stick-pack, VFFS, pouch, flow-wrap and filling machines for powder, granules, liquids and snacks. Free sample test and quote.",
          body, schema))

def build_products_hub():
    pg = Page("products")
    cards = "".join(catalog_card(pg, p, i) for i, p in enumerate(PRODUCTS))
    hub_faqs = [
        ("Which automatic packing machine fits my bag format and product?", "Multi-lane machines pack 1–50 g sachets and stick packs at 20–40 cuts/lane/min; vertical form fill seal (VFFS) systems pack 30 g–5 kg+ bags from roll film; rotary premade-pouch machines handle zipper and stand-up doypacks; flow wrappers handle solid items; filling lines handle bottles and jars."),
        ("What is the difference between a vertical form fill seal system and a premade pouch machine?", "A vertical form fill seal (VFFS) system forms bags directly from roll film for the lowest packaging cost per bag and speeds up to 70 bags/min. A premade pouch machine fills ready-made zipper, flat-bottom or spout pouches at 16–50 bags/min for retail shelf presentation."),
        ("Are FOOD LINE packing machines built with SUS304/316L and covered by warranty?", "Yes. Food-contact parts are built in SUS304 stainless steel, with SUS316L optional for salty, acidic or corrosive products. Every machine is run-tested with your sample before shipment and backed by an 18-month warranty (wear parts excluded) plus lifetime technical support."),
    ]
    body = f'''<section class="cat-hero"><div class="wrap">{crumbs_html(pg, [("Home", ""), ("Products", "products")])}
<div class="prose" style="margin-top:8px"><h1>Automatic Packing Machines &amp; Vertical Form Fill Seal System</h1>
<div class="answer"><p>{E(B)} manufactures {len(PRODUCTS)} automatic packing, filling, labeling, capping and coding machines across {len(CATEGORIES)} equipment categories: multi-lane sachet, stick-pack and nicotine pouch machines, our <a href="{pg.rel("products/vertical-form-fill-seal-packing-machine")}">vertical form fill seal system</a>, <a href="{pg.rel("products/premade-pouch-packing-machine")}">automated pouch packaging equipment</a>, flow wrappers, standalone fillers and bottle lines, labeling and capping units, 25 kg bagging lines and <a href="{pg.rel("products/packing-machine-auxiliary-equipment")}">check weigher machines</a>. Built in SUS304 / SUS316L with an 18-month warranty.</p></div></div>
<div class="cta-row"><a class="btn btn-primary" href="#quote">Get a free quote in 24 h</a><a class="btn btn-ghost" href="{wa_link("Automatic packing machine quote")}" rel="nofollow" data-track="whatsapp_products_hub">WhatsApp us</a></div>{trust_bar()}</div></section>
<section style="padding:32px 0 48px"><div class="wrap"><div class="catalog-layout">{catalog_sidebar(pg, "")}
<div class="cat-main">
<form class="cat-search" id="cat-search-form" role="search">
<input id="cat-q" type="search" aria-label="Search packing machines" placeholder="Search by product, model or pack type (e.g. coffee, ketchup, nicotine, labeler, FL-V420)…">
<button class="btn btn-primary" type="submit">Search</button>
<button class="btn btn-ghost" type="button" id="cat-reset">Reset</button>
</form>
<div class="cat-chips" role="group" aria-label="Filter by product type">
<button class="chip is-active" type="button" data-filter="all">All ({len(PRODUCTS)})</button>
<button class="chip" type="button" data-filter="powder">Powder</button>
<button class="chip" type="button" data-filter="granule">Granule &amp; Snack</button>
<button class="chip" type="button" data-filter="liquid">Liquid &amp; Sauce</button>
<button class="chip" type="button" data-filter="solid">Solid &amp; Flow Wrap</button>
<button class="chip" type="button" data-filter="filling">Filling</button>
<button class="chip" type="button" data-filter="finish">Labeling &amp; Capping</button>
<button class="chip" type="button" data-filter="aux">Coding &amp; Auxiliary</button>
</div>
<div class="cat-meta"><span id="cat-count">Showing {len(PRODUCTS)} of {len(PRODUCTS)} machines</span>
<label class="cat-sort-wrap"><span>Sort by</span><select id="cat-sort"><option value="featured">Featured</option><option value="name">Name (A–Z)</option><option value="cat">Category</option></select></label></div>
<div class="cat-grid" id="cat-grid">{cards}</div>
<div class="cat-empty" id="cat-empty" hidden><p><strong>No machines match your filter.</strong> Try clearing your search or send your product details below for a custom recommendation.</p><button class="btn btn-ghost" type="button" id="cat-empty-reset">Show all {len(PRODUCTS)} machines</button></div>
</div></div></div></section>
<section class="alt" style="padding:36px 0"><div class="wrap prose"><h2>FAQ about our automatic packing machines</h2>{faq_html(hub_faqs)}</div></section>
<section><div class="wrap">{quote_form(pg)}</div></section>'''
    schema = [crumbs_ld([("Home", ""), ("Products", "products/")]),
              {"@type": "ItemList", "name": "Automatic Packing Machines & Vertical Form Fill Seal System", "numberOfItems": len(PRODUCTS),
               "itemListElement": [model_list_item(p, i) for i, p in enumerate(PRODUCTS)]},
              faq_ld(hub_faqs)]
    write(pg, layout(pg, "Automatic Packing Machines & Vertical Form Fill Seal System",
          "Explore FOOD LINE automatic packing machines & vertical form fill seal systems: VFFS, coffee powder, liquid sachet, granule, pouch & check weighers.",
          body, schema, active="products"))

def build_category(c):
    pg = Page("products/" + c["slug"])
    items = [p for p in PRODUCTS if p["cat"] == c["slug"]]
    cards = "".join(catalog_card(pg, p, i) for i, p in enumerate(items))
    rows = "".join(f'<tr><td><a href="{pg.rel("products/"+p["slug"])}">{E(p["short"])}</a></td><td>{E(p["models"])}</td>' + "".join(f"<td><span class=\"muted\">{E(k)}:</span> {E(v)}</td>" for k, v in p["facts"][:2]) + "</tr>" for p in items)
    extra = ""
    if c.get("sections") or c.get("faq"):
        secs = post_sections(c.get("sections", []))
        fq = ("<h2>FAQ</h2>" + faq_html(c["faq"])) if c.get("faq") else ""
        extra = f'<section style="padding:36px 0"><div class="wrap prose">{secs}{fq}</div></section>'
    body = crumbs_html(pg, [("Home", ""), ("Products", "products"), (c["short"], "products/" + c["slug"])]) + f'''
<section style="padding-bottom:24px"><div class="wrap split"><div><h1>{E(c["name"])}</h1>
<div class="answer"><p>{E(c["summary"])}</p></div><p>{E(c["intro"])}</p>
<div class="cta-row"><a class="btn btn-primary" href="#quote">Ask for a recommendation</a><a class="btn btn-ghost" href="{wa_link(c["name"])}" rel="nofollow" data-track="whatsapp_category">WhatsApp us</a></div>{trust_bar()}</div>
<div class="hero-img">{img_tag(pg, c["img"], c["name"], eager=True)}</div></div></section>
<section class="alt" style="padding:36px 0"><div class="wrap"><div class="catalog-layout">{catalog_sidebar(pg, c["slug"])}
<div class="cat-main"><h2 style="margin-bottom:16px">Models in this range ({len(items)})</h2><div class="cat-grid">{cards}</div>
<h3 style="margin-top:32px">Quick comparison</h3><div class="tbl"><table><thead><tr><th>Machine</th><th>Models</th><th>Highlight</th><th>Highlight</th></tr></thead><tbody>{rows}</tbody></table></div></div></div></div></section>
{extra}
<section style="padding-top:0"><div class="wrap">{quote_form(pg)}</div></section>'''
    schema = [crumbs_ld([("Home", ""), ("Products", "products/"), (c["short"], "products/" + c["slug"] + "/")]),
              {"@type": "CollectionPage", "name": c["name"], "description": c.get("meta") or c["summary"],
               "mainEntity": {"@type": "ItemList", "name": c["name"], "numberOfItems": len(items),
                              "itemListElement": [model_list_item(p, i) for i, p in enumerate(items)]}}]
    if c.get("faq"):
        schema.append(faq_ld(c["faq"]))
    write(pg, layout(pg, c.get("seo_title") or f"{c['name']} | {B}", c.get("meta") or c["summary"], body, schema, active="products", og_img=c["img"] or "fl-cover"))

def spec_table(p):
    s = p.get("specs")
    if not s: return ""
    n = len(s["cols"])
    head = "<tr><th scope=\"col\">Model</th>" + "".join(f'<th scope="col">{E(c)}</th>' for c in s["cols"]) + "</tr>"
    rows = ""
    for k, vals in s["rows"]:
        if len(vals) == 1 and n > 1:
            rows += f'<tr><th scope="row">{E(k)}</th><td colspan="{n}">{E(vals[0])}</td></tr>'
        else:
            rows += f'<tr><th scope="row">{E(k)}</th>' + "".join(f"<td>{E(v)}</td>" for v in vals) + "</tr>"
    note = ("Typical industry range shown — all parameters are customisable to your product, container and target output. Contact our engineers for exact drawings and a free sample test."
            if p.get("draft_specs") else "Speed and accuracy depend on the product, fill weight and film. Specifications may be customised.")
    return f'<h2 id="specs">{E(p["short"])} technical specifications</h2><div class="tbl"><table><thead>{head}</thead><tbody>{rows}</tbody></table></div><p class="muted" style="font-size:.88rem">{E(note)}</p>'

def build_product(p):
    c = CAT[p["cat"]]
    path = "products/" + p["slug"]
    pg = Page(path)
    trail = [("Home", ""), ("Products", "products"), (c["short"], "products/" + c["slug"]), (p["short"], path)]
    imgs = [p["img"]] + p["gallery"] if p["img"] else []
    thumbs = ""
    if len(imgs) > 1:
        thumbs = '<div class="thumbs">' + "".join(
            f'<button type="button" aria-pressed="{str(i==0).lower()}" data-src="{pg.rel("assets/img/"+n+".webp")}" data-alt="{E(p["name"])} view {i+1}" aria-label="View image {i+1}">{img_tag(pg, n, "")}</button>' for i, n in enumerate(imgs)) + "</div>"
    main_img = img_tag(pg, p["img"], p["name"] + " " + p["models"], eager=True) if p["img"] else '<div class="ph-box">Factory photo coming soon<br>Request real running video &amp; spec sheet via WhatsApp or quote form</div>'
    facts = "".join(f"<div><dt>{E(k)}</dt><dd>{E(v)}</dd></div>" for k, v in p["facts"])
    feats = "".join(f"<li>{E(x)}</li>" for x in p["features"])
    video = ""
    if p.get("video"):
        v = p["video"]
        vcls = "video-box is-portrait" if v.get("portrait") else "video-box"
        vw, vh = ("720", "1280") if v.get("portrait") else ("1280", "720")
        video = f'''<h2>Video: {E(p["short"])} running test</h2><div class="{vcls}"><video controls preload="none" playsinline poster="{pg.rel("assets/img/"+v["poster"]+".webp")}" width="{vw}" height="{vh}"><source src="{pg.rel("assets/video/"+v["file"])}" type="video/mp4"></video></div><p class="muted">{E(v["desc"])}</p>'''
    related = [x for x in PRODUCTS if x["cat"] == p["cat"] and x["slug"] != p["slug"]][:3]
    if len(related) < 3:
        related += [x for x in PRODUCTS if x["slug"] != p["slug"] and x not in related][:3 - len(related)]
    rel_cards = "".join(product_card(pg, x) for x in related)
    answer = f'{p["name"]} ({p["models"]}): ' + "; ".join(f"{k.lower()} {v}" for k, v in p["facts"]) + "."
    guide_html = ""
    rg = p.get("related_guide")
    if rg:
        guide_html = f'\n<p>See the <a href="{pg.rel("blog/"+rg["slug"])}">{E(rg["label"])}</a>.</p>'
    extra_html = "".join(f"<h2>{E(h)}</h2>{html_c}" for h, html_c in p.get("extra_sections", []))
    mat_txt = p.get("material", "SUS304 stainless steel (SUS316L optional)")
    body = crumbs_html(pg, trail) + f'''
<div class="wrap"><div class="p-top">
<div class="p-media"><div class="main">{main_img}</div>{thumbs}</div>
<div><h1>{E(p["name"])}</h1><p class="models">Models: {E(p["models"])}</p>
<p style="font-size:1.08rem;color:var(--ink-2)">{E(p["lead"])}</p>
<dl class="facts">{facts}</dl>
<div class="cta-row"><a class="btn btn-primary" href="#quote">Get price &amp; recommendation</a><a class="btn btn-ghost" href="{wa_link(p["name"]+" ("+p["models"]+")")}" rel="nofollow" data-track="whatsapp_product">WhatsApp us</a></div>
{trust_bar()}
</div></div></div>
<section class="alt" style="padding:48px 0"><div class="wrap prose">
<div class="answer"><p><strong>At a glance:</strong> {E(answer)}</p></div>
<h2>What it packs</h2><p>{E(p["applications"])}</p>
<h2>Key features</h2><ul>{feats}</ul>
{extra_html}
{spec_table(p)}
<p><strong>Material &amp; warranty:</strong> {E(mat_txt)} · 18-month machine warranty (wear parts excluded) with lifetime technical support.</p>
{"<h2>Options &amp; configurations</h2><p>"+E(p["options"])+"</p>" if p["options"] else ""}{guide_html}
{video}
<h2>FAQ about the {E(p["short"])}</h2>{faq_html(p["faq"])}
</div></section>
<section><div class="wrap"><h2>Related machines</h2><div class="grid g3" style="margin-top:20px">{rel_cards}</div></div></section>
<section style="padding-top:0"><div class="wrap">{quote_form(pg, p["name"], "Get a quote for the " + p["short"])}</div></section>'''
    prod = product_model_ld(p, full=True)
    schema = [prod, crumbs_ld([(n, (x + "/" if x else "")) for n, x in trail]), faq_ld(p["faq"])]
    if p.get("video"):
        v = p["video"]
        vid = url(path + "/") + "#video"
        schema.append({"@type": "VideoObject", "@id": vid, "name": v["title"], "description": v["desc"],
                       "thumbnailUrl": url("assets/img/" + v["poster"] + ".webp"), "contentUrl": url("assets/video/" + v["file"]),
                       "uploadDate": SITE["lastmod"], "duration": v["duration"], "publisher": {"@id": ORG_ID}})
        # Point at the complete VideoObject. A name-only VideoObject fails Google's
        # required thumbnailUrl and uploadDate checks.
        prod["subjectOf"] = {"@id": vid}
    write(pg, layout(pg, p.get("seo_title") or f"{p['short']} | {p['models']} | {B}", p["meta"], body, schema, active="products", og_img=p["img"] or "fl-cover", og_type="product"))

def build_applications():
    pg = Page("applications")
    cards = "".join(f'''<a class="card" href="{pg.rel("applications/"+a["slug"])}"><div class="ph">{img_tag(pg, a["img"], a["name"])}</div><div class="bd"><h3>{E(a["name"])}</h3><p>{E(a["lead"])}</p><span class="more">See solutions →</span></div></a>''' for a in APPLICATIONS)
    body = crumbs_html(pg, [("Home", ""), ("Applications", "applications")]) + f'''<section><div class="wrap"><h1>Packaging Solutions by Product</h1>
<div class="answer prose"><p>Pick your product to see which packing machines, dosing systems and complete <a href="{pg.rel("applications/food-packaging-line")}">food packaging line</a> layouts fit — powder, protein powder, snacks and granules, liquids, ketchup sachets and sauces, bakery and candy, frozen food, coffee and milk tea, spices, chips and sugar.</p></div>
<div class="cta-row"><a class="btn btn-primary" href="#quote">Get a free quote in 24 h</a><a class="btn btn-ghost" href="{pg.rel("applications/food-packaging-line")}">Turnkey food packaging line</a></div>{trust_bar()}
<div class="grid g4" style="margin-top:24px">{cards}</div></div></section><section style="padding-top:0"><div class="wrap">{quote_form(pg)}</div></section>'''
    schema = [crumbs_ld([("Home", ""), ("Applications", "applications/")]),
              {"@type": "ItemList", "name": "Packaging solutions by product", "numberOfItems": len(APPLICATIONS),
               "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": a["name"],
                                    "url": url("applications/" + a["slug"] + "/")} for i, a in enumerate(APPLICATIONS)]}]
    write(pg, layout(pg, f"Packaging Solutions by Industry & Product | {B}",
          "Packing machine solutions by product: powder, snacks, liquids, bakery, frozen food, coffee sticks, spices, chips and sugar. Dosing, pack formats and lines.",
          body, schema, active="applications"))
    for a in APPLICATIONS:
        path = "applications/" + a["slug"]; pg = Page(path)
        cards = "".join(product_card(pg, PROD[s]) for s in a["products"])
        extra = ""
        if a.get("sections") or a.get("faq"):
            secs = post_sections(a.get("sections", []))
            fq = ("<h2>FAQ</h2>" + faq_html(a["faq"])) if a.get("faq") else ""
            extra = f'<section style="padding:24px 0 48px"><div class="wrap prose">{secs}{fq}</div></section>'
        body = crumbs_html(pg, [("Home", ""), ("Applications", "applications"), (a["name"], path)]) + f'''
<section style="padding-bottom:24px"><div class="wrap split"><div><h1>{E(a["name"])}</h1><div class="answer"><p>{E(a["lead"])}</p></div><p>{E(a["body"])}</p>
<div class="cta-row"><a class="btn btn-primary" href="#quote">Send your product details</a><a class="btn btn-ghost" href="{wa_link(a["name"])}" rel="nofollow" data-track="whatsapp_app">WhatsApp us</a></div>{trust_bar()}</div><div class="hero-img">{img_tag(pg, a["img"], a["name"], eager=True)}</div></div></section>
{extra}
<section class="alt" style="padding:40px 0"><div class="wrap"><h2>Recommended machines</h2><div class="grid g3" style="margin-top:20px">{cards}</div></div></section>
<section><div class="wrap">{quote_form(pg)}</div></section>'''
        sch = [crumbs_ld([("Home", ""), ("Applications", "applications/"), (a["name"], path + "/")])]
        if a.get("faq"): sch.append(faq_ld(a["faq"]))
        write(pg, layout(pg, f"{a['name']} | {B}", a["meta"], body, sch, active="applications", og_img=a["img"]))

def build_about():
    pg = Page("about")
    body = crumbs_html(pg, [("Home", ""), ("About", "about")]) + f'''
<section><div class="wrap split"><div><span class="eyebrow">About {E(B)}</span><h1>Packing machine maker and line integrator</h1>
<div class="answer"><p>{E(LEGAL)} is a China-based manufacturer of automatic packing machines and complete packaging lines for food, beverage, pharmaceutical, daily-chemical and agricultural products.</p></div>
<p>We design, build and test packing equipment for food, beverage, pharmaceutical, daily-chemical and agricultural products — multi-lane stick-pack and sachet machines, vertical form fill seal machines with weighers, augers and pumps, rotary premade-pouch machines, flow wrappers, filling and capping lines and 25 kg bagging lines.</p>
<p>Every project starts with your product. We test samples on our machines, propose a configuration and layout, build to your voltage and standards, and run a factory acceptance test with your film or pouches before shipping.</p></div>
<div class="hero-img">{img_tag(pg, "workshop", B + " packing machine assembly workshop")}</div></div></section>
<section class="alt"><div class="wrap"><h2>Why buyers choose us</h2><div class="grid g3" style="margin-top:20px">
<div class="card"><div class="bd"><h3>Factory-direct</h3><p>Own design and assembly, so you get factory pricing, custom engineering and direct access to engineers.</p></div></div>
<div class="card"><div class="bd"><h3>One-stop lines</h3><p>Feeding, weighing, packing, inspection, coding, boxing and utilities supplied and tested together.</p></div></div>
<div class="card"><div class="bd"><h3>Tested with your product</h3><p>Free sample test and FAT video before shipment — you see the result before you pay the balance.</p></div></div>
<div class="card"><div class="bd"><h3>Food-grade build</h3><p>SUS304 contact parts (SUS316L on request), GMP-oriented design, branded PLC and servo components.</p></div></div>
<div class="card"><div class="bd"><h3>Built for your country</h3><p>110/220/380/415/440 V, 50/60 Hz; English HMI and documentation; other HMI languages on request.</p></div></div>
<div class="card"><div class="bd"><h3>After-sales support</h3><p>18-month warranty, engineers for on-site installation and training, spare parts in stock, lifetime technical support.</p></div></div>
</div></div></section>
<section style="padding-top:0"><div class="wrap">{quote_form(pg)}</div></section>'''
    write(pg, layout(pg, f"About {B} — Packing Machine Manufacturer in China", f"About {B}, a China packing-machine manufacturer and line integrator. Factory-direct quotes, free sample testing, SUS304 build and worldwide support.", body,
          [crumbs_ld([("Home", ""), ("About", "about/")]), {"@type": "AboutPage", "name": f"About {B}", "about": {"@id": ORG_ID}}], active="about"))

def build_faq():
    pg = Page("faq")
    allq = GLOBAL_FAQ + [q for p in PRODUCTS for q in p["faq"]]
    body = crumbs_html(pg, [("Home", ""), ("FAQ", "faq")]) + f'''<section><div class="wrap prose"><h1>Packing Machine FAQ</h1>
<div class="answer"><p>Answers about quotations, testing, voltage, lead time, payment, installation, warranty and choosing the right packing machine.</p></div>
<h2>Ordering &amp; service</h2>{faq_html(GLOBAL_FAQ)}
<h2>Choosing a machine</h2>{faq_html([q for p in PRODUCTS for q in p["faq"]])}</div></section>
<section style="padding-top:0"><div class="wrap">{quote_form(pg)}</div></section>'''
    write(pg, layout(pg, f"Packing Machine FAQ: Price, Lead Time, Voltage, Warranty | {B}", "Questions about buying packing machines from China: quotations, free testing, voltage, lead time, payment, installation, warranty and machine selection.", body,
          [crumbs_ld([("Home", ""), ("FAQ", "faq/")]), faq_ld(allq)], active="faq"))

def build_contact():
    pg = Page("contact")
    body = crumbs_html(pg, [("Home", ""), ("Contact", "contact")]) + f'''<section><div class="wrap split" style="align-items:start">
<div><h1>Contact us &amp; get a quote</h1><div class="answer"><p>{f'Email {email_link()} or ' if EMAIL else "Message us on "}WhatsApp <a href="https://wa.me/{SITE["whatsapp"]}" rel="nofollow">{E(SITE["phone"])}</a>. We reply within 24 hours (Mon–Sat, GMT+8).</p></div>
<h2>To quote quickly, please tell us</h2><ol><li>Product name and form (powder / granule / liquid / solid) — a photo helps</li><li>Weight or volume per pack</li><li>Required speed (packs per minute or per day)</li><li>Pack type and size (sachet, stick, pillow bag, zipper pouch, bottle…)</li><li>Voltage, phase and frequency at your factory</li><li>Budget and target delivery date (optional)</li></ol>
{"<h2>Factory address</h2><address style='font-style:normal'>"+E(LEGAL)+"<br>"+E(SITE["address"])+"</address>" if has(SITE["address"]) else ""}
<p class="muted">Factory visits are welcome — contact us on WhatsApp to arrange a time.</p></div>
<div>{quote_form(pg, heading="Send your inquiry")}</div></div></section>'''
    write(pg, layout(pg, f"Contact {B} — Request a Packing Machine Quote", f"Contact {B} for a packing machine quotation: {CONTACT_TXT}. Reply within 24 hours.", body,
          [crumbs_ld([("Home", ""), ("Contact", "contact/")]), {"@type": "ContactPage", "name": "Contact", "about": {"@id": ORG_ID}}], active="contact"))

def post_sections(body):
    """Render (heading, html) blocks. An empty heading emits HTML only, so a table or
    lead paragraph can sit between sections. A block that contains a <table> is wrapped
    for horizontal scrolling, matching the older 'table' in html check for existing posts."""
    parts = []
    for h, c in body:
        block = re.sub(r"(<table\b.*?</table>)", r'<div class="tbl">\1</div>', c, flags=re.S) if '<div class="tbl">' not in c else c
        parts.append((f"<h2>{E(h)}</h2>" if h else "") + block)
    return "".join(parts)

def build_blog():
    pg = Page("blog")
    cards = "".join(f'''<a class="card" href="{pg.rel("blog/"+a["slug"])}"><div class="ph">{img_tag(pg, a["img"], a["title"])}</div><div class="bd"><span class="tag">Buying guide</span><h3>{E(a["title"])}</h3><p>{E(a["summary"])}</p><span class="more">Read →</span></div></a>''' for a in POSTS)
    body = crumbs_html(pg, [("Home", ""), ("Blog", "blog")]) + f'''<section><div class="wrap"><h1>Packing Machine Buying Guides</h1><p class="muted prose">Practical guides from our engineers on choosing, comparing and running packing machines.</p>
<div class="grid g3" style="margin-top:24px">{cards}</div></div></section>'''
    write(pg, layout(pg, f"Packing Machine Buying Guides & Articles | {B}", "Engineer-written guides on choosing a packing machine, VFFS versus premade pouches, multi-lane stick packs, dosing and what sets the price.", body,
          [crumbs_ld([("Home", ""), ("Blog", "blog/")])], active="blog"))
    for a in POSTS:
        path = "blog/" + a["slug"]; pg = Page(path)
        secs = post_sections(a["body"])
        if a.get("callout"):
            lead = a["callout"]
        else:
            lead = f'<div class="answer"><p><strong>Short answer:</strong> {E(a["summary"])}</p></div>'
        intro = ("\n" + a["intro"]) if a.get("intro") else ""
        rec_slugs = a.get("recommended_products") or [p["slug"] for p in PRODUCTS[:3]]
        rec_cards = "".join(product_card(pg, PROD[s]) for s in rec_slugs if s in PROD)
        body = crumbs_html(pg, [("Home", ""), ("Blog", "blog"), (a["title"], path)]) + f'''<article class="article"><section><div class="wrap prose">
<span class="tag">Buying guide</span><h1>{E(a["title"])}</h1><p class="muted">By the {E(B)} engineering team · Updated <time datetime="{a["date"]}">{a["date"]}</time></p>
{lead}{intro}
{img_tag(pg, a["img"], a["title"], cls="cover", eager=True)}
{secs}
{("<h2>FAQ</h2>" + faq_html(a["faq"])) if a.get("faq") else ""}
<p style="margin-top:32px"><a class="btn btn-primary" href="#quote">Ask an engineer</a></p></div></section></article>
<section class="alt" style="padding:40px 0"><div class="wrap"><h2>Recommended Packaging Machines</h2><p class="muted prose">Explore matching machines from our <a href="{pg.rel("products")}">automatic packing machines &amp; vertical form fill seal system</a> catalogue.</p><div class="grid g3" style="margin-top:20px">{rec_cards}</div></div></section>
<section><div class="wrap">{quote_form(pg)}</div></section>'''
        schema = [crumbs_ld([("Home", ""), ("Blog", "blog/"), (a["title"], path + "/")]),
                  {"@type": "BlogPosting", "headline": a["title"], "description": a["meta"], "datePublished": a["date"], "dateModified": a["date"],
                   "author": {"@type": "Organization", "name": f"{B} engineering team", "url": D + "/about/"}, "publisher": {"@id": ORG_ID},
                   "image": url("assets/img/" + a["img"] + ".webp"), "mainEntityOfPage": url(path + "/")}]
        if a.get("faq"): schema.append(faq_ld(a["faq"]))
        doc_title = a.get("seo_title") or a["title"]
        write(pg, layout(pg, f"{doc_title} | {B}", a["meta"], body, schema, active="blog", og_img=a["img"], og_type="article"))

def build_misc():
    pg = Page("privacy-policy")
    body = crumbs_html(pg, [("Home", ""), ("Privacy policy", "privacy-policy")]) + f'''<section><div class="wrap prose"><h1>Privacy Policy</h1>
<p>{E(LEGAL)} ("we") collects the information you submit through our inquiry forms, email or WhatsApp — such as your name, email, phone number, company, country and project details — only to answer your inquiry and provide quotations and service.</p>
<p>We do not sell your data. Form submissions are processed by our form provider and stored in our email/CRM system. We may use analytics cookies (Google Analytics) to understand site usage; you can block cookies in your browser.</p>
<p>You may ask us to access, correct or delete your data at any time by messaging us on WhatsApp at {E(SITE["phone"])}.</p>
</div></section>'''
    write(pg, layout(pg, f"Privacy Policy | {B}", f"How {B} uses details from inquiry forms, email and WhatsApp only to quote and support packing machines, and how to ask us to access or delete them.", body, active=""))
    # thank-you (noindex)
    pg = Page("thank-you")
    write(pg, layout(pg, f"Thank you | {B}", "Inquiry received.", f'<section><div class="wrap prose"><h1>Thank you — inquiry received</h1><p>An engineer will reply within 24 hours. For faster contact, message us on <a href="https://wa.me/{SITE["whatsapp"]}">WhatsApp</a>.</p><p><a class="btn btn-primary" href="{pg.rel("products")}">Back to products</a></p></div></section>', noindex=True))
    # 404 — noindex, and no canonical: GitHub Pages serves this file for unknown URLs,
    # so a canonical of /404/ would point at a URL that 404s.
    html404 = layout(Page("404"), f"Page not found | {B}", "This page is not available. Browse FOOD LINE packing machines or contact us for a quotation.", f'<section><div class="wrap prose"><h1>Page not found</h1><p>The page may have moved. Try our <a href="/products/">packing machines</a> or <a href="/contact/">contact us</a>.</p></div></section>', noindex=True, canonical=False)
    with open(os.path.join(OUT, "404.html"), "w", encoding="utf-8") as f:
        f.write(html404.replace('href="../', 'href="/').replace('src="../', 'src="/'))
    shutil.rmtree(os.path.join(OUT, "404"), ignore_errors=True)

# ---------------------------------------------------------------- icons (from assets/favicon.svg)
def _hex_rgb(value):
    s = value.strip().lower()
    if s in ("#fff", "#ffffff", "white"):
        return (255, 255, 255)
    if s.startswith("#") and len(s) == 4:
        return tuple(int(c * 2, 16) for c in s[1:])
    if s.startswith("#") and len(s) == 7:
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    raise ValueError(f"unsupported fill color {value}")

def _path_polygons(d):
    tokens = re.findall(r"[MmLlHhVvZz]|[-+]?(?:\d*\.\d+|\d+)", d)
    polys, poly = [], []
    i = cx = cy = sx = sy = 0
    cmd = None
    def take():
        nonlocal i
        v = float(tokens[i]); i += 1
        return v
    while i < len(tokens):
        t = tokens[i]
        if re.fullmatch(r"[MmLlHhVvZz]", t):
            cmd = t; i += 1
        if cmd in ("M", "m"):
            x, y = take(), take()
            if cmd == "m":
                x += cx; y += cy
            if len(poly) > 1:
                polys.append(poly)
            poly = [(x, y)]
            cx, cy = sx, sy = x, y
            cmd = "L" if cmd == "M" else "l"
        elif cmd in ("L", "l"):
            x, y = take(), take()
            if cmd == "l":
                x += cx; y += cy
            poly.append((x, y)); cx, cy = x, y
        elif cmd in ("H", "h"):
            x = take()
            if cmd == "h":
                x += cx
            poly.append((x, cy)); cx = x
        elif cmd in ("V", "v"):
            y = take()
            if cmd == "v":
                y += cy
            poly.append((cx, y)); cy = y
        elif cmd in ("Z", "z"):
            if poly and poly[0] != poly[-1]:
                poly.append(poly[0])
            if poly:
                polys.append(poly)
            poly = []
            cx, cy = sx, sy
        else:
            raise ValueError(f"unsupported path command {cmd}")
    if len(poly) > 1:
        polys.append(poly)
    return polys

def _in_poly(x, y, poly):
    inside = False
    j = len(poly) - 1
    for i, (xi, yi) in enumerate(poly):
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside

def _in_round_rect(x, y, w, h, r):
    if x < 0 or y < 0 or x > w or y > h:
        return False
    if r <= 0:
        return True
    cx = min(max(x, r), w - r)
    cy = min(max(y, r), h - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r + 1e-6

def _parse_favicon_svg(path):
    text = open(path, encoding="utf-8").read()
    vb = [float(n) for n in re.search(r'viewBox="([^"]+)"', text).group(1).split()]
    _, _, vw, vh = vb
    rect_m = re.search(r"<rect\b([^>]*)/?>", text)
    if not rect_m:
        raise ValueError(f"{path} has no <rect>")
    rect = dict(re.findall(r'([\w:-]+)="([^"]*)"', rect_m.group(1)))
    paths = []
    for m in re.finditer(r"<path\b([^>]*)/?>", text):
        attrs = dict(re.findall(r'([\w:-]+)="([^"]*)"', m.group(1)))
        paths.append((_path_polygons(attrs["d"]), _hex_rgb(attrs.get("fill", "#fff"))))
    shape = {
        "vw": vw, "vh": vh,
        "rw": float(rect.get("width", vw)), "rh": float(rect.get("height", vh)),
        "rx": float(rect.get("rx", 0)), "fill": _hex_rgb(rect.get("fill", "#000")),
        "paths": paths,
    }
    return shape

def _rasterize(shape, size, supersample=6, opaque=False):
    """Straight-alpha raster of the favicon mark. opaque flattens onto the tile colour (apple-touch)."""
    vw, vh = shape["vw"], shape["vh"]
    bg = shape["fill"]
    buf = bytearray(size * size * 4)
    n = supersample * supersample
    for y in range(size):
        for x in range(size):
            acc = [0, 0, 0]
            inside = 0
            for sy in range(supersample):
                for sx in range(supersample):
                    px = (x + (sx + 0.5) / supersample) / size * vw
                    py = (y + (sy + 0.5) / supersample) / size * vh
                    if not _in_round_rect(px, py, shape["rw"], shape["rh"], shape["rx"]):
                        continue
                    col = bg
                    for polys, fill in shape["paths"]:
                        if any(_in_poly(px, py, poly) for poly in polys):
                            col = fill
                            break
                    inside += 1
                    for c in range(3):
                        acc[c] += col[c]
            o = (y * size + x) * 4
            if inside == 0:
                if opaque:
                    buf[o:o + 4] = bytes((*bg, 255))
                continue
            src = [acc[c] / inside for c in range(3)]
            cover = inside / n
            if opaque:
                rgb = [int(round(src[c] * cover + bg[c] * (1 - cover))) for c in range(3)]
                buf[o:o + 4] = bytes((*rgb, 255))
            else:
                rgb = [int(round(src[c])) for c in range(3)]
                buf[o:o + 4] = bytes((*rgb, int(round(cover * 255))))
    return buf

def _png_bytes(buf, size):
    raw = b"".join(b"\x00" + bytes(buf[y * size * 4:(y + 1) * size * 4]) for y in range(size))
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")

def _write_ico(path, pngs):
    count = len(pngs)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = b""
    blob = b""
    for size, data in pngs:
        entries += struct.pack("<BBBBHHII", size if size < 256 else 0, size if size < 256 else 0, 0, 0, 1, 32, len(data), offset)
        blob += data
        offset += len(data)
    with open(path, "wb") as f:
        f.write(header + entries + blob)

def _sample(buf, size, vx, vy, vw=34.0):
    x = min(size - 1, max(0, int(vx / vw * size)))
    y = min(size - 1, max(0, int(vy / vw * size)))
    i = (y * size + x) * 4
    return tuple(buf[i:i + 4])

def write_icons():
    """Rasterize assets/favicon.svg to /favicon.ico (16/32/48) and /apple-touch-icon.png (180)."""
    src = os.path.join(ROOT, "assets", "favicon.svg")
    shape = _parse_favicon_svg(src)
    ico = []
    for size in (16, 32, 48):
        buf = _rasterize(shape, size, supersample=8 if size <= 32 else 6, opaque=False)
        ico.append((size, _png_bytes(buf, size)))
    check = _rasterize(shape, 48, supersample=6, opaque=False)
    bar, gap, corner = _sample(check, 48, 17, 12), _sample(check, 48, 17, 15), _sample(check, 48, 0.4, 0.4)
    if bar[0] < 200 or gap[0] < 180 or gap[1] > 140 or corner[3] > 30:
        raise RuntimeError(f"favicon.svg raster does not match the mark (bar={bar}, gap={gap}, corner={corner})")
    _write_ico(os.path.join(OUT, "favicon.ico"), ico)
    touch = _rasterize(shape, 180, supersample=4, opaque=True)
    tbar, tcorner = _sample(touch, 180, 17, 12), _sample(touch, 180, 0.4, 0.4)
    if tbar[0] < 200 or tcorner[3] != 255 or tcorner[0] < 180:
        raise RuntimeError(f"apple-touch-icon raster failed (bar={tbar}, corner={tcorner})")
    with open(os.path.join(OUT, "apple-touch-icon.png"), "wb") as f:
        f.write(_png_bytes(touch, 180))

# ---------------------------------------------------------------- machine-readable files
def build_txt():
    # robots.txt — explicitly welcome search & AI crawlers
    bots = ["Googlebot", "Bingbot", "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
            "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot", "Applebot-Extended", "DuckDuckBot", "YandexBot", "Baiduspider", "Bytespider", "CCBot", "meta-externalagent"]
    r = "# Search engines and AI assistants are welcome to crawl this site.\n"
    for b in bots:
        r += f"User-agent: {b}\nAllow: /\nDisallow: /cdn-cgi/\n\n"
    r += "User-agent: *\nAllow: /\nDisallow: /thank-you/\nDisallow: /cdn-cgi/\n\nSitemap: " + url("sitemap.xml") + "\n"
    open(os.path.join(OUT, "robots.txt"), "w").write(r)

    # sitemap.xml with image entries
    xs = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for loc, im in SITEMAP:
        xs.append(f"<url><loc>{loc}</loc><lastmod>{SITE['lastmod']}</lastmod><image:image><image:loc>{url('assets/img/'+im+'.webp')}</image:loc></image:image></url>")
    xs.append("</urlset>")
    open(os.path.join(OUT, "sitemap.xml"), "w").write("\n".join(xs))

    # llms.txt (summary index for AI assistants)
    L = [f"# {B}", "", f"> {B}  is a China-based manufacturer of automatic packing machines and turnkey packaging lines for powder, granules, liquids/pastes and solid products. Free sample testing, voltage built to the buyer's country, installation and training worldwide. Contact: {CONTACT_TXT}.", "",
         "## How to request a quote", "Provide: product and its form; weight/volume per pack; required speed; pack type and size; voltage/phase/frequency. Reply within 24 hours.", f"- [Contact & quote]({url('contact/')})", "",
         "## Product categories"]
    for c in CATEGORIES:
        L.append(f"- [{c['name']}]({url('products/'+c['slug']+'/')}): {c['summary']}")
    L += ["", "## Products"]
    for p in PRODUCTS:
        L.append(f"- [{p['name']} ({p['models']})]({url('products/'+p['slug']+'/')}): " + "; ".join(f"{k}: {v}" for k, v in p["facts"]))
    L += ["", "## Applications"] + [f"- [{a['name']}]({url('applications/'+a['slug']+'/')}): {a['lead']}" for a in APPLICATIONS]
    L += ["", "## Guides"] + [f"- [{a['title']}]({url('blog/'+a['slug']+'/')}): {a['summary']}" for a in POSTS]
    L += ["", "## Optional", f"- [Full product specifications in one file]({url('llms-full.txt')})", f"- [FAQ]({url('faq/')})", f"- [About]({url('about/')})"]
    open(os.path.join(OUT, "llms.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")

    # llms-full.txt — all specs as markdown
    F = [f"# {B} — full product specifications", "", f"Source: {D}/  ·  Updated {SITE['lastmod']}  ·  Contact {CONTACT_TXT}", ""]
    for p in PRODUCTS:
        F += [f"## {p['name']}", f"URL: {url('products/'+p['slug']+'/')}", f"Models: {p['models']}", "", p["lead"], "", f"Applications: {p['applications']}", "", "Features:"] + [f"- {x}" for x in p["features"]]
        s = p.get("specs")
        if s:
            F += ["", "| Spec | " + " | ".join(s["cols"]) + " |", "|---" * (len(s["cols"]) + 1) + "|"]
            for k, vals in s["rows"]:
                vv = vals if len(vals) == len(s["cols"]) else vals * len(s["cols"]) if len(vals) == 1 else vals
                F.append(f"| {k} | " + " | ".join(vv) + " |")
        if p["options"]: F += ["", "Options: " + p["options"]]
        F += ["", "FAQ:"] + [f"- Q: {q}\n  A: {a}" for q, a in p["faq"]] + [""]
    F += ["## General FAQ"] + [f"- Q: {q}\n  A: {a}" for q, a in GLOBAL_FAQ]
    open(os.path.join(OUT, "llms-full.txt"), "w", encoding="utf-8").write("\n".join(F) + "\n")

    # favicon.ico (site root) + apple-touch-icon.png, rasterized from assets/favicon.svg
    write_icons()
    try:
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (512, 512), "#e4572e"); d = ImageDraw.Draw(im)
        for y, w in ((140, 340), (230, 220), (320, 340)): d.rectangle([90, y, 90 + w, y + 55], fill="white")
        im.save(os.path.join(OUT, "assets", "logo.png"))
    except Exception:
        pass
    # IndexNow key placeholder + headers for Netlify/Cloudflare Pages
    open(os.path.join(OUT, "_headers"), "w").write("/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n")

def main():
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(OUT, "assets"))
    build_home(); build_products_hub()
    for c in CATEGORIES: build_category(c)
    for p in PRODUCTS: build_product(p)
    build_applications(); build_about(); build_faq(); build_contact(); build_blog(); build_misc(); build_txt()
    print(f"Built {len(SITEMAP)} indexable pages -> {OUT}")

if __name__ == "__main__":
    main()
