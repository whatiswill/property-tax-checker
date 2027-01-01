from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
APP = ROOT / "server" / "packet_app.js"


def test_checker_and_packet_share_one_comparison():
    for page in ("index.html", "packet.html"):
        html = (SITE / page).read_text()
        assert '<script src="compare.js"></script>' in html
        assert "function compare(" not in html  # the only copy lives in compare.js
    assert "function compare(" in (SITE / "compare.js").read_text()


def test_packet_keeps_the_legal_lines():
    html = APP.read_text()
    assert "not an appraisal" in html and "not legal advice" in html
    assert "not affiliated with any county" in html
    assert "We do not file, appear or speak for you" in html
    lowered = html.lower()
    for phrase in ("is worth $", "should be valued at", "fair value", "you will save"):
        assert phrase not in lowered
    assert 'name="robots" content="noindex"' in (SITE / "packet.html").read_text()


def test_packet_is_only_sent_after_payment():
    # The letters live in the server function, not in the public site folder.
    for f in SITE.glob("*.*"):
        if f.suffix in (".html", ".js"):
            text = f.read_text()
            assert "Board of Appeal and Equalization" not in text, f.name
            assert "sk_live" not in text and "sk_test" not in text and "rk_live" not in text, f.name
    fn = (ROOT / "functions" / "api" / "packet-code.js").read_text()
    assert "payment_status!=='paid'" in fn and "env.STRIPE_KEY" in fn
    assert "sk_live" not in fn and "rk_live" not in fn  # the key comes from Cloudflare, never the repo


def test_selling_is_off_until_will_says_go():
    js = (SITE / "compare.js").read_text()
    assert "SELLING=false" in js  # flip to true only on Will's say-so
    assert "BUY_URL='https://buy.stripe.com/" in js
    index = (SITE / "index.html").read_text()
    assert 'id="buy" hidden' in index  # the buy card starts hidden and shows only when selling is on
    assert "sk_live" not in js + index and "sk_test" not in js + index  # no secret keys, ever


def test_packet_code_copy_is_up_to_date():
    import sys
    sys.path.insert(0, str(ROOT / "server"))
    from build_packet_code import build
    assert (ROOT / "server" / "packet_code.js").read_text() == build(), "run: python server/build_packet_code.py"


def test_ohio_is_off_until_switched_on_and_says_what_ohio_boards_accept():
    js = (SITE / "compare.js").read_text()
    # Ohio counties on sale: only ones whose Board of Revision rules and 2026 values were checked.
    assert "SELL_IN=['franklin-oh','cuyahoga-oh','summit-oh','stark-oh','union-oh','lorain-oh','clark-oh','erie-oh','muskingum-oh','ottawa-oh','carroll-oh','logan-oh','medina-oh','lucas-oh','butler-oh','montgomery-oh','champaign-oh','morrow-oh','hocking-oh','lake-oh','fairfield-oh','shelby-oh']," in js
    app = (ROOT / "server" / "packet_app.js").read_text()
    for slug in ("franklin-oh", "cuyahoga-oh", "summit-oh", "stark-oh", "union-oh", "lorain-oh", "clark-oh", "erie-oh", "muskingum-oh", "ottawa-oh", "carroll-oh", "logan-oh", "medina-oh", "lucas-oh", "butler-oh", "montgomery-oh", "champaign-oh", "morrow-oh", "hocking-oh", "lake-oh", "fairfield-oh", "shelby-oh"):
        assert f"'{slug}':{{county:" in app  # every county on sale has its own checked filing details
    app = APP.read_text()
    oh = app[app.index("function renderOH("):app.index("async function load(")]
    for must in ("DTE 1", "March 31, 2027", "30 days", "penalty of perjury", "lower the value, leave it or raise it",
                 "generally do not accept", "$50,000", "We do not file, appear or speak for you"):
        assert must in app, must
    lowered = oh.lower()
    for phrase in ("is worth $", "you will save", "guarantee", "we file"):
        assert phrase not in lowered
    # Ohio boards can raise a value: the packet must warn when sales do not point lower, and the button needs a sales gap.
    assert "do not point to a lower value" in oh and "OH_MIN_GAP" in js and "r.located" in js


def test_packet_quotes_our_value_only_when_the_years_match():
    """The letters and complaint use the county value from our data only when it is the year the packet is about;
    otherwise the owner copies the figure in. The Ohio buy button needs the county's tax year 2026 values."""
    app = APP.read_text()
    assert "function years(c,want)" in app and "const emv=yr.match?data:f('cur'" in app
    assert app.count("yr=years(c,") == 2  # Minnesota and Ohio
    assert 'data-k="cur"' in (SITE / "packet.html").read_text()
    js = (SITE / "compare.js").read_text()
    assert "valueYear===OH_TAX_YEAR" in js and "OH_TAX_YEAR=2026" in js
    assert "FAC.standsFor(countyOf(cs))" in (SITE / "index.html").read_text()


def test_massachusetts_packet_sells_only_fiscal_2027_towns_and_keeps_to_the_abatement_rules():
    compare = (ROOT / "site" / "compare.js").read_text()
    assert "MA_SELLING=true" in compare  # Will switched Massachusetts on, December 10, 2026
    assert "MA_SELLING&&maOpen(path)&&before(maLastDay(path),now)&&valueYear===MA_FY-1&&" in compare  # only confirmed quarterly-bill towns, on fiscal 2027 values
    assert "cambridge" not in compare.split("const MA_OPEN=")[1].split(";")[0]  # its deadline was November 18, 2026
    assert "FAC.standsFor(countyOf(cs)),m.path)" in (ROOT / "site" / "index.html").read_text()
    app = (ROOT / "server" / "packet_app.js").read_text()
    for needed in ("State Tax Form 128", "February 1, 2027", "cannot extend or waive", "three months", "Appellate Tax Board",
                   "not an opinion of what your home is worth", "This page is not the form and cannot be filed in its place",
                   "We do not file, appear or speak for you", "penalties of perjury"):
        assert needed in app, needed
    assert "c.state==='MA'?renderMA" in app and "sampleState:q.get('state')==='oh'?'OH':q.get('state')==='ma'?'MA':'MN'" in \
        (ROOT / "functions" / "api" / "packet-code.js").read_text()


def test_connecticut_is_checker_only_and_asks_for_the_new_value_in_revalued_towns():
    page = (ROOT / "site" / "index.html").read_text()
    compare = (ROOT / "site" / "compare.js").read_text()
    assert "state!=='CT'&&" in compare  # no Connecticut packet is sold
    for needed in ("February 20, 2027", "Board of Assessment Appeals", "Superior Court", "townRv(m.path)",
                   "Type the new <b>appraised value</b> from your revaluation notice", "The value you type stays in your browser"):
        assert needed in page, needed
    assert "was worth" not in page


def test_new_states_are_checker_only_with_their_own_steps():
    compare = (SITE / "compare.js").read_text()
    page = (SITE / "index.html").read_text()
    assert "!['IL','TX','FL','NC','VA','WA','CO','PA','AZ','UT','OR','NV','WI','MI','MD','NE','NY','DC','TN','MO','OK','SC','GA','IA','MT','ID'].includes(state)" in compare  # no packet in Illinois, Texas, Florida, North Carolina, Virginia, Washington, Colorado, Pennsylvania or Arizona
    for name in ("ilSteps", "txSteps", "flSteps"):
        assert f"const {name}=" in page
    for key in ("IL:{", "TX:{", "FL:{"):
        assert key in page  # each has its own reminder text
    assert "Zillow" not in page


def test_ohio_form_is_filled_only_from_the_owners_answers():
    """The Ohio packet fills in form DTE 1 from the buyer's answers. The owner picks the value, can rewrite the
    reasons, signs and files; answers stay in the browser (localStorage) and are never sent anywhere."""
    app = APP.read_text()
    oh = app[app.index("function renderOH("):app.index("function renderMA(")]
    assert "Your DTE 1 answer sheet" in oh and "This page is not the form and cannot be filed in its place" in oh
    assert "You choose the value to enter. We do not calculate or recommend a value for your home" in oh
    assert "Needs your answer before you file." in oh  # a skipped or unsure answer is never turned into "No"
    assert "'again'," in oh and "YNS,'','A complaint means" in oh  # no default answer on line 14
    assert 'data-k="why" data-auto="1"' in oh and "Edit it freely" in oh
    assert "sign it yourself" in oh and "We do not file, appear or speak for you" in oh
    assert "$50,000 or more" in oh  # school board counter-complaint warning stays next to the value box
    assert "localStorage.setItem(KEEP" in app
    for bad in ("sendBeacon", "XMLHttpRequest", "method:"):
        assert bad not in oh, bad  # nothing the buyer types leaves the device
    assert oh.count("fetch(") == oh.count("fetch('forms/oh-dte1.pdf')") == 1  # the only request: the blank state form
    # The official form is filled in the browser; signature, date, notary and line 14 reasons are left to the owner.
    assert (SITE / "forms" / "oh-dte1.pdf").exists() and (SITE / "vendor" / "pdf-lib.min.js").exists()
    for never in ("'Date'", "Sworn to and signed", "The property was sold in an arms length transaction"):
        assert never not in oh, never
