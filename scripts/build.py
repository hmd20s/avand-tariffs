#!/usr/bin/env python3
# ─────────────────────────────────────────────────────────────────────────────
# صفحهٔ استاتیک «تعرفه‌های سرویس اینترنت» — آینهٔ GitHub Pages
# خروجی: index.html  (خودکفا — بدون API، بدون فریم‌ورک، بدون درخواست شبکهٔ
# حیاتی؛ فقط فونت Vazirmatn از jsDelivr با font-display:swap)
#
# منطق نمایش عیناً از src/app/tariffs/page.tsx پنل برداشته شده است:
#   • جدول هر سرویس سرعت‌دار (ADSL/VDSL/FTTH) به بلوک‌های مدت تقسیم می‌شود؛
#     حذف ردیف تکراری با نگه‌داشتن ارزان‌ترین قیمت؛ علامت «+» گیگ‌پلاس؛
#     مرتب‌سازی سرعت نزولی سپس حجم صعودی.
#   • IP ثابت و ترافیک مازاد: جدول سادهٔ دو ستونی.
#   • ارقام فارسی + جداکنندهٔ هزارگان، تاریخ شمسی به‌روزرسانی.
# اجرا:  python3 build.py --api https://crmavandnet.ir/api/public/tariffs --out .
#        (برای تست آفلاین:  --data snapshot.json)
# ─────────────────────────────────────────────────────────────────────────────
import argparse
import json
import re
import math
import os
import sys
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

API_DEFAULT = "https://crmavandnet.ir/api/public/tariffs"
PANEL_URL = "https://crmavandnet.ir/tariffs"
PANEL_BOT_GUIDE = "https://crmavandnet.ir/bot-guide"
OG_IMAGE = "https://crmavandnet.ir/og-image.png"
SITE_VERSION = "2.44.0"
CDN = "https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/webfonts"

# ─── آیکون‌های Lucide v0.469.0 (ISC) — درون‌خطی برای صفر درخواست خارجی ───
ICONS = {
    "router": '<rect width="20" height="8" x="2" y="14" rx="2"/><path d="M6.01 18H6"/><path d="M10.01 18H10"/><path d="M15 10v4"/><path d="M17.84 7.17a4 4 0 0 0-5.66 0"/><path d="M20.66 4.34a8 8 0 0 0-11.31 0"/>',
    "zap": '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>',
    "network": '<rect x="16" y="16" width="6" height="6" rx="1"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="9" y="2" width="6" height="6" rx="1"/><path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"/><path d="M12 12V8"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    "hard-drive": '<line x1="22" x2="2" y1="12" y2="12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/><line x1="6" x2="6.01" y1="16" y2="16"/><line x1="10" x2="10.01" y1="16" y2="16"/>',
    "wifi": '<path d="M12 20h.01"/><path d="M2 8.82a15 15 0 0 1 20 0"/><path d="M5 12.859a10 10 0 0 1 14 0"/><path d="M8.5 16.429a5 5 0 0 1 7 0"/>',
    "calendar-days": '<path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/><path d="M8 14h.01"/><path d="M12 14h.01"/><path d="M16 14h.01"/><path d="M8 18h.01"/><path d="M12 18h.01"/><path d="M16 18h.01"/>',
    "share-2": '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" x2="15.42" y1="13.51" y2="17.49"/><line x1="15.41" x2="8.59" y1="6.51" y2="10.49"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "message-square-text": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M13 8H7"/><path d="M17 12H7"/>',
    "external-link": '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
}


def icon(name: str, size: int) -> str:
    return (
        f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none"'
        ' stroke="currentColor" stroke-width="2" stroke-linecap="round"'
        f' stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>'
    )


# ─── نشان برند «آوند» — عین BrandMark با variant="emerald" (src/components/brand-mark.tsx) ───
BRAND_MARK = """<svg viewBox="220 138 140 260" role="img" aria-label="نشان آوند">
<defs><mask id="avand-cutout-emerald" maskUnits="userSpaceOnUse" x="0" y="0" width="512" height="512">
<rect width="512" height="512" fill="black"/>
<rect x="228" y="226" width="56" height="164" rx="28" fill="white"/>
<path d="M 254 244 Q 246 128 352 150 Q 340 258 254 244 Z" fill="white"/>
<path d="M 260 236 Q 294 210 328 164" fill="none" stroke="black" stroke-width="7" stroke-linecap="round"/>
<polyline points="242,296 256,278 270,296" fill="none" stroke="black" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
<polyline points="242,342 256,324 270,342" fill="none" stroke="black" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
</mask></defs>
<rect width="512" height="512" fill="#059669" mask="url(#avand-cutout-emerald)"/></svg>"""

FAVICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='220 138 140 260'%3E"
    "%3Crect x='228' y='226' width='56' height='164' rx='28' fill='%23059669'/%3E"
    "%3Cpath d='M 254 244 Q 246 128 352 150 Q 340 258 254 244 Z' fill='%23059669'/%3E%3C/svg%3E"
)

# ─── تقویم شمسی — پورت عین الگوریتم jalaali از src/lib/jalali.ts ───


def _div(a: int, b: int) -> int:
    return math.trunc(a / b)


def _mod(a: int, b: int) -> int:
    return a - math.trunc(a / b) * b


def _jal_cal(jy: int):
    breaks = [-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210,
              1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178]
    bl = len(breaks)
    gy = jy + 621
    leap_j = -14
    jp = breaks[0]
    jump = 0
    for i in range(1, bl):
        jm = breaks[i]
        jump = jm - jp
        if jy < jm:
            break
        leap_j += _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = jm
    n = jy - jp
    leap_j += _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy, 4) - _div((_div(gy, 100) + 1) * 3, 4) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + _div(jump + 4, 33) * 33
    leap = _mod(_mod(n + 1, 33) - 1, 4)
    if leap == -1:
        leap = 4
    return leap, gy, march


def _g2d(gy: int, gm: int, gd: int) -> int:
    d = (_div((gy + _div(gm - 8, 6) + 100100) * 1461, 4)
         + _div(153 * _mod(gm + 9, 12) + 2, 5) + gd - 34840408)
    d = d - _div(_div(gy + 100100 + _div(gm - 8, 6), 100) * 3, 4) + 752
    return d


def _d2g(jdn: int):
    j = 4 * jdn + 139361631
    j += _div(_div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908
    i = _div(_mod(j, 1461), 4) * 5 + 308
    gd = _div(_mod(i, 153), 5) + 1
    gm = _mod(_div(i, 153), 12) + 1
    gy = _div(j, 1461) - 100100 + _div(8 - gm, 6)
    return gy, gm, gd


def to_jalali(gy: int, gm: int, gd: int):
    jdn = _g2d(gy, gm, gd)
    gyy = _d2g(jdn)[0]
    jy = gyy - 621
    _, _, march = _jal_cal(jy)
    jdn1f = _g2d(gyy, 3, march)
    k = jdn - jdn1f
    if k <= 185:
        jm = 1 + _div(k, 31)
        jd = _mod(k, 31) + 1
    else:
        jm = 7 + _div(k - 186, 30)
        jd = _mod(k - 186, 30) + 1
    return jy, jm, jd


# ─── قالب‌بندی اعداد — عین src/lib/format.ts ───
FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def to_fa(s) -> str:
    return "".join(FA_DIGITS[int(c)] if c.isdigit() else c for c in str(s))


def format_number(n) -> str:
    if n is None:
        return "۰"
    return to_fa(f"{int(round(n)):,}")


def duration_label(months: int) -> str:
    if months == 12:
        return "یک ساله"
    return f"{to_fa(months)} ماهه"


# ─── منطق نمایش — پورت عین page.tsx ───
SERVICE_META = {
    "ADSL": ("ADSL", "router"),
    "VDSL": ("VDSL", "zap"),
    "FTTH": ("FTTH — فیبر نوری", "network"),
    "IP_STATIC": ("IP ثابت", "globe"),
    "TRAFFIC": ("ترافیک (حجم) مازاد", "hard-drive"),
}
SERVICE_ORDER = ["ADSL", "VDSL", "FTTH", "IP_STATIC", "TRAFFIC"]


def build_duration_blocks(plans):
    """بازگشت: [{months, label, rows:[{speed,traffic,price,plus}]}]"""
    by_months = {}
    for plan in plans:
        plus_name = bool(re.search(r"پلاس|plus", plan["name"], re.IGNORECASE))
        for t in plan["tariffs"]:
            m = t["months"] if t["months"] is not None else 0
            by_months.setdefault(m, []).append({
                "speed": t["speed"] or 0,
                "traffic": t["traffic"] or 0,
                "price": t["price"],
                "plus_name": plus_name,
            })
    blocks = []
    for months in sorted(by_months):
        raws = by_months[months]
        by_key = {}
        for r in raws:
            key = f"{r['speed']}|{r['traffic']}"
            prev = by_key.get(key)
            if prev is None or r["price"] < prev["price"]:
                merged = dict(r)
                merged["plus_name"] = r["plus_name"] or (prev["plus_name"] if prev else False)
                by_key[key] = merged
        entries = list(by_key.values())
        min_traffic = {}
        for r in entries:
            min_traffic[r["speed"]] = min(min_traffic.get(r["speed"], r["traffic"]), r["traffic"])
        rows = [{
            "speed": r["speed"], "traffic": r["traffic"], "price": r["price"],
            "plus": r["plus_name"] or r["traffic"] > min_traffic.get(r["speed"], r["traffic"]),
        } for r in entries]
        rows.sort(key=lambda r: (-r["speed"], r["traffic"]))
        blocks.append({"months": months, "label": duration_label(months), "rows": rows})
    return blocks


def build_sections(data):
    plans = data["plans"]
    out = []
    for key in SERVICE_ORDER:
        lst = [p for p in plans if p["serviceType"] == key]
        if lst:
            label, ic = SERVICE_META[key]
            out.append({"key": key, "label": label, "icon": ic, "plans": lst,
                        "count": sum(len(p["tariffs"]) for p in lst)})
    rest = [p for p in plans if p["serviceType"] not in SERVICE_META]
    if rest:
        out.append({"key": "?", "label": "سایر سرویس‌ها", "icon": "wifi", "plans": rest,
                    "count": sum(len(p["tariffs"]) for p in rest)})
    return out


def speed_table_html(sec) -> str:
    blocks = build_duration_blocks(sec["plans"])
    has_plus = any(r["plus"] for b in blocks for r in b["rows"])
    h = ['<section class="card">', f'<div class="card-title">تعرفه‌های سرویس {sec["label"]} — همهٔ طرح‌های فعال</div>',
         '<div class="blocks">']
    for b in blocks:
        h.append('<table class="tt"><thead>')
        h.append(f'<tr><th colspan="3" scope="colgroup" class="th-duration">{b["label"]}</th></tr>')
        h.append('<tr><th>سرعت</th><th>حجم (گیگ)</th><th>قیمت (ریال)</th></tr></thead><tbody>')
        for r in b["rows"]:
            plus = '<span class="plus" title="طرح گیگ پلاس">+</span>' if r["plus"] else ""
            h.append(f'<tr><td>{to_fa(r["speed"])} مگ{plus}</td>'
                     f'<td class="dim">{format_number(r["traffic"])}</td>'
                     f'<td>{format_number(r["price"])}</td></tr>')
        h.append('</tbody></table>')
    h.append('</div>')
    if has_plus:
        h.append('<p class="plus-note">طرح‌های <span class="plus">+</span> (گیگ پلاس) با همان سرعت، حجم بیشتری دارند.</p>')
    h.append('</section>')
    return "\n".join(h)


def simple_table_html(sec, headers, rows) -> str:
    h = ['<section class="card">', f'<div class="card-title">تعرفه‌های {sec["label"]} — همهٔ طرح‌های فعال</div>',
         f'<table class="tt simple"><thead><tr><th>{headers[0]}</th><th>{headers[1]}</th></tr></thead><tbody>']
    for c0, c1 in rows:
        h.append(f'<tr><td>{c0}</td><td class="dim">{c1}</td></tr>')
    h.append('</tbody></table></section>')
    return "\n".join(h)


def section_panels_html(sections) -> str:
    panels = []
    for i, sec in enumerate(sections):
        if sec["key"] in ("ADSL", "VDSL", "FTTH"):
            body = speed_table_html(sec)
        elif sec["key"] == "IP_STATIC":
            ts = sorted((t for p in sec["plans"] for t in p["tariffs"]),
                        key=lambda t: t["months"] or 0)
            rows = [(duration_label(t["months"] or 0), format_number(t["price"])) for t in ts]
            body = simple_table_html(sec, ("مدت", "قیمت (ریال)"), rows)
        elif sec["key"] == "TRAFFIC":
            ts = sorted((t for p in sec["plans"] for t in p["tariffs"]),
                        key=lambda t: -(t["volume"] or 0))
            rows = [(format_number(t["volume"] or 0), format_number(t["price"])) for t in ts]
            body = simple_table_html(sec, ("حجم (گیگ)", "قیمت (ریال)"), rows)
        else:
            body = speed_table_html(sec)
        hidden = " hidden" if i > 0 else ""
        panels.append(f'<div class="panel" data-panel="{sec["key"]}" role="tabpanel"'
                      f' aria-label="{sec["label"]}"{hidden}>{body}</div>')
    return "\n".join(panels)


def tabs_html(sections) -> str:
    tabs = []
    for i, sec in enumerate(sections):
        active = " active" if i == 0 else ""
        sel = "true" if i == 0 else "false"
        tabs.append(
            f'<button type="button" role="tab" data-svc="{sec["key"]}" aria-selected="{sel}"'
            f' class="tab{active}">{icon(sec["icon"], 14)}<span>{sec["label"]}</span>'
            f'<span class="badge">{to_fa(sec["count"])}</span></button>')
    return "\n".join(tabs)


CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{font-family:'Vazirmatn','Vazirmatn FD',Tahoma,'Segoe UI',sans-serif;
background:#f1f5f9;color:#1e293b;min-height:100dvh}
.container{max-width:48rem;margin-inline:auto}
/* ── سرصفحهٔ برند ── */
.hero{position:relative;overflow:hidden;color:#fff;
background:linear-gradient(to bottom left,#047857,#059669,#0d9488);padding:1.5rem 1rem 1.25rem}
.hero .bub{position:absolute;border-radius:9999px;pointer-events:none}
.hero .b1{width:11rem;height:11rem;top:-4rem;left:-2.5rem;background:rgba(255,255,255,.1)}
.hero .b2{width:9rem;height:9rem;top:2rem;right:-3.5rem;background:rgba(94,234,212,.2)}
.hero .container{position:relative}
.brand{display:flex;align-items:center;gap:.75rem;min-width:0}
.logo-box{flex-shrink:0;background:#fff;border-radius:1rem;padding:.375rem;
box-shadow:0 10px 15px -3px rgba(6,78,59,.25),0 4px 6px -4px rgba(6,78,59,.25)}
.logo-box svg{width:2.75rem;height:2.75rem;display:block}
.brand h1{font-size:1.125rem;line-height:1.75rem;font-weight:800;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.brand .co{font-size:.875rem;font-weight:700;color:#ecfdf5;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.brand .sub{font-size:.75rem;color:rgba(236,253,245,.9);
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hero-bar{margin-top:1rem;display:flex;align-items:center;justify-content:space-between;gap:.5rem}
.chip{display:inline-flex;align-items:center;gap:.375rem;border-radius:9999px;
background:rgba(255,255,255,.15);padding:.25rem .75rem;font-size:.75rem;font-weight:500;
color:#fff;--tw-ring:1px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.25);
backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.share-btn{display:inline-flex;align-items:center;gap:.375rem;border:0;cursor:pointer;
border-radius:9999px;background:#fff;padding:.375rem .875rem;font-size:.75rem;font-weight:700;
color:#047857;font-family:inherit;box-shadow:0 4px 6px -1px rgba(0,0,0,.1),0 2px 4px -2px rgba(0,0,0,.1);
transition:background .15s,transform .1s}
.share-btn:hover{background:#ecfdf5}
.share-btn:active{transform:scale(.95)}
/* ── منوی چسبان سرویس‌ها ── */
.tabbar{position:sticky;top:0;z-index:30;background:rgba(255,255,255,.92);
backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);
border-bottom:1px solid rgba(226,232,240,.8);
box-shadow:0 2px 12px rgba(15,23,42,.07)}
.tabrow{display:flex;gap:.5rem;overflow-x:auto;padding:.625rem 1rem;
scrollbar-width:none;-ms-overflow-style:none}
.tabrow::-webkit-scrollbar{display:none}
.tab{flex-shrink:0;display:inline-flex;align-items:center;gap:.375rem;cursor:pointer;
border:0;border-radius:.75rem;padding:.5rem .875rem;font-size:.75rem;font-weight:700;
background:#f1f5f9;color:#475569;font-family:inherit;transition:all .15s}
.tab:hover{background:#ecfdf5;color:#047857}
.tab.active{background:#059669;color:#fff;box-shadow:0 4px 6px -1px rgba(5,150,105,.25)}
.tab .badge{border-radius:9999px;padding:1px .375rem;font-size:.625rem;font-weight:700;
background:#fff;color:#64748b;box-shadow:inset 0 0 0 1px #e2e8f0}
.tab.active .badge{background:rgba(255,255,255,.25);color:#fff;box-shadow:none}
/* ── کارت‌ها و جدول‌ها ── */
.main{padding:1rem 1rem 2.5rem}
.main>.container>div{display:grid;gap:1rem}
.panel:not([hidden]){animation:reveal .3s ease-out}
@keyframes reveal{from{opacity:.5;transform:translateY(.5rem)}to{opacity:1;transform:none}}
.card{overflow:hidden;border-radius:1rem;border:1px solid #e2e8f0;background:#fff;
box-shadow:0 1px 2px 0 rgba(0,0,0,.05)}
.card-title{background:#475569;padding:.625rem 1rem;text-align:center;
font-size:13px;font-weight:800;color:#fff}
.blocks{display:grid;grid-template-columns:1fr;gap:.75rem;padding:.75rem}
@media(min-width:640px){.blocks{grid-template-columns:1fr 1fr}}
table.tt{width:100%;border-collapse:collapse}
.tt th{border:1px solid rgba(203,213,225,.7);background:#f1f5f9;padding:.375rem .5rem;
text-align:center;font-size:11px;font-weight:700;color:#475569}
.tt th.th-duration{background:rgba(226,232,240,.8);font-size:12px;font-weight:800;color:#334155}
.tt td{border:1px solid #e2e8f0;padding:.375rem .5rem;text-align:center;
font-size:.75rem;font-weight:700;color:#334155;font-variant-numeric:tabular-nums}
.tt td.dim{color:#475569}
.tt tbody tr:nth-child(even){background:rgba(248,250,252,.7)}
.plus{font-weight:900;color:#059669}
.plus-note{border-top:1px solid #f1f5f9;padding:.5rem 1rem;text-align:center;
font-size:11px;font-weight:500;color:#64748b}
/* ── راهنما و پاصفحه ── */
.hint{border-radius:1rem;border:1px solid #a7f3d0;background:rgba(236,253,245,.6);
padding:1rem}
.hint p{display:flex;align-items:flex-start;gap:.5rem;font-size:.75rem;line-height:1.5rem;color:#334155}
.hint p svg{flex-shrink:0;margin-top:.125rem;color:#047857}
.hint a{margin-top:.5rem;display:inline-flex;align-items:center;gap:.375rem;
font-size:.75rem;font-weight:600;color:#047857;text-decoration:none}
.hint a:hover{color:#065f46}
footer{padding-bottom:2rem;text-align:center;font-size:.75rem;line-height:1.25rem;color:#94a3b8}
footer .mirror{font-size:.6875rem;color:#cbd5e1}
a{text-decoration:none}
:focus-visible{outline:2px solid #059669;outline-offset:2px}
"""

JS = """
(function(){
'use strict';
var tabs=document.querySelectorAll('[data-svc]');
var panels=document.querySelectorAll('[data-panel]');
function activate(key){
  tabs.forEach(function(t){var on=t.getAttribute('data-svc')===key;
    t.classList.toggle('active',on);t.setAttribute('aria-selected',on?'true':'false');
    if(on)t.scrollIntoView({behavior:'smooth',inline:'center',block:'nearest'});});
  panels.forEach(function(p){p.hidden=p.getAttribute('data-panel')!==key;});
}
tabs.forEach(function(t){t.addEventListener('click',function(){activate(t.getAttribute('data-svc'));});});
var btn=document.getElementById('share-btn'),lbl=document.getElementById('share-label');
btn.addEventListener('click',function(){
  var url=window.location.origin+window.location.pathname;
  var name=document.querySelector('.brand .co').textContent;
  var text='تعرفه‌های سرویس اینترنت '+name+':\\n'+url;
  if(navigator.share){navigator.share({title:'تعرفه‌های '+name,text:text,url:url}).catch(function(){});return;}
  function copied(){lbl.textContent='لینک کپی شد';btn.classList.add('copied');
    setTimeout(function(){lbl.textContent='اشتراک‌گذاری';btn.classList.remove('copied');},1800);}
  if(navigator.clipboard&&navigator.clipboard.writeText){
    navigator.clipboard.writeText(text).then(copied).catch(function(){});
  }else{var ta=document.createElement('textarea');ta.value=text;document.body.appendChild(ta);
    ta.select();try{document.execCommand('copy');copied();}catch(e){}
    document.body.removeChild(ta);}
});
})();
"""


def build_html(data: dict, snapshot_dt: datetime) -> str:
    company = data.get("companyName") or "سامانه مدیریت فروش اینترنت"
    subtitle = data.get("companySubtitle") or "نمایندگی فروش اینترنت — استان گلستان"
    sections = build_sections(data)
    jy, jm, jd = to_jalali(snapshot_dt.year, snapshot_dt.month, snapshot_dt.day)
    update_fa = f"{jy}/{jm:02d}/{jd:02d}"
    version_fa = to_fa(SITE_VERSION).replace(".", "٫")

    # پنل اول بدون hidden — بقیه با JS عوض می‌شوند؛ بدون JS همه از طریق noscript نمایان‌اند
    panels = section_panels_html(sections)
    hint = f"""<div class="hint"><p>{icon('message-square-text', 16)}<span>برای ثبت سرویس جدید، تمدید یا اطلاع از تعرفه‌های به‌روز با پشتیبانی {company} تماس بگیرید.</span></p>
<a href="{PANEL_BOT_GUIDE}" target="_blank" rel="noopener">می‌خواهید اطلاع‌رسانی‌ها را در تلگرام، بله یا روبیکا دریافت کنید؟ راهنمای اتصال به ربات {icon('external-link', 14)}</a></div>"""

    fonts = "\n".join(
        f"@font-face{{font-family:'Vazirmatn';font-style:normal;font-weight:{w};"
        f"font-display:swap;src:url('{CDN}/Vazirmatn-{n}.woff2') format('woff2');}}"
        for w, n in ((400, "Regular"), (700, "Bold"), (800, "ExtraBold"))
    )

    return f"""<!doctype html>
<html dir="rtl" lang="fa">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>تعرفه‌های سرویس اینترنت | {company}</title>
<meta name="description" content="مشاهدهٔ همهٔ طرح‌ها و تعرفه‌های فعال سرویس‌های اینترنت — ADSL، VDSL، فیبر نوری، IP ثابت و ترافیک مازاد — با قیمت‌های به‌روز؛ صفحهٔ رسمی اطلاع‌رسانی تعرفه‌های {company}.">
<meta name="robots" content="index, follow">
<meta name="theme-color" content="#047857">
<meta property="og:type" content="website">
<meta property="og:locale" content="fa_IR">
<meta property="og:title" content="تعرفه‌های سرویس اینترنت | {company}">
<meta property="og:description" content="همهٔ طرح‌ها و تعرفه‌های فعال اینترنت با قیمت‌های به‌روز — یک‌ماهه، سه‌ماهه، شش‌ماهه و یک‌ساله.">
<meta property="og:image" content="{OG_IMAGE}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="تعرفه‌های سرویس اینترنت | {company}">
<meta name="twitter:description" content="همهٔ طرح‌ها و تعرفه‌های فعال اینترنت با قیمت‌های به‌روز.">
<meta name="twitter:image" content="{OG_IMAGE}">
<link rel="icon" type="image/svg+xml" href="{FAVICON}">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<style>
{fonts}
{CSS}
</style>
</head>
<body>
<div class="hero">
  <div class="bub b1"></div><div class="bub b2"></div>
  <div class="container">
    <div class="brand">
      <div class="logo-box">{BRAND_MARK}</div>
      <div style="min-width:0">
        <h1>تعرفه‌های سرویس اینترنت</h1>
        <p class="co">{company}</p>
        <p class="sub">{subtitle}</p>
      </div>
    </div>
    <div class="hero-bar">
      <span class="chip">{icon('calendar-days', 14)}<span>به‌روزرسانی: {to_fa(update_fa)}</span></span>
      <button type="button" id="share-btn" class="share-btn" aria-label="اشتراک‌گذاری صفحهٔ تعرفه‌ها">
        <span id="share-icon">{icon('share-2', 14)}</span><span id="share-label">اشتراک‌گذاری</span>
      </button>
    </div>
  </div>
</div>
<nav class="tabbar" aria-label="منوی سرویس‌ها"><div class="container">
  <div role="tablist" aria-label="نوع سرویس" class="tabrow">
{tabs_html(sections)}
  </div>
</div></nav>
<main class="main"><div class="container"><div style="margin-top:1rem">
{panels}
{hint}
</div></div></main>
<footer>
  <p>این صفحه از سوی {company} در اختیار مشترکین قرار می‌گیرد — نسخهٔ سامانه {version_fa}</p>
  <p class="mirror">آینهٔ خودکارِ صفحهٔ رسمی <a href="{PANEL_URL}" style="color:inherit">{PANEL_URL.replace("https://", "")}</a> — هر روز ساعت ۶ بامداد به‌روز می‌شود</p>
</footer>
<noscript><style>.panel[hidden]{{display:block}}</style></noscript>
<script>
{JS}
</script>
</body>
</html>
"""


def fetch_json(url: str, retries: int, timeout: int) -> dict:
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                       "User-Agent": "avand-tariffs-mirror/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status}")
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            print(f"  تلاش {attempt}/{retries} ناموفق: {exc}", flush=True)
            if attempt < retries:
                import time
                time.sleep(6)
    print(f"خواندن API ممکن نشد: {last_err}", flush=True)
    raise SystemExit(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=API_DEFAULT)
    ap.add_argument("--out", default=".")
    ap.add_argument("--data", help="مسیر فایل JSON محلی برای ساخت آفلاین (تست)")
    ap.add_argument("--retries", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=40)
    args = ap.parse_args()

    if args.data:
        with open(args.data, encoding="utf-8") as f:
            data = json.load(f)
        source = f"local:{args.data}"
    else:
        print(f"خواندن تعرفه‌ها از {args.api} …", flush=True)
        data = fetch_json(args.api, args.retries, args.timeout)
        source = args.api

    now = datetime.now(ZoneInfo("Asia/Tehran"))
    html = build_html(data, now)

    out = args.out
    os.makedirs(out, exist_ok=True)
    idx = os.path.join(out, "index.html")
    with open(idx, "w", encoding="utf-8") as f:
        f.write(html)
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    with open(os.path.join(out, "data", "tariffs.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    n_tariffs = sum(len(p["tariffs"]) for p in data["plans"])
    jy, jm, jd = to_jalali(now.year, now.month, now.day)
    print(f"ساخته شد: {idx} — {len(data['plans'])} طرح / {n_tariffs} تعرفه — "
          f"اسنپ‌شات {jy}/{jm:02d}/{jd:02d} (منبع: {source})", flush=True)


if __name__ == "__main__":
    main()
