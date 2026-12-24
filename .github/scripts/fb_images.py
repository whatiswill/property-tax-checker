"""Draw one picture per Facebook post (Will, Dec 23 2026: "different pictures so it's not the same one over and over
again ... with the FAC as a bottom watermark").

Each post in social/facebook-posts.json gets a 1080x1080 card in site/social/fb/<slug>.png (served by the site, so the
Graph API can fetch it) and its "image" field set to that URL. The card's words come from the post itself: the big
local number, the deadline date, or a short headline for tips. Four colour themes rotate so the feed varies. The
bottom strip carries the logo and the site name.

Run after editing the queue:  python .github/scripts/fb_images.py
Needs Pillow and the Inter font (fonts-inter on Ubuntu).
"""
import json
import pathlib
import re

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
QUEUE = ROOT / "social" / "facebook-posts.json"
OUT = ROOT / "site" / "social" / "fb"
SITE = "https://fairassessmentcheck.com"
FONTS = pathlib.Path("/usr/share/fonts/opentype/inter")
S = 1080
CHAR, TEAL, CORAL, BRICK, INK, PAPER, TINT = "#26282c", "#0e7490", "#ef4b3f", "#b91c1c", "#1b1d21", "#ffffff", "#f6f7f8"
THEMES = [  # background, big-number colour, text colour, muted colour, strip background, strip text
    dict(bg=CHAR, big="#ff6b60", text=PAPER, mute="#c9ccd1", strip="#1b1d21", stext=PAPER, logo=PAPER),
    dict(bg=TEAL, big=PAPER, text=PAPER, mute="#cfe8ee", strip="#0b5c72", stext=PAPER, logo=PAPER),
    dict(bg=PAPER, big=TEAL, text=INK, mute="#4b5563", strip=CHAR, stext=PAPER, logo=PAPER),
    dict(bg="#fdf1ef", big=BRICK, text=INK, mute="#4b5563", strip=CHAR, stext=PAPER, logo=PAPER),
]


def font(weight, size):
    name = {"black": "Inter-Black.otf", "bold": "Inter-Bold.otf", "semi": "Inter-SemiBold.otf",
            "med": "Inter-Medium.otf", "disp": "InterDisplay-Bold.otf"}[weight]
    return ImageFont.truetype(str(FONTS / name), size)


def wrap(d, text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = f"{cur} {w}".strip()
        if d.textlength(t, font=f) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + [cur] if cur else lines


def logo(d, x, y, h, colour):
    """The site's logo (roof chevron over three bars, middle bar coral), drawn from logo.svg's 32x28 viewBox."""
    k = h / 28

    def P(px, py):
        return (x + px * k, y + py * k)
    d.line([P(3.5, 12.5), P(16, 3.5), P(28.5, 12.5)], fill=colour, width=round(3.6 * k), joint="curve")
    for cx, c in ((7, colour), (25, colour), (16, CORAL)):
        w = 4.2 * k
        d.rounded_rectangle([x + cx * k - w / 2, y + 15 * k, x + cx * k + w / 2, y + 26 * k], radius=w / 2, fill=c)
    for px, py in ((3.5, 12.5), (28.5, 12.5), (16, 3.5)):
        r = 1.8 * k
        d.ellipse([P(px, py)[0] - r, P(px, py)[1] - r, P(px, py)[0] + r, P(px, py)[1] + r], fill=colour)


def draw(card, theme, path):
    t = THEMES[theme % len(THEMES)]
    M, strip = 90, 150
    body = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(body)
    y = 0
    if card.get("kicker"):
        f = font("semi", 44)
        for line in wrap(d, card["kicker"].upper(), f, S - 2 * M):
            d.text((M, y), line, font=f, fill=t["mute"])
            y += 56
        y += 20
    if card.get("big"):
        size = 300 if len(card["big"]) <= 4 else 230 if len(card["big"]) <= 6 else 170
        f = font("disp", size)
        d.text((M - 8, y - size * 0.12), card["big"], font=f, fill=t["big"])
        y += int(size * 1.0)
    if card.get("title"):
        f = font("disp", 88 if len(card["title"]) < 40 else 76)
        for line in wrap(d, card["title"], f, S - 2 * M):
            d.text((M, y), line, font=f, fill=t["text"])
            y += int(f.size * 1.12)
        y += 30
    if card.get("sub"):
        f = font("med", 50)
        for line in wrap(d, card["sub"], f, S - 2 * M):
            d.text((M, y), line, font=f, fill=t["text"])
            y += 64
    if card.get("bullets"):
        y += 10
        f = font("med", 46)
        for b in card["bullets"]:
            d.ellipse([M, y + 20, M + 16, y + 36], fill=t["big"])
            for i, line in enumerate(wrap(d, b, f, S - 2 * M - 40)):
                d.text((M + 40, y), line, font=f, fill=t["text"])
                y += 60
            y += 14
    if y > S - strip - 220:
        raise ValueError(f"card text too long for {path.name}")
    im = Image.new("RGB", (S, S), t["bg"])
    # the content block sits centred in the space above the row of houses
    room = S - strip - 150
    im.paste(body, (0, max(80, (room - y) // 2 + 20)), body)
    d = ImageDraw.Draw(im)
    # a row of small logo houses above the strip, one coral (the site's own motif)
    n, gap = 9, (S - 2 * M) / 9
    for i in range(n):
        logo(d, M + i * gap + (gap - 48) / 2, S - strip - 100, 42, CORAL if i == 6 else t["mute"])
    if card.get("foot"):
        f = font("med", 30)
        d.text((S - M - d.textlength(card["foot"], font=f), 56), card["foot"], font=f, fill=t["mute"])
    # bottom strip: logo + name + site
    d.rectangle([0, S - strip, S, S], fill=t["strip"])
    logo(d, M, S - strip + 42, 66, t["logo"])
    d.text((M + 100, S - strip + 38), "Fair Assessment Check", font=font("bold", 40), fill=t["stext"])
    d.text((M + 100, S - strip + 86), "fairassessmentcheck.com", font=font("med", 30), fill="#aeb3ba")
    im.save(path)


def first(p):
    return p["text"].strip().splitlines()[0]


# Hand-written cards for posts that are not local-number or deadline posts, keyed by the start of the first line.
CARDS = {
    "Hi, we're Fair Assessment Check": dict(title="Is your home assessed too high?",
                                            sub="Free check against the 25 nearest similar homes. About 20 million homes in 9 states."),
    "Your property tax starts with one number": dict(kicker="Property tax 101", title="Your tax starts with one number",
                                                     sub="The value your county or town puts on your home. You can ask for a review, free."),
    "Ohio homeowners: you can challenge": dict(kicker="Ohio", big="Jan 1–Mar 31",
                                               sub="Board of Revision complaints about 2026 values. Filing is free."),
    "A quick 5-minute check": dict(kicker="5-minute check", title="Check your home's record",
                                   bullets=["Square footage", "Bedrooms and bathrooms", "Finished basement, garage"]),
    "Massachusetts homeowners: abatement": dict(kicker="Massachusetts", big="Feb 1",
                                                sub="Abatement applications are usually due with the first actual bill. Check yours."),
    "Does asking for a review raise your value?": dict(kicker="Good question", title="Can an appeal raise your value?",
                                                       sub="In Ohio it can. Go in with facts: sales, an appraisal, or record errors."),
    "Your tax bill isn't only your home's value": dict(kicker="Your tax bill", title="Value × rate − credits",
                                                       bullets=["Is the value fair next to similar homes?",
                                                                "Are you getting every credit you qualify for?"]),
    "How the free check works": dict(kicker="How it works", title="Three steps, one minute",
                                     bullets=["Type your address", "We find the 25 nearest similar homes",
                                              "See if your value per sq ft stands out"]),
    "If the numbers support a review": dict(kicker="Appeal packet · $39", title="Money-back guarantee",
                                            sub="If your appeal doesn't lower your yearly tax by at least $39, you get the $39 back."),
    "Minnesota homeowners: valuation notices": dict(kicker="Minnesota", big="March",
                                                    sub="2027 valuation notices arrive. The window to ask for a review is short."),
    "What's in the $39 appeal packet?": dict(kicker="Appeal packet · $39", title="What's in the packet",
                                             bullets=["Your home vs. nearby similar homes and sales", "The facts laid out for your board",
                                                      "Filing steps and your deadline"]),
    "Why compare with the 25 nearest similar homes?": dict(big="25", title="nearest similar homes",
                                                           sub="A home's value is judged next to homes like yours, close by."),
    "Thinking about appealing your property value?": dict(kicker="Get ready", title="Start a folder now",
                                                          bullets=["Your value notice or tax bill", "Your home's record",
                                                                   "Photos of what holds value down", "Nearby sales"]),
    "Ohio: most county Boards of Revision start": dict(kicker="Ohio · opens tomorrow", big="Jan 1",
                                                       sub="Board of Revision complaints about 2026 values, through March 31."),
    "Ohio's Board of Revision window is open": dict(kicker="Ohio · open now", big="Mar 31",
                                                    sub="Last day to file a Board of Revision complaint about your 2026 value."),
    "Massachusetts: in towns with quarterly bills": dict(kicker="Massachusetts · about 2 weeks", big="Feb 1",
                                                         sub="Usual abatement deadline in quarterly-bill towns. Check your bill."),
    "Massachusetts: in quarterly-bill towns": dict(kicker="Massachusetts · this Monday", big="Feb 1",
                                                   sub="Usual abatement deadline. A postmark counts."),
    "Ohio: one month left": dict(kicker="Ohio · one month left", big="Mar 31",
                                 sub="Board of Revision deadline for 2026 values. Filing is free."),
    "Minnesota: valuation notices are arriving": dict(kicker="Minnesota · this month", title="Your valuation notice is coming",
                                                      sub="It lists the dates to ask for a review. They come fast."),
    "Ohio: the last day to file": dict(kicker="Ohio · last day", big="Mar 31",
                                       sub="Wednesday. Board of Revision complaints about 2026 values."),
}


def card_for(p):
    line = first(p)
    for k, c in CARDS.items():
        if line.startswith(k):
            return c
    t = p["text"]
    m = re.match(r"(.+?): about 1 in (\d+) homes sold since January 2025", line)
    if m:
        word = "assessment" if "assessment" in line else "county's value"
        return dict(kicker=m.group(1), big=f"1 in {m.group(2)}",
                    sub=f"homes sold since Jan 2025 went for $10,000+ under the {word}.", foot="Public records, Dec 2026")
    m = re.match(r"(.+?): ([\d,]+) of ([\d,]+) homes sold", line)
    if m:
        return dict(kicker=m.group(1), big=m.group(2),
                    sub=f"of {m.group(3)} homes sold since Jan 2025 went for $10,000+ under the county's value.",
                    foot="Public records, Dec 2026")
    m = re.match(r"We ran our free check on (\d+) homes across (.+?)\. [\d,]+ of them \((\d+)%\)", line)
    if m:
        return dict(kicker=m.group(2), big=f"{m.group(3)}%",
                    sub=f"of {m.group(1)} sampled homes are valued higher per sq ft than most similar homes nearby.",
                    foot="Free check sample, Dec 2026")
    m = re.match(r"(.+?) homeowners: abatement applications are due", line)
    if m:
        return dict(kicker=m.group(1), big="Feb 1",
                    sub="Abatement applications are due with the first actual tax bill" +
                        ("." if "February 1, 2027." in line else ", usually. Check your bill."))
    m = re.match(r"(.+?) homeowners: Board of Revision complaints", line)
    if m:
        return dict(kicker=m.group(1), big="Mar 31", sub="Board of Revision complaints about 2026 values open Jan 1.")
    raise ValueError(f"no card for post: {line[:80]}")


def slug(p):
    return re.sub(r"[^a-z0-9]+", "-", first(p).lower())[:60].strip("-")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads(QUEUE.read_text())
    keep = set()
    for i, p in enumerate(data["posts"]):
        name = f"{slug(p)}.png"
        keep.add(name)
        draw(card_for(p), i, OUT / name)
        p["image"] = f"{SITE}/social/fb/{name}"
    for old in OUT.glob("*.png"):
        if old.name not in keep:
            old.unlink()
    QUEUE.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(keep)} pictures in {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
