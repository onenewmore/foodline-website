# ============================================================
#  SITE CONFIG — edit these values, then run:  python3 build.py
#  Every value in [BRACKETS] is a placeholder you must replace.
# ============================================================

SITE = {
    "brand": "FOOD LINE",                       # e.g. "Acme Pack"  (short brand name)
    "legal_name": "[Your Company Legal Name Co., Ltd.]",
    "domain": "https://www.allfoodmach.com",         # final domain, no trailing slash
    "tagline": "Automatic Packing Machines & Complete Packaging Lines",
    "email": "sales@allfoodmach.com",                 # sales mailbox ready (Cloudflare + Gmail + Resend, verified 2026-12-10)
    "phone": "+86 183 3929 5069",                # displayed + tel: link
    "whatsapp": "8618339295069",                 # digits only, for wa.me link
    "wechat": "[WeChat ID]",
    "address": "[Street, District], [City], [Province], China",
    "city": "[City]",
    "region": "[Province]",
    "country": "CN",
    "postal": "[000000]",
    "founded": "[YEAR]",
    "factory_area": "[0000] m²",
    "employees": "[00]+",
    "export_countries": "[00]+",
    "lat": None, "lng": None,                    # factory GPS, optional
    # Form handler. An empty string sends the inquiry to WhatsApp instead.
    "form_endpoint": "https://formspree.io/f/xeagpnad",
    "social": {                                   # leave "" to hide
        "youtube": "https://www.youtube.com/@imachinery",
        "linkedin": "",
        "facebook": "https://www.facebook.com/iPackagingMachinery",
        "tiktok": "https://www.tiktok.com/@ooing.id",
    },
    "ga4_id": "",                                 # e.g. "G-XXXXXXX" (optional)
    "gsc_verification": "Kw0Ekz1OnfjNr2fJEOH_3IvDQDqApKTcwWfG01cfKCY",                       # Google Search Console meta token
    "bing_verification": "",
    "lastmod": "2026-12-10",
}
