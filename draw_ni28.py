#!/usr/bin/env python3
"""NI28 v1 — draw 'The World in One Day', Saturday 28 November 2026.
Template A (mang family) + the 5 fixes from the 28 Nov improvement brief.
Renders a deterministic 1024x1024 PNG. Run: python3 draw_ni28.py [out.png]
Prints a validation report; exits non-zero on any layout violation.
"""
import sys, math, hashlib, os
from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 1024
OUT = sys.argv[1] if len(sys.argv) > 1 else "entry.png"

# ---------------- fonts ----------------
FD = "/usr/share/fonts/truetype/dejavu/"
LIB = "/usr/share/fonts/truetype/liberation/"
# DejaVu files vanish from this VM mid-build (seen in NI27 v12 too);
# fall back to the metrically-close Liberation equivalents so a render
# never dies on a missing file. Only Serif-Italic is missing right now.
FALLBACK = {
    "DejaVuSerif-Italic.ttf": "LiberationSerif-Italic.ttf",
    "DejaVuSerif-Bold.ttf": "LiberationSerif-Bold.ttf",
    "DejaVuSerif.ttf": "LiberationSerif-Regular.ttf",
    "DejaVuSans-Bold.ttf": "LiberationSans-Bold.ttf",
    "DejaVuSans.ttf": "LiberationSans-Regular.ttf",
    "DejaVuSansCondensed-Bold.ttf": "LiberationSans-Bold.ttf",
    "DejaVuSansCondensed.ttf": "LiberationSans-Regular.ttf",
}
def F(name, size):
    path = FD + name
    if not os.path.exists(path):
        path = LIB + FALLBACK.get(name, name)
    return ImageFont.truetype(path, size)
SERIF_B = lambda s: F("DejaVuSerif-Bold.ttf", s)
SERIF   = lambda s: F("DejaVuSerif.ttf", s)
SERIF_I = lambda s: F("DejaVuSerif-Italic.ttf", s)
SANS_B  = lambda s: F("DejaVuSans-Bold.ttf", s)
SANS    = lambda s: F("DejaVuSans.ttf", s)
SANS_C  = lambda s: F("DejaVuSansCondensed.ttf", s)
SANS_CB = lambda s: F("DejaVuSansCondensed-Bold.ttf", s)

# ---------------- palette ----------------
PAPER   = (246, 241, 229)
INK     = (26, 26, 26)
NAVY    = (31, 42, 68)
RED     = (179, 35, 27)
GOLD    = (201, 162, 39)
RULE    = (180, 172, 150)
GREY    = (110, 105, 90)
WHITE   = (255, 255, 255)
BLACK   = (10, 10, 10)
GREEN   = (46, 125, 50)
AMBER   = (181, 118, 42)
SLATE   = (90, 110, 138)
SEA     = (214, 228, 236)
LAND    = (232, 222, 196)
LAND_D  = (214, 200, 168)

REGION_COLORS = {
    "N. AMERICA": (46, 109, 164), "LATIN AMERICA": (122, 74, 158),
    "EUROPE": (47, 93, 138), "MIDDLE EAST": (181, 118, 42),
    "AFRICA": (74, 125, 58), "S. & C. ASIA": (160, 58, 92),
    "EAST ASIA": (138, 47, 47), "SE ASIA": (47, 125, 109),
    "OCEANIA": (90, 110, 138), "WORLD": (102, 102, 102),
}
BADGE_FILL = {"DONE": GREEN, "SAID": AMBER, "REPORT": SLATE,
              "OFFICIAL": (34, 94, 48), "CONFIRMED": GREEN}

VIOLATIONS = []
def fail(msg):
    VIOLATIONS.append(msg)
    print("VIOLATION:", msg)

# ---------------- text helpers ----------------
def wrap(draw, text, font, max_w):
    """Greedy wrap; returns list of lines. Flags a word wider than max_w."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            if draw.textlength(w, font=font) > max_w:
                fail(f"word too wide for box: '{w}' ({draw.textlength(w, font=font):.0f} > {max_w})")
                lines.append(w)
                cur = ""
            else:
                cur = w
    if cur:
        lines.append(cur)
    return lines

def draw_wrapped(draw, x, y, text, font, color, max_w, leading=None, max_lines=None, tag=""):
    """Draw wrapped text; returns bottom y. Fails on overflow past max_lines."""
    if leading is None:
        leading = int(font.size * 1.25)
    lines = wrap(draw, text, font, max_w)
    if max_lines is not None and len(lines) > max_lines:
        fail(f"{tag}: needs {len(lines)} lines, max {max_lines}: '{text[:60]}'")
        lines = lines[:max_lines]
    for ln in lines:
        draw.text((x, y), ln, font=font, fill=color)
        y += leading
    return y

def text_w(draw, text, font):
    return draw.textlength(text, font=font)

def fit_size(draw, text, font_fn, max_w, start, minimum=8):
    """Largest size <= start whose text fits max_w."""
    s = start
    while s > minimum and text_w(draw, text, font_fn(s)) > max_w:
        s -= 1
    if text_w(draw, text, font_fn(s)) > max_w:
        fail(f"cannot fit at min size: '{text[:50]}'")
    return s

def orphan_check(lines, tag):
    """No lone short word on the last line of a headline."""
    if len(lines) >= 2:
        last = lines[-1].strip()
        if len(last.split()) == 1 and len(last) <= 5:
            fail(f"{tag}: orphan last line '{last}'")

def pill(draw, x, y, text, font, fg, bg, pad_x=5, pad_y=2):
    w = int(text_w(draw, text, font)) + 2 * pad_x
    h = font.size + 2 * pad_y
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=bg)
    draw.text((x + pad_x, y + pad_y - 1), text, font=font, fill=fg)
    return w, h

def badge(draw, x, y, word):
    """Claim badge pill, returns width."""
    f = SANS_CB(10)
    w, h = pill(draw, x, y, word, f, WHITE, BADGE_FILL[word], pad_x=5, pad_y=2)
    return w

def badge_w(draw, word):
    """Width a badge pill would occupy (for right-alignment before drawing)."""
    return int(text_w(draw, word, SANS_CB(10))) + 10

# ---------------- flags (schematic, 14x10) ----------------
# ("h", [stripes top->bottom]) / ("v", [left->right]) / ("cross", bg, cross) / ("solid", color)
FLAGS = {
    "YE": ("h", [(206, 17, 38), (255, 255, 255), (0, 0, 0)]),
    "RU": ("h", [(255, 255, 255), (0, 57, 166), (213, 0, 50)]),
    "AL": ("solid", (213, 0, 50)),
    "SE": ("cross", (0, 106, 167), (254, 204, 0)),
    "EU": ("solid", (0, 51, 153)),
    "GR": ("h", [(13, 94, 175), (255, 255, 255), (13, 94, 175), (255, 255, 255), (13, 94, 175)]),
    "GB": ("cross", (1, 33, 105), (200, 16, 46)),
    "SA": ("solid", (0, 122, 61)),
    "IR": ("h", [(35, 159, 64), (255, 255, 255), (218, 0, 0)]),
    "PS": ("h", [(0, 0, 0), (255, 255, 255), (0, 122, 61)]),
    "NG": ("v", [(0, 135, 81), (255, 255, 255), (0, 135, 81)]),
    "SS": ("h", [(0, 0, 0), (213, 0, 50), (0, 122, 61)]),
    "SN": ("v", [(0, 133, 63), (252, 209, 22), (222, 0, 49)]),
    "IN": ("h", [(255, 153, 51), (255, 255, 255), (19, 136, 8)]),
    "BD": ("solid", (0, 106, 78)),
    "KR": ("solid", (255, 255, 255)),
    "JP": ("solid", (255, 255, 255)),
    "TL": ("solid", (220, 20, 60)),
    "CA": ("v", [(255, 0, 0), (255, 255, 255), (255, 0, 0)]),
    "US": ("h", [(178, 34, 52), (255, 255, 255), (178, 34, 52), (255, 255, 255), (178, 34, 52)]),
    "PE": ("v", [(215, 0, 47), (255, 255, 255), (215, 0, 47)]),
    "MX": ("v", [(0, 104, 71), (255, 255, 255), (206, 17, 38)]),
    "BR": ("solid", (0, 156, 59)),
    "ZA": ("h", [(222, 0, 49), (255, 255, 255), (0, 122, 61)]),
    "CL": ("h", [(255, 255, 255), (213, 0, 50)]),
}
def draw_flag(draw, x, y, code):
    w, h = 14, 10
    spec = FLAGS.get(code, ("solid", (150, 150, 150)))
    draw.rectangle([x, y, x + w, y + h], outline=(90, 85, 70), width=1)
    if spec[0] == "h":
        n = len(spec[1])
        for i, c in enumerate(spec[1]):
            draw.rectangle([x + 1, y + 1 + i * (h - 1) // n, x + w - 1,
                            y + 1 + (i + 1) * (h - 1) // n], fill=c)
    elif spec[0] == "v":
        n = len(spec[1])
        for i, c in enumerate(spec[1]):
            draw.rectangle([x + 1 + i * (w - 1) // n, y + 1, x + 1 + (i + 1) * (w - 1) // n,
                            y + h - 1], fill=c)
    elif spec[0] == "cross":
        draw.rectangle([x + 1, y + 1, x + w - 1, y + h - 1], fill=spec[1])
        draw.rectangle([x + 1, y + 4, x + w - 1, y + 6], fill=spec[2])
        draw.rectangle([x + 6, y + 1, x + 8, y + h - 1], fill=spec[2])
    else:
        draw.rectangle([x + 1, y + 1, x + w - 1, y + h - 1], fill=spec[1])
        draw.ellipse([x + 5, y + 3, x + 9, y + 7], fill=(255, 255, 255))

# ---------------- world map ----------------
# Simplified continent polygons as (lon, lat). Equirectangular, lat 75..-55.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-75, 73), (-60, 60), (-55, 47),
     (-70, 42), (-75, 35), (-80, 26), (-90, 21), (-97, 16), (-105, 20), (-115, 28),
     (-125, 40), (-125, 49), (-140, 60), (-155, 58), (-165, 60)],
    [(-80, 10), (-77, 4), (-80, -3), (-81, -6), (-70, -18), (-70, -30), (-65, -41),
     (-62, -52), (-68, -55), (-66, -47), (-58, -38), (-48, -28), (-40, -20), (-35, -8),
     (-40, -3), (-50, 0), (-60, 5), (-70, 10)],
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (30, 31), (35, 28), (43, 12),
     (51, 11), (48, 2), (40, -10), (35, -20), (30, -29), (20, -35), (15, -27),
     (12, -18), (9, -1), (9, 4), (-8, 4), (-13, 8), (-17, 12)],
    [(-10, 36), (-9, 43), (-2, 48), (-5, 50), (0, 51), (5, 53), (8, 57), (10, 59),
     (18, 56), (21, 55), (24, 59), (28, 60), (30, 62), (32, 70), (40, 68), (55, 68),
     (70, 72), (90, 75), (110, 76), (130, 72), (150, 70), (170, 66), (178, 65),
     (170, 60), (162, 56), (158, 52), (142, 50), (140, 40), (135, 35), (130, 32),
     (127, 35), (122, 38), (120, 32), (115, 23), (108, 18), (105, 10), (100, 8),
     (97, 16), (92, 21), (88, 22), (80, 15), (76, 10), (72, 20), (66, 25), (60, 25),
     (57, 26), (52, 28), (48, 30), (44, 29), (40, 36), (36, 36), (30, 36), (26, 38),
     (22, 37), (18, 40), (12, 44), (8, 44), (3, 43), (0, 40), (-2, 37), (-6, 36)],
    [(113, -22), (114, -30), (115, -35), (124, -33), (130, -32), (137, -35), (140, -38),
     (147, -39), (150, -37), (153, -27), (146, -19), (142, -11), (136, -12), (132, -12),
     (130, -13), (126, -14), (122, -17), (118, -20)],
    [(-5, 50), (-3, 53), (-5, 56), (-2, 58), (0, 53), (1, 51)],
    [(130, 31), (132, 33), (135, 34), (138, 35), (140, 38), (141, 41), (143, 43), (141, 45)],
    [(95, 5), (100, 0), (105, -5), (110, -7), (115, -8), (120, -10), (125, -9), (130, -3),
     (135, -4), (140, -8), (138, -2), (132, 0), (128, 2), (122, 0), (118, 0), (112, -7),
     (106, -6), (100, -2)],
    [(167, -45), (170, -42), (173, -40), (176, -38), (178, -37), (175, -40), (172, -43), (168, -46)],
    [(-59, -51), (-57, -51), (-57, -53), (-59, -53)],
    [(23.5, 35.6), (26.5, 35.6), (26.5, 35.0), (23.5, 35.0)],
    [(32, 32), (36, 32), (36, 29), (32, 29)],
]
def point_in_poly(lon, lat, poly):
    inside, n = False, len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]; xj, yj = poly[j]
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside
def on_land(lon, lat):
    return any(point_in_poly(lon, lat, p) for p in CONTINENTS)

# ---------------- story data (41 stories, all 28 Nov 2026) ----------------
LEADS = [
    dict(n=1, region="EAST ASIA", cat="ELECTION", badge="DONE", sources="AP, CNA tally",
         punch="53.7% IN TAIPEI",
         head="KMT keeps Taipei after Taiwan vote",
         deck="Chiang Wan-an is re-elected mayor, 53.7%; DPP gains seats; nuclear referendum passes.",
         why="DPP concedes; two recounts sought.",
         scene="taipei"),
    dict(n=2, region="S. & C. ASIA", cat="DISASTER", badge="DONE", sources="AP, Reuters",
         punch="10 DEAD, 110 HURT",
         head="Afghan school blast kills 10, officials say",
         deck="Mining-explosives depot blast beside a middle school in Asadabad, Kunar; 110 hurt.",
         why="Official blames depot negligence.",
         scene="kunar"),
    dict(n=3, region="EUROPE", cat="WAR", badge="SAID", sources="Reuters, AP",
         punch="1,246 DRONES CLAIMED",
         head="Russia claims record 1,246 drones downed",
         deck="Moscow says overnight record; Ukraine reports 9 killed in Kyiv.",
         why="Among the war's highest counts: AP.",
         scene="kyiv"),
]
MIDS = [
    dict(n=4, region="OCEANIA", cat="ELECTION", badge="DONE", sources="AAP, Xinhua",
         chip="12 YEARS", loc="MELBOURNE",
         head="Victoria votes Labor out after 12 years",
         deck="Coalition wins a majority; Carroll loses his seat.",
         scene="victoria"),
    dict(n=5, region="LATIN AMERICA", cat="LAW", badge="OFFICIAL", sources="Reuters, UN News",
         chip="18-3", loc="FALKLANDS",
         head="Tribunal rejects Argentina on Falklands oil",
         deck="18-3: no say over sovereignty; UK drilling goes on.",
         scene="falklands"),
    dict(n=6, region="SE ASIA", cat="WAR", badge="SAID", sources="AFP, BBC",
         chip="~20 DEAD", loc="MOE BYE",
         head="Myanmar strike hits wedding; about 20 dead",
         deck="Witnesses: about 20 dead at Moe Bye.",
         scene="myanmar"),
    dict(n=7, region="MIDDLE EAST", cat="POLITICS", badge="SAID", sources="Reuters, CNN",
         chip="UNITY OFFER", loc="JERUSALEM",
         head="Netanyahu offers rival Eisenkot first turn",
         deck="Made on X; Eisenkot has not accepted.",
         scene="knesset"),
    dict(n=8, region="N. AMERICA", cat="BUSINESS", badge="CONFIRMED", sources="Reuters",
         chip="$13.1BN", loc="NEW YORK",
         head="Black Friday online spend hits record $13.1bn",
         deck="Adobe: online takings up 11.1%, beating $12.9bn forecast.",
         scene="blackfriday"),
    dict(n=9, region="MIDDLE EAST", cat="WAR", badge="REPORT", sources="AP",
         chip="MSF CLINIC HIT", loc="GAZA CITY",
         head="Two MSF guards buried after Gaza strike",
         deck="Mourners bury two watchmen; MSF says the clinic was marked.",
         scene="gaza"),
    dict(n=10, region="EUROPE", cat="MIGRATION", badge="OFFICIAL", sources="Reuters",
         chip="~1,000 RESCUED", loc="CRETE",
         head="Greece rescues about 1,000 off Crete in a day",
         deck="41 rescued, two bodies found; Gavdos: 2 dead, 41 rescued.",
         scene="crete"),
    dict(n=11, region="AFRICA", cat="HEALTH", badge="OFFICIAL", sources="Al Jazeera",
         chip="FIRST mRNA TRIAL", loc="ENTEBBE",
         head="Uganda starts Africa's first mRNA Ebola trial",
         deck="Moderna shot targets Bundibugyo Ebola.",
         scene="lab"),
    dict(n=12, region="LATIN AMERICA", cat="SPORT", badge="DONE", sources="Flashscore",
         chip="1-0", loc="MONTEVIDEO",
         head="Palmeiras win the Copa Libertadores",
         deck="Sosa scores v Estudiantes, Montevideo.",
         scene="libertadores"),
    dict(n=13, region="WORLD", cat="SCIENCE", badge="DONE", sources="Xinhua",
         chip="CREW HANDOVER", loc="ORBIT",
         head="Tiangong crews hand over in orbit",
         deck="Pakistan's Zeeshan Ali due home in days.",
         scene="tiangong"),
]
# (n, headline, source, flag code)
ALSO = [
    (14, "Gulf of Aden: gunmen board ship, then leave", "UKMTO", "YE"),
    (15, "Novosibirsk: Kyiv says refinery hit", "Al Jazeera", "RU"),
    (16, "Tirana: student protest turns violent", "Reuters", "AL"),
    (17, "Stockholm: Saab's \u20ac450m Ukraine radars", "Reuters", "SE"),
    (18, "Brussels: EU delays hybrid CO2 rule", "Reuters", "EU"),
    (19, "Gavdos: 2 migrants dead, 41 rescued", "Reuters", "GR"),
    (20, "Manchester: Brentford win 4-0 at United", "Reuters", "GB"),
    (21, "Riyadh: Houthi missile intercepted", "Reuters", "SA"),
    (22, "Tehran: Hormuz stays shut, army says", "Press TV", "IR"),
    (23, "Bethlehem: Christmas season opens", "AP", "PS"),
    (24, "Lagos: Senator Adebute dies at 56", "BusinessDay", "NG"),
    (25, "Juba: voter sign-up extended", "Eastleigh Voice", "SS"),
    (26, "Saly: Senegal beat Ghana 4-2, beach soccer", "CAF", "SN"),
    (27, "Bhopal: India women win hockey title", "Hockey India", "IN"),
    (28, "Savar: garment workers back after unrest", "TBS", "BD"),
    (29, "Donghae: Lee breaks ground on AI data hub", "Yonhap", "KR"),
    (30, "Tokyo: Malinin wins NHK Trophy skating", "Reuters", "JP"),
    (31, "Kamchatka: M6.7 quake, no damage reported", "USGS", "RU"),
    (32, "Dili: Timor-Leste marks 51 years", "Presidency", "TL"),
    (33, "Texas: Canada reach Women's World Cup", "AP", "CA"),
    (34, "Washington: Trump calls storm 'Act of God'", "WUTV", "US"),
    (35, "Piura: rivers burst in Peru and Ecuador", "AP", "PE"),
    (36, "Tabasco: 3 Pemex platforms sail", "Presidencia", "MX"),
    (37, "Brazil: Lula defends finance pick", "Correio da Manh\u00e3", "BR"),
    (38, "South Africa: state funeral for Mlambo-Ngcuka", "Presidency", "ZA"),
    (39, "Peru: military helicopter crash kills 8", "BBC", "PE"),
    (40, "New York: Macy's 100th parade marches two days late", "AP", "US"),
    (41, "Atacama: telescope images a black hole's jet", "Phys.org", "CL"),
]
REGIONS = [("N. AMERICA", 4), ("LATIN AMERICA", 6), ("EUROPE", 9), ("MIDDLE EAST", 6),
           ("AFRICA", 5), ("S. & C. ASIA", 3), ("EAST ASIA", 3), ("SE ASIA", 2),
           ("OCEANIA", 1), ("WORLD", 2)]
UTC_SLOTS = [
    ("01:24", "Houthi missile down"), ("04:33", "Kunar depot blast"),
    ("06:19", "Drones hit Kyiv"), ("09:42", "Myanmar strike"),
    ("16:20", "Taiwan count final"), ("20:00", "Libertadores final"),
]
NUMBERS = [("53.7%", "KMT's vote in Taipei"), ("110", "hurt in Kunar blast"),
           ("1,246", "drones: Russia's claim"), ("12 yrs", "of Labor end, Victoria"),
           ("18-3", "sea tribunal ruling"), ("100th", "Macy's parade, NYC")]
# (n, lat, lon) for the 13 pictured stories
PINS = [(1, 25.03, 121.56), (2, 34.87, 71.15), (3, 50.45, 30.52),
        (4, -37.81, 144.96), (5, -51.70, -57.85), (6, 19.10, 97.00),
        (7, 31.77, 35.21), (8, 40.71, -74.00), (9, 31.50, 34.47),
        (10, 35.30, 25.20), (11, 0.05, 32.46), (12, -34.90, -56.16),
        (13, 40.96, 100.28)]
DATE_CHECK = ("Every story happened or was first reported on Saturday 28 November 2026. "
    "Left out, from an earlier day: EU budget summit (Thu 27 Nov) \u00b7 Kenya cult verdict "
    "(Fri 27 Nov) \u00b7 Germany \u20ac556bn budget (Fri 27 Nov) \u00b7 ICJ Rohingya ruling (21 Nov) \u00b7 "
    "$6.3bn crypto theft (29 Oct). Markets were closed on Saturday: no closing prices shown.")
FIELDS = ("23 FIELDS: election, disaster, war, law, politics, business, health, migration, "
    "sport, science, culture, memorial, energy, climate, technology, quake, anniversary, "
    "obituary, labour, weather, courts, trade, space.")

# ---------------- scenes (flat-color, one per pictured story) ----------------
def _sky(d, x, y, w, h, bands):
    n = len(bands)
    for i, c in enumerate(bands):
        d.rectangle([x, y + i * h // n, x + w, y + (i + 1) * h // n], fill=c)

def _building(d, x, y, w, h, color, win=(255, 240, 180)):
    d.rectangle([x, y, x + w, y + h], fill=color)
    for wy in range(y + 8, y + h - 6, 12):
        for wx in range(x + 6, x + w - 5, 12):
            d.rectangle([wx, wy, wx + 5, wy + 7], fill=win)

def scene_taipei(d, x, y, w, h):
    _sky(d, x, y, w, h, [(233, 150, 90), (245, 190, 130), (250, 220, 170)])
    d.ellipse([x + w - 32, y + 8, x + w - 8, y + 32], fill=(255, 244, 200))
    for bx, bw, bh in [(x + 4, 26, 70), (x + 34, 30, 90), (x + w - 70, 24, 62), (x + w - 40, 28, 80)]:
        _building(d, bx, y + h - bh, bw, bh, (70, 70, 95))
    cx = x + w // 2 - 14
    for i, ww in enumerate([56, 48, 40, 32, 24]):
        d.rectangle([cx + (56 - ww) // 2, y + 12 + i * 16, cx + (56 - ww) // 2 + ww,
                     y + 26 + i * 16], fill=(40, 55, 90))
    d.polygon([(cx + 24, y + 12), (cx + 28, y - 2), (cx + 32, y + 12)], fill=(40, 55, 90))
    d.rectangle([x + 12, y + h - 62, x + 62, y + h - 34], fill=(179, 35, 27))
    d.rectangle([x + 12, y + h - 68, x + 62, y + h - 62], fill=(140, 20, 18))
    d.text((x + 20, y + h - 58), "VOTE", font=SANS_B(11), fill=WHITE)
    d.text((x + 52, y + h - 58), "\u2713", font=SANS_B(11), fill=WHITE)

def scene_kunar(d, x, y, w, h):
    _sky(d, x, y, w, h, [(170, 205, 225), (215, 228, 235)])
    d.polygon([(x, y + h), (x + 60, y + 20), (x + 120, y + h)], fill=(140, 150, 160))
    d.polygon([(x + w - 130, y + h), (x + w - 60, y + 30), (x + w, y + h)], fill=(160, 168, 175))
    d.rectangle([x + 90, y + 62, x + 230, y + h - 22], fill=(214, 190, 150))
    d.polygon([(x + 84, y + 62), (x + 160, y + 38), (x + 236, y + 62)], fill=(150, 60, 45))
    d.rectangle([x + 150, y + 46, x + 170, y + 62], fill=(240, 240, 235))
    d.text((x + 152, y + 48), "S", font=SANS_B(10), fill=(150, 60, 45))
    for wx in range(x + 100, x + 224, 18):
        d.rectangle([wx, y + 74, wx + 10, y + 86], fill=(90, 90, 100))
    d.rectangle([x + 8, y + h - 54, x + 78, y + h - 34], fill=WHITE)
    d.rectangle([x + 22, y + h - 50, x + 30, y + h - 38], fill=(200, 30, 30))
    d.rectangle([x + 14, y + h - 46, x + 38, y + h - 42], fill=(200, 30, 30))
    d.ellipse([x + 16, y + h - 34, x + 24, y + h - 26], fill=(30, 30, 30))
    d.ellipse([x + 62, y + h - 34, x + 70, y + h - 26], fill=(30, 30, 30))
    for i, r in enumerate([10, 16, 24]):
        d.ellipse([x + w - 66 - r, y + 12 - r // 2, x + w - 66 + r, y + 12 + r // 2],
                  fill=(205, 205, 205))

def scene_kyiv(d, x, y, w, h):
    _sky(d, x, y, w, h, [(16, 20, 44), (24, 30, 60), (30, 38, 72)])
    for sx, sy in [(x + 20, y + 14), (x + 90, y + 8), (x + 180, y + 18), (x + 260, y + 10),
                   (x + 300, y + 26), (x + 140, y + 30)]:
        d.ellipse([sx, sy, sx + 2, sy + 2], fill=WHITE)
    for bx, bw, bh in [(x + 6, 30, 46), (x + 40, 22, 62), (x + 66, 34, 52), (x + 240, 28, 58),
                       (x + 272, 34, 66), (x + 300, 22, 44)]:
        d.rectangle([bx, y + h - bh, bx + bw, y + h], fill=(8, 10, 22))
        for wy in range(y + h - bh + 6, y + h - 4, 10):
            for wx in range(bx + 4, bx + bw - 3, 9):
                d.rectangle([wx, wy, wx + 3, wy + 4], fill=(255, 210, 110))
    for dx, dy in [(x + 130, y + 22), (x + 210, y + 34), (x + 170, y + 12)]:
        d.ellipse([dx - 3, dy - 3, dx + 3, dy + 3], fill=(220, 220, 220))
        d.line([dx - 8, dy, dx + 8, dy], fill=(220, 220, 220), width=1)
        d.line([dx, dy - 8, dx, dy + 8], fill=(220, 220, 220), width=1)
    for ex, ey, r in [(x + 150, y + 62, 16), (x + 230, y + 52, 12)]:
        for k in range(8):
            a = k * 3.14159 / 4
            d.line([ex, ey, ex + r * math.cos(a), ey + r * math.sin(a)],
                   fill=(255, 170, 40), width=2)
        d.ellipse([ex - 5, ey - 5, ex + 5, ey + 5], fill=(255, 210, 90))

def scene_victoria(d, x, y, w, h):
    _sky(d, x, y, w, h, [(150, 195, 225), (200, 225, 240)])
    d.ellipse([x + w - 34, y + 8, x + w - 10, y + 32], fill=(255, 246, 200))
    d.rectangle([x + 70, y + 44, x + 250, y + h - 20], fill=(232, 222, 200))
    d.polygon([(x + 66, y + 44), (x + 160, y + 22), (x + 254, y + 44)], fill=(120, 90, 60))
    d.ellipse([x + 148, y + 12, x + 172, y + 30], fill=(180, 160, 120))
    for cx in range(x + 82, x + 244, 22):
        d.rectangle([cx, y + 56, cx + 8, y + h - 20], fill=(250, 246, 235))
    d.rectangle([x + 150, y + h - 42, x + 170, y + h - 20], fill=(90, 70, 50))
    d.ellipse([x + 16, y + h - 34, x + 44, y + h - 6], fill=(70, 130, 70))
    d.ellipse([x + 280, y + h - 30, x + 304, y + h - 6], fill=(70, 130, 70))
    d.rectangle([x + 8, y + h - 26, x + 40, y + h - 8], fill=(46, 109, 164))
    d.text((x + 13, y + h - 23), "VOTE", font=SANS_B(8), fill=WHITE)

def scene_falklands(d, x, y, w, h):
    _sky(d, x, y, w, h, [(140, 190, 220), (190, 220, 235)])
    d.rectangle([x, y + h - 52, x + w, y + h], fill=(38, 90, 130))
    for wy in [y + h - 44, y + h - 30, y + h - 16]:
        d.line([x, wy, x + w, wy], fill=(120, 180, 210), width=2)
    d.rectangle([x + 90, y + 52, x + 240, y + h - 52], fill=(60, 60, 70))
    for lx in [x + 110, x + 150, x + 190, x + 220]:
        d.rectangle([lx, y + h - 52, lx + 6, y + 86], fill=(50, 50, 60))
    d.polygon([(x + 150, y + 26), (x + 186, y + 26), (x + 176, y + 52), (x + 160, y + 52)],
              fill=(80, 80, 95))
    d.line([x + 168, y + 26, x + 168, y + 10], fill=(50, 50, 60), width=2)
    d.polygon([(x + 168, y + 10), (x + 186, y + 15), (x + 168, y + 20)], fill=(200, 40, 40))
    for fx, fy in [(x + 200, y + 34), (x + 216, y + 42)]:
        for k in range(6):
            a = k * 3.14159 / 3
            d.line([fx, fy, fx + 7 * math.cos(a), fy + 7 * math.sin(a)],
                   fill=(255, 150, 30), width=2)

def scene_myanmar(d, x, y, w, h):
    _sky(d, x, y, w, h, [(240, 200, 140), (250, 225, 180)])
    d.polygon([(x, y + h), (x + 70, y + 30), (x + 150, y + h)], fill=(120, 140, 110))
    d.polygon([(x + w - 150, y + h), (x + w - 60, y + 40), (x + w, y + h)], fill=(140, 155, 125))
    for hx, hw in [(x + 20, 52), (x + 90, 60), (x + 170, 56), (x + 250, 50)]:
        d.rectangle([hx, y + h - 52, hx + hw, y + h - 18], fill=(190, 160, 120))
        d.polygon([(hx - 4, y + h - 52), (hx + hw // 2, y + h - 72), (hx + hw + 4, y + h - 52)],
                  fill=(140, 70, 50))
        d.rectangle([hx + hw // 2 - 5, y + h - 34, hx + hw // 2 + 5, y + h - 18], fill=(90, 60, 40))
    for i, (sx, sy, r) in enumerate([(x + 130, y + 26, 12), (x + 150, y + 14, 16), (x + 176, y + 26, 13)]):
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(150, 150, 150))
    d.rectangle([x + 8, y + h - 12, x + w - 8, y + h - 6], fill=(110, 100, 80))

def scene_knesset(d, x, y, w, h):
    _sky(d, x, y, w, h, [(165, 200, 225), (210, 228, 238)])
    d.rectangle([x + 60, y + 50, x + 260, y + h - 18], fill=(235, 228, 210))
    d.polygon([(x + 56, y + 50), (x + 160, y + 28), (x + 264, y + 50)], fill=(110, 85, 60))
    d.ellipse([x + 146, y + 16, x + 174, y + 36], fill=(170, 150, 110))
    for cx in range(x + 72, x + 252, 24):
        d.rectangle([cx, y + 62, cx + 9, y + h - 18], fill=(250, 246, 236))
    for fx in [x + 24, x + 286]:
        d.line([fx, y + 30, fx, y + h - 18], fill=(60, 60, 60), width=2)
        d.rectangle([fx, y + 30, fx + 26, y + 46], fill=WHITE)
        d.rectangle([fx, y + 36, fx + 26, y + 40], fill=(0, 56, 184))
        d.ellipse([fx + 10, y + 31, fx + 16, y + 45], outline=(0, 56, 184), width=1)

def scene_blackfriday(d, x, y, w, h):
    _sky(d, x, y, w, h, [(200, 190, 210), (225, 215, 225)])
    d.rectangle([x + 20, y + 30, x + w - 20, y + h - 24], fill=(150, 40, 50))
    for i in range(6):
        d.polygon([(x + 20 + i * 48, y + 30), (x + 44 + i * 48, y + 30),
                   (x + 38 + i * 48, y + 48), (x + 26 + i * 48, y + 48)],
                  fill=(255, 255, 255) if i % 2 == 0 else (240, 200, 60))
    d.rectangle([x + 40, y + 58, x + w - 40, y + h - 24], fill=(60, 45, 60))
    for wx in range(x + 52, x + w - 60, 44):
        d.rectangle([wx, y + 66, wx + 32, y + h - 36], fill=(255, 220, 120))
    for bx, bc in [(x + 30, (179, 35, 27)), (x + 70, (46, 109, 164)), (x + 110, (201, 162, 39)),
                   (x + 230, (74, 125, 58)), (x + 268, (122, 74, 158))]:
        d.rectangle([bx, y + h - 40, bx + 30, y + h - 8], fill=bc)
        d.arc([bx + 8, y + h - 50, bx + 22, y + h - 34], 180, 360, fill=(60, 60, 60), width=2)

def scene_gaza(d, x, y, w, h):
    _sky(d, x, y, w, h, [(240, 170, 110), (245, 205, 150), (250, 230, 200)])
    d.rectangle([x + 30, y + 56, x + 210, y + h - 18], fill=(245, 242, 235))
    d.rectangle([x + 30, y + 56, x + 210, y + 66], fill=(200, 60, 50))
    d.rectangle([x + 96, y + 76, x + 144, y + h - 18], fill=(90, 80, 70))
    d.rectangle([x + 106, y + 84, x + 134, y + 94], fill=WHITE)
    d.rectangle([x + 114, y + 80, x + 126, y + 98], fill=(200, 30, 30))
    d.rectangle([x + 108, y + 88, x + 132, y + 90], fill=(200, 30, 30))
    for wx in range(x + 42, x + 90, 16):
        d.rectangle([wx, y + 76, wx + 10, y + 90], fill=(140, 140, 150))
    for wx in range(x + 156, x + 200, 16):
        d.rectangle([wx, y + 76, wx + 10, y + 90], fill=(140, 140, 150))
    d.rectangle([x + 226, y + 20, x + 238, y + h - 18], fill=(220, 205, 180))
    d.polygon([(x + 222, y + 20), (x + 232, y + 6), (x + 242, y + 20)], fill=(180, 140, 100))
    d.rectangle([x + 252, y + 40, x + 262, y + h - 18], fill=(200, 180, 150))
    d.ellipse([x + 250, y + 30, x + 264, y + 44], fill=(200, 180, 150))

def scene_crete(d, x, y, w, h):
    _sky(d, x, y, w, h, [(140, 195, 225), (190, 220, 238)])
    d.rectangle([x, y + h - 58, x + w, y + h], fill=(36, 96, 140))
    for wy in [y + h - 48, y + h - 34, y + h - 20]:
        d.line([x, wy, x + w, wy], fill=(140, 195, 225), width=2)
    d.polygon([(x + 60, y + h - 44), (x + 240, y + h - 44), (x + 225, y + h - 24),
               (x + 75, y + h - 24)], fill=(230, 90, 30))
    d.rectangle([x + 100, y + h - 66, x + 200, y + h - 44], fill=(250, 250, 250))
    d.rectangle([x + 140, y + h - 80, x + 160, y + h - 66], fill=(220, 220, 220))
    for px, py in [(x + 120, y + h - 70), (x + 180, y + h - 70)]:
        d.ellipse([px, py, px + 8, py + 10], fill=(40, 40, 40))
    d.ellipse([x + 250, y + h - 52, x + 280, y + h - 22], outline=(255, 255, 255), width=4)
    d.ellipse([x + 250, y + h - 52, x + 280, y + h - 22], outline=(230, 90, 30), width=2)

def scene_lab(d, x, y, w, h):
    _sky(d, x, y, w, h, [(225, 235, 240), (240, 244, 246)])
    d.rectangle([x, y + h - 26, x + w, y + h], fill=(120, 110, 100))
    for fx, fc, fl in [(x + 30, (46, 125, 180), 26), (x + 90, (200, 60, 60), 34),
                       (x + 160, (74, 125, 58), 22)]:
        d.polygon([(fx, y + h - 26), (fx + 14, y + h - 26 - fl), (fx + 34, y + h - 26 - fl),
                   (fx + 48, y + h - 26)], fill=(220, 230, 235))
        d.polygon([(fx + 4, y + h - 32), (fx + 16, y + h - 26 - fl + 8),
                   (fx + 32, y + h - 26 - fl + 8), (fx + 44, y + h - 32)], fill=fc)
        d.rectangle([fx + 20, y + h - 26 - fl - 10, fx + 28, y + h - 26 - fl], fill=(200, 210, 215))
    d.rectangle([x + 230, y + h - 70, x + 242, y + h - 26], fill=(180, 190, 195))
    d.rectangle([x + 220, y + h - 78, x + 252, y + h - 70], fill=(200, 210, 215))
    d.rectangle([x + 248, y + h - 84, x + 280, y + h - 76], fill=(90, 90, 100))
    for i in range(6):
        d.ellipse([x + 20 + i * 12, y + 12 + (i % 2) * 8, x + 28 + i * 12, y + 20 + (i % 2) * 8],
                  fill=(46, 125, 180))

def scene_libertadores(d, x, y, w, h):
    _sky(d, x, y, w, h, [(120, 170, 220), (170, 205, 235)])
    d.rectangle([x, y + h - 62, x + w, y + h], fill=(52, 140, 70))
    for i in range(4):
        d.rectangle([x + i * (w // 4), y + h - 62, x + (i + 1) * (w // 4), y + h],
                    fill=(62, 155, 80) if i % 2 else (52, 140, 70))
    d.ellipse([x + w // 2 - 46, y + h - 56, x + w // 2 + 46, y + h - 6],
              outline=WHITE, width=2)
    d.line([x, y + h - 34, x + w, y + h - 34], fill=WHITE, width=2)
    d.rectangle([x + 12, y + h - 62, x + 30, y + h - 6], fill=WHITE)
    d.rectangle([x + w - 30, y + h - 62, x + w - 12, y + h - 6], fill=WHITE)
    for bx, bw, bh in [(x + 8, 26, 30), (x + 38, 22, 40), (x + w - 64, 24, 36)]:
        d.rectangle([bx, y + 26 + (40 - bh), bx + bw, y + 66], fill=(90, 90, 110))
    tx, ty = x + w - 78, y + 12
    d.polygon([(tx, ty), (tx + 34, ty), (tx + 28, ty + 18), (tx + 6, ty + 18)], fill=(212, 175, 55))
    d.rectangle([tx + 12, ty + 18, tx + 22, ty + 30], fill=(212, 175, 55))
    d.rectangle([tx + 6, ty + 30, tx + 28, ty + 36], fill=(180, 145, 40))
    d.ellipse([x + 60, y + h - 30, x + 72, y + h - 18], fill=(250, 250, 250))
    d.polygon([(x + 60, y + h - 24), (x + 66, y + h - 30), (x + 72, y + h - 24),
               (x + 66, y + h - 18)], fill=(30, 30, 30))

def scene_tiangong(d, x, y, w, h):
    _sky(d, x, y, w, h, [(8, 10, 28), (14, 18, 44)])
    for sx, sy in [(x + 16, y + 10), (x + 60, y + 22), (x + 120, y + 8), (x + 200, y + 16),
                   (x + 260, y + 30), (x + 300, y + 12), (x + 90, y + 40), (x + 230, y + 44)]:
        d.ellipse([sx, sy, sx + 2, sy + 2], fill=WHITE)
    d.ellipse([x - 40, y + h - 26, x + w + 40, y + h + 60], fill=(38, 96, 160))
    d.ellipse([x - 20, y + h - 30, x + w + 20, y + h + 40], fill=(52, 130, 190))
    d.arc([x + 30, y + h - 44, x + 130, y + h + 10], 180, 360, fill=(120, 200, 240), width=3)
    d.rectangle([x + 90, y + 44, x + 230, y + 62], fill=(200, 205, 210))
    d.ellipse([x + 90, y + 44, x + 106, y + 62], fill=(160, 165, 170))
    d.ellipse([x + 214, y + 44, x + 230, y + 62], fill=(160, 165, 170))
    d.rectangle([x + 40, y + 50, x + 90, y + 56], fill=(40, 90, 180))
    d.rectangle([x + 230, y + 50, x + 280, y + 56], fill=(40, 90, 180))
    d.line([x + 40, y + 53, x + 90, y + 53], fill=(140, 180, 240), width=1)
    d.line([x + 230, y + 53, x + 280, y + 53], fill=(140, 180, 240), width=1)
    d.rectangle([x + 150, y + 30, x + 170, y + 44], fill=(180, 185, 190))
    d.rectangle([x + 158, y + 62, x + 162, y + 74], fill=(180, 185, 190))

SCENES = {"taipei": scene_taipei, "kunar": scene_kunar, "kyiv": scene_kyiv,
          "victoria": scene_victoria, "falklands": scene_falklands,
          "myanmar": scene_myanmar, "knesset": scene_knesset,
          "blackfriday": scene_blackfriday, "gaza": scene_gaza,
          "crete": scene_crete, "lab": scene_lab,
          "libertadores": scene_libertadores, "tiangong": scene_tiangong}

BASE = {"img": None}

def scene_image(kind, w, h):
    """Scenes are composed at 328x132; resize to the card box (near-uniform)."""
    tmp = Image.new("RGB", (328, 132), (200, 200, 200))
    td = ImageDraw.Draw(tmp)
    SCENES[kind](td, 0, 0, 328, 132)
    if (w, h) != (328, 132):
        tmp = tmp.resize((w, h), Image.LANCZOS)
    return tmp

# ---------------- page layout ----------------
def draw_topbar(d):
    d.rectangle([0, 0, W, 16], fill=NAVY)
    d.text((8, 2), "THE WORLD IN ONE DAY", font=SANS_B(10), fill=WHITE)
    right = "41 DATED STORIES \u00b7 10 REGIONS \u00b7 23 FIELDS \u00b7 ALL FROM SATURDAY 28 NOVEMBER 2026"
    d.text((W - 8 - text_w(d, right, SANS_B(10)), 2), right, font=SANS_B(10), fill=WHITE)

def draw_masthead(d):
    size = fit_size(d, "Saturday 28 November 2026", SERIF_B, W - 16, 54)
    d.text((8, 18), "Saturday 28 November 2026", font=SERIF_B(size), fill=INK)
    deck = ("KMT keeps Taipei after Taiwan vote \u00b7 Afghan school blast kills 10 \u00b7 "
            "Russia claims record 1,246 drones downed")
    ds = fit_size(d, deck, SERIF_I, W - 16, 18)
    d.text((8, 72), deck, font=SERIF_I(ds), fill=RED)

def draw_pills(d):
    y = 92
    total = sum(text_w(d, f"{n} {c}", SANS_CB(11)) + 12 for n, c in REGIONS) + 9 * 6
    fs = 11
    while total > W - 16 and fs > 8:
        fs -= 1
        total = sum(text_w(d, f"{n} {c}", SANS_CB(fs)) + 12 for n, c in REGIONS) + 9 * 6
    x = 8
    for name, count in REGIONS:
        w, _ = pill(d, x, y, f"{name} {count}", SANS_CB(fs), WHITE, REGION_COLORS[name],
                    pad_x=6, pad_y=3)
        x += w + 6

def draw_utc(d):
    d.rectangle([0, 110, W, 128], fill=NAVY)
    x = 10
    d.text((x, 114), "SATURDAY IN UTC", font=SANS_B(11), fill=(255, 210, 90))
    x += int(text_w(d, "SATURDAY IN UTC", SANS_B(11))) + 12
    # exact drawn width: time(bold) + 4 + label + 10 + separator 12 (no trailing)
    def drawn_w(fs):
        total = 0
        for t, s in UTC_SLOTS:
            total += text_w(d, t, SANS_B(fs)) + 4 + text_w(d, s, SANS(fs)) + 10 + 12
        return total - 12
    fs = 11
    while drawn_w(fs) > W - 16 - x and fs > 9:
        fs -= 1
    if drawn_w(fs) > W - 16 - x:
        fail(f"UTC strip too wide even at 9pt ({drawn_w(fs):.0f} > {W - 16 - x})")
    xx = x
    for t, s in UTC_SLOTS:
        d.text((xx, 114), t, font=SANS_B(fs), fill=WHITE)
        xx += int(text_w(d, t, SANS_B(fs))) + 4
        d.text((xx, 114), s, font=SANS(fs), fill=(220, 225, 235))
        xx += int(text_w(d, s, SANS(fs))) + 10
        if (t, s) != UTC_SLOTS[-1]:
            d.text((xx, 114), "\u00b7", font=SANS(fs), fill=(150, 160, 180))
            xx += 12

def draw_lead(d, s, x, y, w):
    # scene y..y+132; text block below; card bottom y+242
    sy, sh = y, 132
    BASE["img"].paste(scene_image(s["scene"], w, sh), (x, sy))
    d.rectangle([x, sy, x + w, sy + sh], outline=(60, 55, 45), width=1)
    d.ellipse([x + 8, sy + 8, x + 30, sy + 30], fill=WHITE, outline=NAVY, width=2)
    nw = text_w(d, str(s["n"]), SANS_B(13))
    d.text((x + 19 - nw / 2, sy + 11), str(s["n"]), font=SANS_B(13), fill=NAVY)
    bw = badge(d, x + w - badge_w(d, s["badge"]) - 6, sy + 9, s["badge"])
    d.rectangle([x, sy + sh - 26, x + w, sy + sh], fill=BLACK)
    pf = SANS_B(15)
    pw = text_w(d, s["punch"], pf)
    if pw > w - 12:
        pf = SANS_B(13)
        pw = text_w(d, s["punch"], pf)
    d.text((x + 8, sy + sh - 23), s["punch"], font=pf, fill=WHITE)
    # kicker row: region.cat left, sources right
    ky = sy + sh + 6
    d.text((x, ky), f"{s['region']} \u00b7 {s['cat']}", font=SANS_B(10),
           fill=REGION_COLORS[s["region"]])
    src = s["sources"]
    d.text((x + w - text_w(d, src, SANS(9)), ky + 1), src, font=SANS(9), fill=GREY)
    hy = ky + 15
    lines = wrap(d, s["head"], SERIF_B(20), w)
    orphan_check(lines, f"lead {s['n']} headline")
    if len(lines) > 3:
        fail(f"lead {s['n']} headline needs {len(lines)} lines: '{s['head']}'")
    yy = hy
    for ln in lines[:3]:
        d.text((x, yy), ln, font=SERIF_B(20), fill=INK)
        yy += 24
    dy = hy + 50
    lines = wrap(d, s["deck"], SANS(11), w)
    if len(lines) > 2:
        fail(f"lead {s['n']} deck needs {len(lines)} lines")
    yy = dy
    for ln in lines[:2]:
        d.text((x, yy), ln, font=SANS(11), fill=INK)
        yy += 14
    wy = sy + 242 - 13
    label = "WHY IT MATTERS  "
    lt = label + s["why"]
    if text_w(d, lt, SANS(10)) > w:
        fail(f"lead {s['n']} why-line too wide: '{lt}'")
    d.text((x, wy), label, font=SANS_B(9), fill=RED)
    d.text((x + text_w(d, label, SANS_B(9)), wy + 1), s["why"], font=SANS(10), fill=INK)

def draw_mid(d, s, x, y, w):
    # scene y..y+62; card bottom y+132 (deck line 2 must end inside the card)
    sy, sh = y, 62
    BASE["img"].paste(scene_image(s["scene"], w, sh), (x, sy))
    d.rectangle([x, sy, x + w, sy + sh], outline=(60, 55, 45), width=1)
    d.ellipse([x + 6, sy + 6, x + 24, sy + 24], fill=WHITE, outline=NAVY, width=2)
    nw = text_w(d, str(s["n"]), SANS_B(11))
    d.text((x + 15 - nw / 2, sy + 8), str(s["n"]), font=SANS_B(11), fill=NAVY)
    pill(d, x + w - 8 - int(text_w(d, s["chip"], SANS_CB(9))) - 10, sy + 6, s["chip"],
         SANS_CB(9), WHITE, BLACK, pad_x=5, pad_y=2)
    d.rectangle([x, sy + sh - 14, x + 8 + int(text_w(d, s["loc"], SANS_B(9))) + 10, sy + sh],
                fill=BLACK)
    d.text((x + 4, sy + sh - 13), s["loc"], font=SANS_B(9), fill=WHITE)
    ky = sy + sh + 4
    d.text((x, ky), f"{s['region']} \u00b7 {s['cat']}", font=SANS_B(9),
           fill=REGION_COLORS[s["region"]])
    bw = badge(d, x + w - badge_w(d, s["badge"]) - 4, ky - 1, s["badge"])
    hy = ky + 12
    lines = wrap(d, s["head"], SERIF_B(13), w)
    orphan_check(lines, f"mid {s['n']} headline")
    if len(lines) > 2:
        fail(f"mid {s['n']} headline needs {len(lines)} lines: '{s['head']}'")
    yy = hy
    for ln in lines[:2]:
        d.text((x, yy), ln, font=SERIF_B(13), fill=INK)
        yy += 15
    deck = s["deck"] + f" ({s['sources']})"
    dlines = wrap(d, deck, SANS(10), w)
    if len(dlines) > 2:
        fail(f"mid {s['n']} deck needs {len(dlines)} lines: '{deck[:60]}'")
    yy = hy + 30
    for ln in dlines[:2]:
        d.text((x, yy), ln, font=SANS(10), fill=INK)
        yy += 11
    if yy - 11 + 10 > y + 132:
        fail(f"mid {s['n']} deck overflows card bottom ({yy - 11 + 10} > {y + 132})")

def draw_numbers(d, y):
    d.rectangle([8, y, W - 8, y + 26], fill=(238, 232, 216), outline=RULE, width=1)
    cw = (W - 16) // len(NUMBERS)
    for i, (num, label) in enumerate(NUMBERS):
        cx = 8 + i * cw + cw // 2
        d.text((cx - text_w(d, num, SERIF_B(14)) / 2, y + 1), num, font=SERIF_B(14), fill=RED)
        lw = text_w(d, label, SANS(9))
        if lw > cw - 8:
            fail(f"numbers strip label too wide: '{label}'")
        d.text((cx - lw / 2, y + 15), label, font=SANS(9), fill=INK)
        if i:
            d.line([8 + i * cw, y + 3, 8 + i * cw, y + 23], fill=RULE, width=1)

def draw_map(d, mx, my, mw, mh):
    d.rectangle([mx, my, mx + mw, my + mh], fill=SEA, outline=(90, 85, 70), width=1)
    def px(lon):
        return mx + (lon + 180) / 360.0 * mw
    def py(lat):
        return my + (75 - lat) / 130.0 * mh
    for poly in CONTINENTS:
        pts = [(px(lon), py(lat)) for lon, lat in poly]
        d.polygon(pts, fill=LAND, outline=(160, 145, 115))
    d.text((mx + 4, my + 2), "PACIFIC", font=SANS(8), fill=(120, 140, 160))
    d.text((mx + mw - 52, my + 2), "ATLANTIC", font=SANS(8), fill=(120, 140, 160))
    # pins: jitter coastal pins onto land, leader line back to the true spot;
    # then declutter: nudge any pin centre < 14px from a placed pin
    placed = []
    for n, lat, lon in PINS:
        jlon, jlat = lon, lat
        tries = 0
        while not on_land(jlon, jlat) and tries < 12:
            jlon -= 2.0
            tries += 1
        if not on_land(jlon, jlat):
            fail(f"pin {n} cannot be placed on land (lat {lat}, lon {lon})")
            jlon, jlat = lon, lat
        tx, ty = px(lon), py(lat)
        jx, jy = px(jlon), py(jlat)
        nudges = 0
        while (any((jx - px0) ** 2 + (jy - py0) ** 2 < 14 ** 2 for px0, py0 in placed)
               and nudges < 4):
            jx += 10
            jy += 8
            nudges += 1
        placed.append((jx, jy))
        if (jx, jy) != (tx, ty):
            d.line([jx, jy, tx, ty], fill=RED, width=1)
            d.ellipse([tx - 2, ty - 2, tx + 2, ty + 2], outline=RED, width=1)
        r = 7
        d.ellipse([jx - r, jy - r, jx + r, jy + r], fill=RED, outline=WHITE, width=1)
        tw = text_w(d, str(n), SANS_B(8))
        d.text((jx - tw / 2, jy - 5), str(n), font=SANS_B(8), fill=WHITE)
    return [(n, on_land(lon, lat)) for n, lat, lon in PINS]

def draw_also(d, x, y, w):
    d.text((x, y), "ALSO ON SATURDAY 28 NOVEMBER \u2014 28 MORE DATED STORIES",
           font=SANS_B(12), fill=INK)
    d.line([x, y + 17, x + w, y + 17], fill=INK, width=1)
    col_w = (w - 12) // 2
    yy0 = y + 22
    for col in range(2):
        items = ALSO[col * 14:(col + 1) * 14]
        yy = yy0
        for n, head, src, flag in items:
            num = f"{n}"
            d.text((x + col * (col_w + 12), yy), num, font=SANS_B(11), fill=RED)
            fx = x + col * (col_w + 12) + 22
            draw_flag(d, fx, yy + 1, flag)
            hx = fx + 18
            hw = col_w - 40
            if text_w(d, head, SANS(11)) > hw:
                fail(f"ALSO {n} headline too wide ({text_w(d, head, SANS(11)):.0f} > {hw}): '{head}'")
            d.text((hx, yy), head, font=SANS(11), fill=INK)
            sw = text_w(d, src, SANS(9))
            src_x = x + col * (col_w + 12) + col_w - sw
            if hx + text_w(d, head, SANS(11)) + 8 > src_x:
                fail(f"ALSO {n} headline collides with source: '{head}' / '{src}'")
            d.text((src_x, yy + 1), src, font=SANS(9), fill=GREY)
            yy += 17
    return yy0 + 14 * 17

def draw_bottom(d):
    by = 676
    # left column: map + legends
    d.text((8, by), "WHERE IT HAPPENED", font=SANS_B(11), fill=INK)
    d.text((8, by + 13), "pins = pictures 1-13", font=SANS(9), fill=GREY)
    pins_ok = draw_map(d, 8, by + 28, 240, 158)
    ly = by + 192
    legend = ("1 Taipei \u00b7 2 Asadabad \u00b7 3 Kyiv \u00b7 4 Melbourne \u00b7 5 Falklands \u00b7 "
              "6 Moe Bye \u00b7 7 Jerusalem \u00b7 8 New York \u00b7 9 Gaza \u00b7 10 Crete \u00b7 "
              "11 Entebbe \u00b7 12 Montevideo \u00b7 13 Jiuquan")
    d.text((8, ly), "PINS", font=SANS_B(9), fill=RED)
    draw_wrapped(d, 8, ly + 11, legend, SANS(9), INK, 240, leading=12, max_lines=4, tag="pin legend")
    hy = by + 252
    d.text((8, hy), "HOW SURE", font=SANS_B(9), fill=RED)
    for i, (word, desc) in enumerate([("DONE", "confirmed event"),
                                      ("SAID", "one party's claim"),
                                      ("REPORT", "a single outlet")]):
        yy = hy + 12 + i * 12
        badge(d, 8, yy, word)
        d.text((58, yy + 1), desc, font=SANS(9), fill=INK)
    # right column: ALSO + DATE CHECK
    end_y = draw_also(d, 256, by, W - 8 - 256)
    dy = 940
    d.rectangle([256, dy, W - 8, 1012], fill=(238, 232, 216), outline=RED, width=1)
    d.rectangle([256, dy, 256 + 86, dy + 20], fill=RED)
    d.text((262, dy + 4), "DATE CHECK", font=SANS_B(11), fill=WHITE)
    draw_wrapped(d, 262, dy + 24, DATE_CHECK, SANS(10), INK, W - 8 - 262 - 8,
                 leading=13, max_lines=4, tag="date check")
    d.text((8, 1014), FIELDS, font=SANS(8), fill=GREY)
    return pins_ok

# ---------------- arithmetic + render ----------------
def validate():
    total = sum(c for _, c in REGIONS)
    if total != 41:
        fail(f"region counts sum {total}, want 41")
    if len(LEADS) + len(MIDS) + len(ALSO) != 41:
        fail("story count != 41")
    if [n for n, _, _, _ in ALSO] != list(range(14, 42)):
        fail("ALSO numbers are not 14..41")
    if len(UTC_SLOTS) not in (6, 7, 8):
        fail("UTC slots not 6-8")

def render():
    img = Image.new("RGB", (W, H), PAPER)
    BASE["img"] = img
    d = ImageDraw.Draw(img)
    validate()
    draw_topbar(d)
    draw_masthead(d)
    draw_pills(d)
    draw_utc(d)
    for i, s in enumerate(LEADS):
        draw_lead(d, s, 8 + i * 336, 130, 328)
    for r in range(2):
        for c in range(5):
            s = MIDS[r * 5 + c]
            draw_mid(d, s, 8 + c * 203, 376 + r * 132, 195)
    draw_numbers(d, 644)
    pins_ok = draw_bottom(d)
    return img, pins_ok

def main():
    img, pins_ok = render()
    img.save(OUT, "PNG", optimize=True, compress_level=9)
    import os
    data = open(OUT, "rb").read()
    if len(data) > 200 * 1024:
        # flat-colour page: adaptive 256-colour palette keeps it crisp + small
        q = img.quantize(colors=256, method=Image.MEDIANCUT, dither=Image.NONE)
        q.save(OUT, "PNG", optimize=True, compress_level=9)
        data = open(OUT, "rb").read()
        print(f"quantized to 256-colour palette: {len(data)} bytes")
    sha = hashlib.sha256(data).hexdigest()
    print(f"saved {OUT}: {len(data)} bytes, sha256 {sha}")
    print(f"pins on land (true spots): {sum(1 for _, ok in pins_ok if ok)}/13")
    for n, ok in pins_ok:
        if not ok:
            print(f"  pin {n}: true spot OFF LAND (jittered onto land)")
    print(f"stories: {len(LEADS)} leads + {len(MIDS)} mids + {len(ALSO)} ALSO = "
          f"{len(LEADS) + len(MIDS) + len(ALSO)}")
    print(f"regions sum: {sum(c for _, c in REGIONS)}")
    if VIOLATIONS:
        print(f"VALIDATION FAILED: {len(VIOLATIONS)} violation(s)")
        sys.exit(1)
    print("VALIDATION PASSED: 0 violations")

if __name__ == "__main__":
    main()
