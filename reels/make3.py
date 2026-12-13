"""D4U reel template v3 : always-moving layout, animated phone screens, voice-synced captions."""
import math, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops

OUT = "/home/claude/social/reel3"
REC = "/mnt/user-data/uploads/f56484dc-ScreenRecording_12-12-2026_21-25-29_1.mp4"
VOICE = "/mnt/user-data/uploads/2664fbb0-D4U_V1_Pub_adrien_voice.mp3"
W, H, FPS = 1080, 1920, 30
TOTAL = 40.6
BG = (6, 8, 12); WHITE = (245, 246, 248); SILVER = (169, 174, 182); DIM = (96, 102, 112); LINE = (46, 51, 60)
FD = "/usr/share/fonts/opentype/inter/"
def font(n, s): return ImageFont.truetype(FD + n, int(s))
CENTER_X = W // 2

# Instagram safe zone : x 80-960, y 200-1540
PILL_Y = 196
CAP_Y = 290
PW, PH = 478, 960          # phone on screen
PY = 560
PX = (W - PW) // 2
SW, SH = 645, 1293          # source frames (half res, status bar cropped)

def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def ease_io(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def dpts(cx, cy, r): return [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]

def ss(w, h, fn, S=2):
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    fn(ImageDraw.Draw(im), S)
    return im.resize((w, h), Image.LANCZOS)

def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in [x for x in text.split(" ") if x]:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else: lines.append(cur); cur = w
    lines.append(cur); return lines

def with_alpha(im, a):
    if a >= 0.999: return im
    r, g, b, al = im.split()
    al = al.point(lambda v: int(v * a))
    return Image.merge("RGBA", (r, g, b, al))

def paste_scaled(dst, im, cx, cy, s=1.0, a=1.0):
    if a <= 0.01: return
    if abs(s - 1) > 0.004:
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
    im = with_alpha(im, a)
    dst.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)

# ---------- moving background ----------
BGL_W, BGL_H = 1400, 2400
def make_bg_layer():
    base = Image.new("RGB", (BGL_W, BGL_H), BG)
    def fn(d, S):
        for cx, cy, r, c in [(1180, 420, 560, (18, 21, 28)), (170, 2050, 650, (16, 19, 26)), (700, 1250, 980, (12, 14, 19))]:
            d.polygon(dpts(cx * S, cy * S, r * S), outline=c, width=2 * S)
    lay = ss(BGL_W, BGL_H, fn)
    base.paste(lay, (0, 0), lay)
    # soft vignette glow in the middle
    glow = Image.new("L", (BGL_W, BGL_H), 0)
    g = ImageDraw.Draw(glow)
    for i in range(30, 0, -1):
        r = i * 26
        g.ellipse([BGL_W / 2 - r, BGL_H / 2 - r * 1.2, BGL_W / 2 + r, BGL_H / 2 + r * 1.2], fill=int(14 * (1 - i / 30)))
    tint = Image.new("RGB", (BGL_W, BGL_H), (40, 46, 58))
    base = Image.composite(tint, base, glow)
    return base
BGL = make_bg_layer()
def background(t):
    ox = int((BGL_W - W) / 2 + 60 * math.sin(t * 0.35))
    oy = int((BGL_H - H) / 2 + 80 * math.cos(t * 0.28))
    return BGL.crop((ox, oy, ox + W, oy + H))

# ---------- CTA pill (pulse + shimmer) ----------
def make_pill():
    t = "Commente RECOVERY"
    f = font("Inter-SemiBold.otf", 31)
    tw = ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(t, font=f)
    w, h = int(tw + 124), 72
    def fn(d, S):
        d.rounded_rectangle([1 * S, 1 * S, (w - 1) * S, (h - 1) * S], radius=36 * S, fill=(16, 19, 26), outline=(190, 195, 203), width=2 * S)
        d.text((68 * S, 16 * S), t, font=font("Inter-SemiBold.otf", 31 * S), fill=WHITE)
    return ss(w, h, fn)
PILL = make_pill()
def make_band(h):
    band = Image.new("L", (140, h), 0)
    px = band.load()
    for x in range(140):
        v = int(110 * math.exp(-((x - 70) / 26) ** 2))
        for y in range(h): px[x, y] = v
    return band
BAND = make_band(PILL.height)
def pill_frame(t):
    im = PILL.copy()
    # shimmer every 2.4 s
    ph = (t % 2.4) / 2.4
    bx = int(-140 + (im.width + 280) * ph)
    lay = Image.new("L", im.size, 0); lay.paste(BAND, (bx, 0))
    lay = ImageChops.multiply(lay, im.split()[3])
    im.paste(Image.new("RGBA", im.size, (255, 255, 255, 255)), (0, 0), lay)
    # rotating diamond icon
    d = ImageDraw.Draw(im)
    a = t * 1.6
    cx, cy, r = 40, 36, 12
    pts = [(cx + r * math.cos(a + k * math.pi / 2) * (1 if k % 2 == 0 else 1), cy + r * math.sin(a + k * math.pi / 2)) for k in range(4)]
    d.polygon(pts, outline=WHITE, width=2)
    return im

# ---------- captions (line-by-line pop) ----------
F_CAP = font("Inter-ExtraBold.otf", 52)
F_HL = font("Inter-Black.otf", 60)
def cap_lines(l1, l2, maxw=820):
    tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    out = []
    S = 2
    for txt, hl in [(l1, False), (l2, True)]:
        if not txt: continue
        f = font("Inter-Black.otf" if hl else "Inter-ExtraBold.otf", (60 if hl else 52) * S)
        for l in wrap(tmp, txt, F_HL if hl else F_CAP, maxw - (40 if hl else 0)):
            tw = tmp.textlength(l, font=f) / S
            w, h = int(tw + (48 if hl else 8)), (80 if hl else 64)
            def fn(d, S, l=l, f=f, hl=hl, w=w):
                if hl:
                    d.rounded_rectangle([0, 0, w * S - 1, 76 * S], radius=14 * S, fill=WHITE)
                    d.text((24 * S, 5 * S), l, font=f, fill=BG)
                else:
                    d.text((4 * S, 0), l, font=f, fill=WHITE)
            out.append((ss(w, h, fn), hl))
    return out

def draw_caption(dst, lines, t, a, b):
    if not (a <= t < b): return
    y = CAP_Y
    for i, (im, hl) in enumerate(lines):
        k = ease((t - a - i * 0.09) / 0.22)
        out = 1 - ease((t - (b - 0.14)) / 0.14)
        s = 0.86 + 0.14 * k
        paste_scaled(dst, im, CENTER_X, y + im.height / 2 + (1 - k) * 18, s, k * out)
        y += im.height + (6 if hl else 2)

# ---------- recording clips ----------
def clip(start, dur):
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", REC,
           "-vf", f"fps={FPS},crop=1290:2586:0:150,scale={SW}:{SH}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (SW * SH * 3)
    arr = np.frombuffer(raw, np.uint8)[: n * SW * SH * 3].reshape(n, SH, SW, 3)
    return [Image.fromarray(a.copy()) for a in arr]

def view(src, zoom=1.0, cx=SW / 2, cy=SH / 2):
    """crop src around (cx,cy) with zoom, return PWxPH image and mapper src->view"""
    cw, ch = SW / zoom, SH / zoom
    x0 = min(max(cx - cw / 2, 0), SW - cw); y0 = min(max(cy - ch / 2, 0), SH - ch)
    im = src.resize((PW, PH), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
    def m(x, y): return ((x - x0) / cw * PW, (y - y0) / ch * PH)
    return im, m

MASK = Image.new("L", (PW * 2, PH * 2), 0)
ImageDraw.Draw(MASK).rounded_rectangle([0, 0, PW * 2 - 1, PH * 2 - 1], radius=44 * 2, fill=255)
MASK = MASK.resize((PW, PH), Image.LANCZOS)
def frame_border():
    return ss(PW + 24, PH + 24, lambda d, S: d.rounded_rectangle([2 * S, 2 * S, (PW + 22) * S, (PH + 22) * S], radius=54 * S, fill=(20, 23, 30), outline=(70, 76, 88), width=3 * S))
PFRAME = frame_border()
SHADOW = Image.new("L", (PW + 160, PH + 160), 0)
ImageDraw.Draw(SHADOW).rounded_rectangle([80, 90, PW + 80, PH + 90], radius=60, fill=150)
from PIL import ImageFilter
SHADOW = SHADOW.filter(ImageFilter.GaussianBlur(36))

def ripple(img, x, y, k):
    """tap ripple, k in 0..1"""
    if not (0 <= k <= 1): return
    d = ImageDraw.Draw(img, "RGBA")
    r = 12 + 46 * ease(k)
    a = int(200 * (1 - k))
    d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, a), width=4)
    if k < 0.45:
        r2 = 22
        d.ellipse([x - r2, y - r2, x + r2, y + r2], fill=(255, 255, 255, int(150 * (1 - k / 0.45))))

def place_phone(dst, screen, t_local, enter=True, dur=None):
    """phone with float, enter slide, subtle scale"""
    k = ease(t_local / 0.45) if enter else 1.0
    fy = 6 * math.sin(t_local * 2.2)
    s = 0.94 + 0.06 * k + 0.012 * math.sin(t_local * 1.3)
    oy = (1 - k) * 220 + fy
    ph = Image.new("RGBA", (PW, PH)); ph.paste(screen, (0, 0)); ph.putalpha(MASK)
    cx, cy = CENTER_X, PY + PH / 2 + oy
    sh = Image.new("RGBA", SHADOW.size, (0, 0, 0, 255)); sh.putalpha(SHADOW.point(lambda v: int(v * k)))
    paste_scaled(dst, sh, cx, cy, s, 1.0)
    paste_scaled(dst, PFRAME, cx, cy, s, k)
    paste_scaled(dst, ph, cx, cy, s, k)

# ---------- static art ----------
def make_orbit_core():
    def fn(d, S):
        c = 330 * S
        d.ellipse([c - 270 * S, c - 270 * S, c + 270 * S, c + 270 * S], outline=(34, 38, 47), width=2 * S)
        d.polygon(dpts(c, c, 124 * S), outline=SILVER, width=3 * S)
        d.polygon([(c, c - 40 * S), (c, c + 40 * S), (c - 40 * S, c)], fill=WHITE)
        d.polygon([(c, c - 40 * S), (c + 40 * S, c), (c, c + 40 * S)], fill=(201, 205, 211))
    return ss(660, 660, fn)
ORB = make_orbit_core()
ORB_C = (CENTER_X, 1000)

F_NAME = font("Inter-Medium.otf", 27)
F_CNT = font("Inter-Light.otf", 132)
F_CNT_L = font("Inter-Medium.otf", 30)

def big_number(n):
    def fn(d, S):
        c = 450 * S
        f = font("Inter-Light.otf", 500 * S)
        tw = d.textlength(n, font=f)
        bb = d.textbbox((0, 0), n, font=f)
        d.text((c - tw / 2, c - (bb[1] + bb[3]) / 2), n, font=f, fill=WHITE)
    return ss(900, 900, fn)
NUMS = {n: big_number(n) for n in "123"}
def num_ring(t):
    def fn(d, S):
        c = 450 * S
        a = t * 0.9
        r = 360 * S
        pts = [(c + r * math.cos(a + k * math.pi / 2), c + r * math.sin(a + k * math.pi / 2)) for k in range(4)]
        d.polygon(pts, outline=(60, 66, 78), width=3 * S)
    return ss(900, 900, fn, S=1)

def lock_base():
    S = 2
    im = Image.new("RGB", (SW * S // 2 * 2, SH), (8, 11, 17))
    im = Image.new("RGB", (SW, SH), (8, 11, 17))
    d = ImageDraw.Draw(im)
    for i in range(SH):
        k = i / SH
        d.line([(0, i), (SW, i)], fill=tuple(int(a + (b - a) * k) for a, b in zip((18, 24, 38), (5, 7, 11))))
    lay = ss(SW, SH, lambda d, S: d.polygon(dpts(SW / 2 * S, 820 * S, 280 * S), outline=(28, 34, 48), width=2 * S))
    im.paste(lay, (0, 0), lay)
    tx = ss(SW, 420, lambda d, S: [d.text(((SW * S - d.textlength(t, font=f)) / 2, y * S), t, font=f, fill=WHITE)
                                    for t, f, y in [("lundi 21 décembre", font("Inter-Medium.otf", 34 * S), 120),
                                                    ("9:41", font("Inter-Light.otf", 168 * S), 150)]])
    im.paste(tx, (0, 0), tx)
    return im
LOCK = lock_base()
def make_notif():
    w, h = SW - 44, 232
    def fn(d, S):
        d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=34 * S, fill=(46, 50, 59, 248))
        d.rounded_rectangle([24 * S, 24 * S, 76 * S, 76 * S], radius=13 * S, fill=(52, 199, 89))
        d.ellipse([36 * S, 36 * S, 64 * S, 60 * S], fill=WHITE)
        fs, fb, fm = font("Inter-Medium.otf", 24 * S), font("Inter-Bold.otf", 29 * S), font("Inter-Regular.otf", 27 * S)
        d.text((94 * S, 26 * S), "MESSAGES", font=fs, fill=(180, 184, 192))
        t = "maintenant"; d.text(((w - 26) * S - d.textlength(t, font=fs), 26 * S), t, font=fs, fill=(180, 184, 192))
        d.text((94 * S, 56 * S), "Ton salon", font=fb, fill=WHITE)
        y = 98
        for l in wrap(d, "Salut Lucas, ça fait un moment. Ta place t'attend : réserve quand tu veux.", fm, (w - 120) * S):
            d.text((94 * S, y * S), l, font=fm, fill=(232, 234, 238)); y += 37
    return ss(w, h, fn)
NOTIF = make_notif()
def make_badge():
    t = "Envoyé automatiquement"
    f = font("Inter-Bold.otf", 30)
    tw = ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(t, font=f)
    w, h = int(tw + 70), 66
    return ss(w, h, lambda d, S: (d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=33 * S, fill=WHITE),
                                  d.text((35 * S, 14 * S), t, font=font("Inter-Bold.otf", 30 * S), fill=BG)))
BADGE = make_badge()

def text_lines(lines):
    """list of (text, style) -> list of rendered line images with style"""
    tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    out = []
    for txt, st in lines:
        size = {"dim": 54, "white": 64, "hl": 62}[st]
        fname = "Inter-Black.otf" if st == "hl" else "Inter-ExtraBold.otf"
        f1 = font(fname, size)
        for l in wrap(tmp, txt, f1, 880):
            tw = tmp.textlength(l, font=f1)
            w, h = int(tw + (52 if st == "hl" else 8)), (90 if st == "hl" else 76)
            def fn(d, S, l=l, st=st, w=w, fname=fname, size=size):
                f = font(fname, size * S)
                if st == "hl":
                    d.rounded_rectangle([0, 0, w * S - 1, 84 * S], radius=14 * S, fill=WHITE)
                    d.text((26 * S, 6 * S), l, font=f, fill=BG)
                else:
                    d.text((4 * S, 0), l, font=f, fill=SILVER if st == "dim" else WHITE)
            out.append((ss(w, h, fn), st))
    return out
VOILA = text_lines([("VOILÀ", "white"), ("CE QUE JE FERAIS.", "hl")])
POS_A = text_lines([("UNE CARTE DE FIDÉLITÉ RÉCOMPENSE CEUX QUI REVIENNENT.", "dim")])
POS_B = text_lines([("D4U FAIT REVENIR", "hl"), ("CEUX QUI SONT PARTIS.", "hl")])

def end_parts():
    p = {}
    p["commente"] = ss(700, 90, lambda d, S: d.text(((700 * S - d.textlength("Commente", font=font("Inter-Regular.otf", 66 * S))) / 2, 0), "Commente", font=font("Inter-Regular.otf", 66 * S), fill=SILVER))
    f = font("Inter-Black.otf", 156)
    p["letters"] = []
    tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    total = tmp.textlength("RECOVERY", font=f)
    x = CENTER_X - total / 2
    for ch in "RECOVERY":
        cw = tmp.textlength(ch, font=f)
        im = ss(int(cw + 10), 190, lambda d, S, ch=ch: d.text((5 * S, 0), ch, font=font("Inter-Black.otf", 156 * S), fill=WHITE))
        p["letters"].append((im, x + cw / 2))
        x += cw
    p["sub"] = text_block(["Je te montre tes clients", "dormants, sur ta propre base."], 44, SILVER)
    p["url"] = text_block(["d4urecovery.com"], 30, DIM)
    return p
def text_block(lines, size, col):
    f = font("Inter-Regular.otf", size)
    w, h = 900, int(len(lines) * size * 1.4)
    def fn(d, S):
        ff = font("Inter-Regular.otf", size * S)
        for i, l in enumerate(lines):
            d.text(((w * S - d.textlength(l, font=ff)) / 2, i * size * 1.4 * S), l, font=ff, fill=col)
    return ss(w, h, fn)
END = end_parts()

def logo_mark(t, r=96):
    def fn(d, S):
        c = (r + 20) * S
        a = math.pi / 2 * ease((t % 4.0) / 0.8) if (t % 4.0) < 0.8 else 0
        pts = [(c + r * S * math.cos(a + k * math.pi / 2 - math.pi / 2), c + r * S * math.sin(a + k * math.pi / 2 - math.pi / 2)) for k in range(4)]
        d.polygon(pts, outline=SILVER, width=3 * S)
        d.polygon(dpts(c, c, r * 0.31 * S), fill=WHITE)
    return ss(2 * r + 40, 2 * r + 40, fn)

# ---------- clips ----------
CLIP_START = clip(11.0, 0.6)     # comment ça démarre
CLIP_RYTHM = clip(4.6, 1.6)      # clients + jours
CLIP_RELANCE = clip(6.9, 2.5)    # D4U les relance (bouton + animation)
CLIP_ROI = clip(9.5, 1.2)        # 4 coupes = mois payé
def cf(c, tl, speed=1.0): return c[min(int(tl * FPS * speed), len(c) - 1)]

# ---------- captions timeline (voice-synced) ----------
CAPS = [
    (0.0, 2.6, "MES CLIENTS NE DISPARAÎTRAIENT PLUS", "SANS QUE JE LE VOIE"),
    (2.6, 5.0, "UN CLIENT VIENT", "TOUTES LES 3 SEMAINES"),
    (5.0, 7.6, "", "IL DEVRAIT REVENIR"),
    (7.6, 10.4, "", "TOUJOURS RIEN"),
    (10.4, 13.6, "", "IL EST PARTI."),
    (15.8, 17.5, "JE CONNECTE", "MON SQUARE"),
    (17.5, 20.0, "D4U CONNAÎT LE RYTHME", "DE CHAQUE CLIENT"),
    (20.9, 23.3, "DÈS QU'UN CLIENT", "DÉPASSE SON RYTHME"),
    (23.3, 26.0, "IL REÇOIT UN MESSAGE", "À MON NOM"),
    (27.0, 28.4, "JE VOIS", "QUI REVIENT VRAIMENT"),
    (28.4, 30.0, "ET CE QUE", "ÇA M'A RAPPORTÉ"),
]
CAPR = [(a, b, cap_lines(l1, l2)) for a, b, l1, l2 in CAPS]
NAMES = ["Boubacar", "Cédric", "Lucas", "Bilal", "Hugo", "Jérémy"]

def day_value(t):
    for a, v0, v1 in [(5.0, 1, 21), (7.6, 21, 35), (10.4, 35, 60)]:
        if a <= t < a + 0.7: return int(round(v0 + (v1 - v0) * ease_io((t - a) / 0.7)))
    if t < 7.6: return 21
    if t < 10.4: return 35
    return 60

def scene_orbit(im, t):
    cx, cy = ORB_C
    s = 1.0 + 0.02 * math.sin(t * 1.4)
    paste_scaled(im, ORB, cx, cy, s, ease(t / 0.4))
    d = ImageDraw.Draw(im, "RGBA")
    rot = t * 2 * math.pi / 48 + 2.1
    lucas_a = -math.pi * 0.83
    for i, n in enumerate(NAMES):
        ang = rot + i * 2 * math.pi / 6 - math.pi / 2
        r, col, a = 270, WHITE, 255
        if n == "Lucas" and t > 2.6:
            k = min(1, (t - 2.6) / 11.0)
            r = 270 + 150 * ease_io(k)
            a = int(255 - 190 * k)
            d.line([(cx + 270 * math.cos(ang), cy + 270 * math.sin(ang)), (cx + (r - 14) * math.cos(ang), cy + (r - 14) * math.sin(ang))], fill=(120, 126, 138, 140), width=2)
        x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
        pulse = 1 + (0.25 * math.sin(t * 5 + i) if n != "Lucas" else 0)
        rr = 9 * pulse
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(col[0], col[1], col[2], a))
        tw = d.textlength(n, font=F_NAME)
        lx = x + 18 if math.cos(ang) >= 0 else x - 18 - tw
        d.text((lx, y - 16), n, font=F_NAME, fill=(255, 255, 255, a) if n == "Lucas" else (169, 174, 182, 230))
    if t >= 5.0:
        k = ease((t - 5.0) / 0.3)
        v = day_value(t)
        txt = f"JOUR {v}"
        lay = Image.new("RGBA", (900, 230), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        tw = dd.textlength(txt, font=F_CNT)
        dd.text(((900 - tw) / 2, 0), txt, font=F_CNT, fill=WHITE)
        sub = "depuis sa dernière visite"
        dd.text(((900 - dd.textlength(sub, font=F_CNT_L)) / 2, 168), sub, font=F_CNT_L, fill=SILVER)
        bump = 1 + 0.06 * max(0, 1 - min(abs(t - 5.7), abs(t - 8.3), abs(t - 11.1)) / 0.25) if t > 5.0 else 1
        paste_scaled(im, lay, CENTER_X, 1445, bump, k)

def scene_text(im, lines, t, t0, y_center=1010, gap=34):
    hs = [l.height for l, _ in lines]
    total = sum(hs) + gap * (len(lines) - 1)
    y = y_center - total / 2
    for i, (l, st) in enumerate(lines):
        k = ease((t - t0 - i * 0.12) / 0.3)
        paste_scaled(im, l, CENTER_X, y + l.height / 2 + (1 - k) * 30 + 5 * math.sin(t * 2.2 + i), 0.9 + 0.1 * k + 0.02 * math.sin(t * 2), k)
        y += l.height + gap

def scene_number(im, n, t, t0):
    k = ease((t - t0) / 0.3)
    ring = num_ring(t)
    paste_scaled(im, ring, CENTER_X, 1010, 0.8 + 0.2 * k, k)
    paste_scaled(im, NUMS[n], CENTER_X, 1010, 1.25 - 0.25 * k + 0.01 * math.sin(t * 6), k)

def slide_pair(a, b, k):
    """slide screen a out left, b in from right"""
    out = Image.new("RGB", (PW, PH))
    dx = int(PW * ease_io(k))
    out.paste(a, (-dx, 0)); out.paste(b, (PW - dx, 0))
    return out

def screen_step1(tl):
    # 0-1.7 : comment ça démarre, zoom on step 1 + tap ; 1.7-4.2 : clients rythme
    if tl < 1.7:
        z = 1.0 + 0.5 * ease_io((tl - 0.35) / 0.6)
        img, m = view(cf(CLIP_START, tl), z, 245, 830)
        x, y = m(184, 785)
        ripple(img, x, y, (tl - 1.05) / 0.5)
        return img
    tr = tl - 1.7
    z = 1.08 + 0.22 * ease_io(tr / 2.5)
    img, m = view(cf(CLIP_RYTHM, tr, 0.8), z, 322, 430)
    if tr < 0.3:
        prev, _ = view(cf(CLIP_START, 1.7), 1.5, 245, 830)
        return slide_pair(prev, img, tr / 0.3)
    return img

def screen_step2(tl):
    # 0-2.4 : app "D4U les relance" (tap on button) ; 2.4-5.1 : lock screen + notification
    if tl < 2.4:
        z = 1.0 + 0.08 * ease_io(tl / 2.4)
        img, m = view(cf(CLIP_RELANCE, tl), z)
        x, y = m(322, 1145)
        ripple(img, x, y, (tl - 0.05) / 0.5)
        return img
    tr = tl - 2.4
    base = LOCK.copy()
    k = ease((tr - 0.3) / 0.45)
    if k > 0:
        ny = int(-260 + (330 + 260) * k)
        base.paste(NOTIF, (22, ny), NOTIF)
        if tr > 0.75:
            wob = 1 + 0.03 * math.sin((tr - 0.75) * 12) * max(0, 1 - (tr - 0.75) / 0.6)
    if tr > 1.3:
        kb = ease((tr - 1.3) / 0.35)
        bb = with_alpha(BADGE, kb)
        base.paste(bb, ((SW - BADGE.width) // 2, int(620 + (1 - kb) * 30)), bb)
    img, m = view(base, 1.0 + 0.05 * ease_io(tr / 2.7))
    ripple(img, *m(SW / 2, 446), (tr - 2.1) / 0.5)
    if tr < 0.3:
        prev, _ = view(cf(CLIP_RELANCE, 2.4), 1.08)
        return slide_pair(prev, img, tr / 0.3)
    return img

def screen_step3(tl):
    # live ROI anim, then zoom on price chips + tap on 45 $
    z = 1.0 + 0.7 * ease_io((tl - 1.2) / 0.6)
    img, m = view(cf(CLIP_ROI, tl), z, 322, 720)
    ripple(img, *m(374, 674), (tl - 2.0) / 0.5)
    return img

CUTS = [13.6, 15.0, 15.8, 20.0, 20.9, 26.0, 27.0, 30.0, 35.6]

def frame_at(t):
    im = background(t).copy()
    if t < 13.6:
        scene_orbit(im, t)
    elif t < 15.0:
        scene_text(im, VOILA, t, 13.6)
    elif t < 15.8:
        scene_number(im, "1", t, 15.0)
    elif t < 20.0:
        place_phone(im, screen_step1(t - 15.8), t - 15.8)
    elif t < 20.9:
        scene_number(im, "2", t, 20.0)
    elif t < 26.0:
        place_phone(im, screen_step2(t - 20.9), t - 20.9)
    elif t < 27.0:
        scene_number(im, "3", t, 26.0)
    elif t < 30.0:
        place_phone(im, screen_step3(t - 27.0), t - 27.0)
    elif t < 35.6:
        if t < 33.0:
            scene_text(im, POS_A, t, 30.0, y_center=1000)
        else:
            # first statement shrinks up and dims, second pops
            k = ease((t - 33.0) / 0.35)
            for l, st in POS_A:
                pass
            hs = sum(l.height for l, _ in POS_A) + 34 * (len(POS_A) - 1)
            y = 1000 - hs / 2 - 190 * k
            for l, st in POS_A:
                paste_scaled(im, l, CENTER_X, y + l.height / 2, 1 - 0.1 * k, 1 - 0.45 * k); y += l.height + 34
            scene_text(im, POS_B, t, 33.0, y_center=1150)
    else:
        te = t - 35.6
        paste_scaled(im, logo_mark(te), CENTER_X, 600, 0.6 + 0.4 * ease(te / 0.5) + 0.03 * math.sin(te * 2), ease(te / 0.4))
        dd = ImageDraw.Draw(im, "RGBA")
        for j in range(6):
            ang = te * 0.9 + j * math.pi / 3
            rx, ry = 190, 190
            x, y = CENTER_X + rx * math.cos(ang), 600 + ry * math.sin(ang)
            al = int(255 * ease((te - 0.3) / 0.5) * (0.55 + 0.45 * math.sin(te * 3 + j)))
            dd.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(245, 246, 248, max(0, al)))
        paste_scaled(im, END["commente"], CENTER_X, 860, 1, ease((te - 0.15) / 0.3))
        for i, (li, x) in enumerate(END["letters"]):
            k = ease((te - 0.3 - i * 0.05) / 0.3)
            breathe = 1 + 0.025 * math.sin(te * 2.4 - i * 0.35)
            paste_scaled(im, li, x, 1010 + (1 - k) * 60 + 6 * math.sin(te * 2.4 - i * 0.5), (0.7 + 0.3 * k) * breathe, k)
        # shimmer sweep over RECOVERY
        ph = ((te - 1.0) % 2.2) / 2.2
        if te > 1.0:
            bx = int(CENTER_X - 520 + 1040 * ph)
            sh = Image.new("RGBA", (120, 200), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sh)
            for xx in range(120):
                sd.line([(xx, 0), (xx, 200)], fill=(255, 255, 255, int(70 * math.exp(-((xx - 60) / 24) ** 2))))
            im.paste(sh, (bx, 915), sh)
        paste_scaled(im, END["sub"], CENTER_X, 1210 + 4 * math.sin(te * 1.8), 1, ease((te - 0.9) / 0.4))
        paste_scaled(im, END["url"], CENTER_X, 1420, 1, ease((te - 1.2) / 0.4))
    for a, b, lines in CAPR:
        draw_caption(im, lines, t, a, b)
    if t < 35.6:
        pf = pill_frame(t)
        s = 1 + 0.025 * math.sin(t * 3.0)
        paste_scaled(im, pf, CENTER_X, PILL_Y, s, 1)
    if t < 0.3:
        im = Image.blend(Image.new("RGB", (W, H), BG), im.convert("RGB"), t / 0.3)
    return im.convert("RGB")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        for t in map(float, sys.argv[2:]):
            frame_at(t).save(f"{OUT}/still_{t:.2f}.jpg", quality=88)
        sys.exit()
    n = int(TOTAL * FPS)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", VOICE, "-map", "0:v", "-map", "1:a", "-af", "apad", "-shortest",
                            "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", f"{OUT}/tmp_reel3.mp4"], stdin=subprocess.PIPE)
    for k in range(n):
        enc.stdin.write(frame_at(k / FPS).tobytes())
    enc.stdin.close(); enc.wait()
    print("rc", enc.returncode)
