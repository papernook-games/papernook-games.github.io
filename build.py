"""Build the Papernook Games legal site (multi-app) into ./docs.

Source of truth: content/studio.json + content/apps/*.json + content/privacy.md + content/terms.md
Output:          docs/  (committed; GitHub Pages publishes branch main, folder /docs)

The folder must be named `docs` because GitHub Pages only accepts `/` or `/docs`
as the publishing folder for a branch — see README.

Run:  python build.py
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import shutil

ROOT = pathlib.Path(__file__).resolve().parent
CONTENT = ROOT / "content"
SITE = ROOT / "docs"

# --------------------------------------------------------------------------- #
# Markdown -> HTML (paragraph / list / table aware, tolerant of hard wraps)
# --------------------------------------------------------------------------- #


def inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" rel="noopener">\1</a>', text)

    def bare(m: re.Match) -> str:
        raw = m.group(1)
        core = raw.rstrip(".,;:)")
        return '<a href="{0}" rel="noopener">{0}</a>{1}'.format(core, raw[len(core):])

    return re.sub(r"(?<![\">])(https?://[^\s<]+)", bare, text)


def blocks(markdown: str) -> list[list[str]]:
    """Group hard-wrapped source lines into paragraphs / lists / tables."""
    lines = markdown.splitlines()
    out: list[list[str]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.lstrip().startswith(">"):
            while i < len(lines) and (not lines[i].strip() or lines[i].lstrip().startswith(">")):
                i += 1
            continue
        block = [line.rstrip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].lstrip().startswith(">"):
            block.append(lines[i].rstrip())
            i += 1
        out.append(block)
    return out


def render(block: list[str]) -> str:
    first = block[0].lstrip()
    if first.startswith("#"):
        level = len(first) - len(first.lstrip("#"))
        return "<h{0}>{1}</h{0}>".format(level, inline(first.lstrip("# ")))
    if first.startswith("|"):
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in block]
        if len(rows) > 1 and all(set(c) <= set("-: ") for c in rows[1]):
            rows.pop(1)
        head = "".join("<th>{}</th>".format(inline(c)) for c in rows[0])
        body = "".join(
            "<tr>{}</tr>".format("".join("<td>{}</td>".format(inline(c)) for c in row))
            for row in rows[1:]
        )
        return "<table><thead><tr>{}</tr></thead><tbody>{}</tbody></table>".format(head, body)
    for pattern, tag in ((r"^- ", "ul"), (r"^\d+\.\s", "ol")):
        if re.match(pattern, first):
            items: list[str] = []
            for ln in block:
                s = ln.strip()
                if re.match(pattern, s):
                    items.append(re.sub(pattern if tag == "ol" else r"^- ", "", s))
                elif items:
                    items[-1] += " " + s
            return "<{0}>{1}</{0}>".format(tag, "".join("<li>{}</li>".format(inline(x)) for x in items))
    return "<p>{}</p>".format(inline(" ".join(ln.strip() for ln in block)))


def convert(markdown: str) -> str:
    return "\n".join(render(b) for b in blocks(markdown))


def fill(text: str, tokens: dict[str, str]) -> str:
    for key, value in tokens.items():
        text = text.replace("{{" + key + "}}", value)
    return text


# --------------------------------------------------------------------------- #
# Content loading
# --------------------------------------------------------------------------- #


def load_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


STUDIO = load_json(CONTENT / "studio.json")
APPS = [load_json(p) for p in sorted((CONTENT / "apps").glob("*.json"))]
APPS.sort(key=lambda a: (a.get("order", 99), a["name"].lower()))

SITE_URL = STUDIO["site"].rstrip("/")
STUDIO_NAME = STUDIO["studio"]
OPERATOR = STUDIO["operator"]
ADDRESS = STUDIO["address"]
EMAIL = STUDIO["email"]
LAW = STUDIO["governing_law"]
EFFECTIVE = STUDIO["effective_date"]


# --------------------------------------------------------------------------- #
# Fragments
# --------------------------------------------------------------------------- #


def app_url(app: dict, page: str = "") -> str:
    base = f"/apps/{app['slug']}/"
    return base if not page else base + page + "/"


def ads_label(app: dict) -> str:
    names = []
    if app["ads"].get("admob"):
        names.append("Google AdMob")
    if app["ads"].get("applovin"):
        names.append("AppLovin")
    if app["ads"].get("wechat"):
        names.append("WeChat Mini Game ads")
    return ", ".join(names) if names else "none"


def data_table(app: dict) -> str:
    rows: list[tuple[str, str, str, str]] = []
    analytics = app.get("analytics") == "firebase"
    crash = bool(app.get("crashlytics"))
    ads = bool(app["ads"].get("admob") or app["ads"].get("applovin"))

    if analytics:
        rows.append((
            "App activity",
            "Anonymous gameplay events: level or round started and finished, score, virtual currency earned or "
            "spent, screens opened, ads watched, purchases made",
            "Balance difficulty, understand progression, measure ad and purchase funnels",
            "Firebase Analytics, only if analytics is on",
        ))
        rows.append((
            "App instance ID",
            "A random identifier generated by the Firebase SDK for this installation; not linked to your name, "
            "email or phone",
            "Count sessions and installs, group events",
            "Firebase Analytics",
        ))
    if crash:
        rows.append((
            "Device &amp; diagnostics",
            "Device model, OS version, language, app version, crash stack traces, Crashlytics installation ID",
            "Diagnose crashes and compatibility problems",
            "Firebase Crashlytics",
        ))
    if ads or analytics:
        source = ", ".join((["Google Mobile Ads SDK"] if ads else []) + (["Firebase"] if analytics else []))
        rows.append((
            "IP address",
            "The network address your device uses; also used by Google to infer an approximate country or region",
            "Deliver ads, prevent fraud and abuse, aggregate geography", source,
        ))
    if ads:
        rows.append((
            "Approximate location",
            "Country or region inferred from your IP address; <strong>not</strong> GPS or precise location",
            "Ad delivery and aggregate statistics", "Google Mobile Ads SDK",
        ))
        rows.append((
            "Advertising data",
            "Advertising ID (when available), ad impressions, estimated ad revenue, your consent choices",
            "Show ads and measure ad performance",
            "Google Mobile Ads SDK" + (", AppLovin SDK" if app["ads"].get("applovin") else "")
            + ", User Messaging Platform",
        ))
    if app.get("iap"):
        rows.append((
            "Purchase history",
            "Which in-app products were bought (product ID, price, currency shown at purchase) and their status",
            "Deliver purchases, restore them, answer support requests", "Google Play Billing",
        ))
    settings_desc = "Sound on/off, language, vibration and control preferences"
    if analytics:
        settings_desc += ", analytics on/off"
    if ads:
        settings_desc += ', "Remove Ads" entitlement'
    rows.append((
        "Settings",
        settings_desc,
        "Remember your preferences", "Stored locally on your device",
    ))
    rows.append((
        "Support messages",
        "If you email us: your email address and the content of your message",
        "Answer your request", "Your email provider",
    ))

    head = ("<table><thead><tr><th>Data</th><th>What it is</th><th>Why</th><th>Source</th></tr></thead><tbody>")
    body = "".join(
        "<tr>{}</tr>".format("".join(f"<td>{c}</td>" for c in row)) for row in rows
    )
    return head + body + "</tbody></table>"


def analytics_paragraph(app: dict) -> str:
    if app.get("analytics") != "firebase":
        return "<p>This App does not send gameplay analytics.</p>"
    if app.get("analytics_default") == "on":
        return (
            "<p><strong>Analytics is on by default and can be switched off.</strong> Anonymous gameplay events are "
            "only sent while analytics is enabled. You can turn it off at any time in <strong>Settings &rarr; "
            "Analytics</strong>; turning it off stops new events and discards events still queued on the device. "
            "In the EEA, the UK and Switzerland we ask for your consent before analytics starts.</p>"
        )
    return (
        "<p><strong>Analytics is off by default.</strong> No analytics events are sent until you turn analytics on "
        "in <strong>Settings &rarr; Analytics</strong>. If you never turn it on, the App only uses the data needed "
        "to serve ads, process purchases and report crashes.</p>"
    )


def privacy_blocks(apps: list[dict]) -> dict[str, str]:
    """Per-App conditional policy fragments (providers / user choices / retention)."""
    analytics = any(a.get("analytics") == "firebase" for a in apps)
    crash = any(bool(a.get("crashlytics")) for a in apps)
    admob = any(a["ads"].get("admob") for a in apps)
    applovin = any(a["ads"].get("applovin") for a in apps)
    ads = admob or applovin

    rows: list[tuple[str, str, str]] = []
    if analytics or crash:
        purposes = []
        if analytics:
            purposes.append("analytics where enabled and remote configuration")
        if crash:
            purposes.append("crash reporting")
        rows.append((
            "Google LLC (Firebase Analytics, Remote Config, Crashlytics)",
            "; ".join(purposes).capitalize(),
            "Processor acting on our instructions",
            "https://firebase.google.com/support/privacy",
        ))
    if admob:
        rows.append((
            "Google LLC (AdMob / Google Mobile Ads, User Messaging Platform)",
            "Advertising and consent management",
            "Independent controller for advertising",
            "https://policies.google.com/technologies/ads",
        ))
    if applovin:
        rows.append((
            "AppLovin Corporation (AppLovin MAX / AppLovin ads)",
            "Advertising",
            "Independent controller for advertising",
            "https://www.applovin.com/privacy/",
        ))
    rows.append((
        "Google Play",
        "Billing and purchase delivery",
        "Independent controller",
        "https://policies.google.com/privacy",
    ))
    table = (
        "<table><thead><tr><th>Provider</th><th>Purpose</th><th>Role</th><th>Policy</th></tr></thead><tbody>"
        + "".join(
            "<tr><td>{}</td><td>{}</td><td>{}</td><td><a href=\"{}\" rel=\"noopener\">{}</a></td></tr>".format(
                html.escape(name), html.escape(purpose), html.escape(role), url, url)
            for name, purpose, role, url in rows
        )
        + "</tbody></table>"
    )
    if ads:
        partners = []
        if admob:
            partners.append("Google")
        if applovin:
            partners.append("AppLovin")
        partner_names = " and ".join(partners)
        ad_note = (
            "<p>For advertising, " + partner_names + " and their ad partners may collect your IP address, advertising "
            "ID, device information and ad interactions, and may combine them with data from other apps and sites to "
            "personalise and measure ads. See \"How Google uses information from sites or apps that use our "
            "services\" (https://policies.google.com/technologies/partner-sites) and Google's ad settings "
            "(https://adssettings.google.com), where you can control personalised advertising.</p>"
        )
    else:
        ad_note = (
            "<p>This App does not include an advertising or analytics SDK. The only third-party service used is "
            "Google Play Billing, to process in-app purchases.</p>"
        )
    provider_table = table + ad_note

    choices: list[str] = []
    if analytics:
        choices.append(
            "- **Analytics:** Switch analytics on or off at any time in **Settings → Analytics**. Turning it off "
            "stops new events from being sent and deletes events still waiting to be sent on the device. Whether it "
            "starts on or off is stated on the App's page."
        )
    if ads:
        choices.append(
            "- **Ads and consent:** In the EEA, the UK and Switzerland the App asks for your consent before using "
            "your data for personalised advertising. If you do not consent, you may still see non-personalised ads. "
            "You can change your choice later in **Settings → Privacy options** (shown where the law requires it) or "
            "by emailing us. You can also reset or delete your advertising ID in the Android system settings, and "
            "control personalised ads at https://adssettings.google.com."
        )
        choices.append(
            "- **US state privacy rights:** Depending on your state (for example California under the CCPA/CPRA), "
            "you may have the right to know, access, correct or delete personal information, and to opt out of the "
            "\"sale\" or \"sharing\" of personal information. We do not sell personal information for money. "
            "Personalised advertising may count as \"sharing\" under some state laws; you can opt out through the "
            "privacy choices form shown in the App where required, or by emailing us. We do not use sensitive "
            "personal information for advertising."
        )
    if choices:
        choices_html = convert("\n".join(choices))
    else:
        choices_html = (
            "<p><strong>Analytics and ads:</strong> This App does not send gameplay analytics and does not show ads. "
            "There are no analytics or advertising consent choices to manage in the App.</p>"
        )

    retention: list[str] = []
    if analytics:
        retention.append(
            "- **Firebase Analytics:** 2 months by default; up to 14 months only if a longer retention period is "
            "configured in Firebase."
        )
    if crash:
        retention.append("- **Firebase Crashlytics:** about 90 days.")
    if ads:
        ad_partners = " and ".join(x for x in (["Google"] if admob else []) + (["AppLovin"] if applovin else []))
        retention.append("- **Advertising data:** retained by " + ad_partners + " under their own policies.")
    retention_html = "<ul>" + "".join(
        "<li>" + inline(x[2:]) + "</li>" for x in retention
    ) + "</ul>" if retention else (
        "<p>This App does not create analytics, crash-reporting or advertising records on third-party servers.</p>"
    )

    return {
        "provider_table": provider_table,
        "choices": choices_html,
        "retention": retention_html,
    }


def apps_table(link_page: str = "index") -> str:
    rows = []
    for app in APPS:
        status = "" if app.get("status") == "live" else " <em>(in development)</em>"
        rows.append(
            "<tr><td><a href=\"{0}\">{1}</a>{2}</td><td><code>{3}</code></td><td><a href=\"{4}\">Privacy</a> · "
            "<a href=\"{5}\">Terms</a></td></tr>".format(
                app_url(app), html.escape(app["name"]), status, html.escape(app["package"]),
                app_url(app, "privacy"), app_url(app, "terms"),
            )
        )
    return (
        "<table><thead><tr><th>App</th><th>Package</th><th>Documents</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


# --------------------------------------------------------------------------- #
# Page shell
# --------------------------------------------------------------------------- #

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · {studio}</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{canonical}">
<style>
:root{{color-scheme:light}}
body{{max-width:860px;margin:0 auto;padding:28px 18px 72px;font:16px/1.68 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#26313a;background:#fff}}
h1{{font-size:29px;line-height:1.25;margin:18px 0 6px}} h2{{font-size:20px;margin-top:34px}}
p{{margin:12px 0}} ul,ol{{margin:12px 0;padding-left:22px}} li{{margin:6px 0}}
table{{border-collapse:collapse;width:100%;margin:18px 0;font-size:14px}}
th,td{{border:1px solid #d6dde3;padding:8px;text-align:left;vertical-align:top}}
th{{background:#f2f6f9}} a{{color:#1a6bb5}} code{{background:#f2f6f9;padding:1px 4px;border-radius:3px}}
nav{{display:flex;gap:18px;flex-wrap:wrap;align-items:center;padding-bottom:14px;border-bottom:1px solid #e6ecf1}}
nav .brand{{font-weight:700;color:#26313a;text-decoration:none}}
.meta{{color:#5b6b78;font-size:14px;margin:0 0 20px}}
.cards{{display:grid;gap:14px;margin:22px 0}}
.card{{border:1px solid #d6dde3;border-radius:10px;padding:16px 18px}}
.card h3{{margin:0 0 6px;font-size:18px}} .card p{{margin:4px 0;color:#455562;font-size:15px}}
.badge{{display:inline-block;font-size:12px;padding:2px 8px;border-radius:999px;background:#eef4f1;color:#2c6b4f;margin-left:6px}}
.badge.dev{{background:#fff4e5;color:#8a5a12}}
footer{{margin-top:48px;padding-top:16px;border-top:1px solid #e6ecf1;color:#6b7a87;font-size:14px}}
footer a{{color:#6b7a87}}
</style>
</head>
<body>
<nav><a class="brand" href="/">{studio}</a><a href="/privacy/">Privacy Policy</a><a href="/terms/">Terms of Service</a><a href="/#apps">Games</a></nav>
{body}
<footer>{studio} · {operator} · {address} · <a href="mailto:{email}">{email}</a></footer>
</body>
</html>
"""


def write_page(rel: str, title: str, body: str, description: str = "") -> None:
    target = SITE / rel / "index.html" if rel else SITE / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    canonical = SITE_URL + ("/" if not rel else "/" + rel.strip("/") + "/")
    target.write_text(
        TEMPLATE.format(
            title=html.escape(title),
            studio=html.escape(STUDIO_NAME),
            body=body,
            description=html.escape(description or f"{STUDIO_NAME} — {title}"),
            canonical=canonical,
            operator=html.escape(OPERATOR),
            address=html.escape(ADDRESS),
            email=EMAIL,
        ),
        encoding="utf-8",
    )
    PAGES.append(canonical)


PAGES: list[str] = []


# --------------------------------------------------------------------------- #
# Documents
# --------------------------------------------------------------------------- #

PRIVACY_MD = (CONTENT / "privacy.md").read_text(encoding="utf-8")
TERMS_MD = (CONTENT / "terms.md").read_text(encoding="utf-8")


def privacy_body(app: dict | None) -> str:
    if app is None:
        heading = "Privacy Policy"
        subject = (
            "<p>This policy covers every game we publish (each, an \u201cApp\u201d). The App you are playing is listed "
            "below; its own page states exactly which data it collects.</p>"
            + apps_table()
        )
        tokens = {
            "data_table": (
                "<p>Because the Apps differ, the studio-wide page cannot show a single table. Open the App you are "
                "playing to see exactly what it collects: "
                + " · ".join(f"<a href=\"{app_url(a, 'privacy')}\">{html.escape(a['name'])}</a>" for a in APPS)
                + ".</p>"
            ),
            "analytics_paragraph": (
                "<p><strong>Analytics is used only in Apps whose page says so</strong> (currently: "
                + ", ".join(a["name"] for a in APPS if a.get("analytics") == "firebase")
                + "). Where analytics is off by default nothing is sent until you turn it on; where it is on by "
                "default you can switch it off in <strong>Settings &rarr; Analytics</strong>. In the EEA, the UK and "
                "Switzerland we ask for your consent before analytics starts.</p>"
            ),
        }
    else:
        heading = "Privacy Policy — " + app["name"]
        subject = (
            "<p>This policy covers <strong>{name}</strong> (<code>{package}</code>), a {genre} for {store}. It is part "
            "of the {studio} policy set; the studio-wide version is at <a href=\"/privacy/\">/privacy/</a>.</p>"
        ).format(
            name=html.escape(app["name"]), package=html.escape(app["package"]),
            genre=html.escape(app["genre"]), store=html.escape(app.get("store", "Google Play")),
            studio=html.escape(STUDIO_NAME),
        )
        tokens = {
            "data_table": data_table(app),
            "analytics_paragraph": analytics_paragraph(app),
        }

    tokens.update({
        "effective_date": EFFECTIVE,
        "studio_name": STUDIO_NAME,
        "operator": OPERATOR,
        "address": ADDRESS,
        "email": EMAIL,
        "law": LAW,
    })

    header = (
        f"<h1>{html.escape(heading)}</h1>"
        f'<p class="meta">Effective date: {EFFECTIVE} · Data controller: {html.escape(STUDIO_NAME)} '
        f'({html.escape(OPERATOR)}), {html.escape(ADDRESS)} · Contact: <a href="mailto:{EMAIL}">{EMAIL}</a></p>'
        + subject
    )

    # Raw HTML fragments are injected after conversion so the markdown escaper
    # does not turn the table into text.
    blocks = privacy_blocks(APPS if app is None else [app])
    fragments = {
        "@@DATA_TABLE@@": tokens.pop("data_table"),
        "@@ANALYTICS@@": tokens.pop("analytics_paragraph"),
        "@@PROVIDER_TABLE@@": blocks["provider_table"],
        "@@CHOICES@@": blocks["choices"],
        "@@RETENTION@@": blocks["retention"],
    }
    body = convert(fill(PRIVACY_MD, tokens))
    for sentinel, fragment in fragments.items():
        body = body.replace(f"<p>{sentinel}</p>", fragment).replace(sentinel, fragment)
    return header + body


def terms_body(app: dict | None) -> str:
    if app is None:
        heading = "Terms of Service"
        subject = (
            "<p>These Terms apply to every game we publish on Google Play and any other store listed on this site "
            "(each, an \u201cApp\u201d). Where an App has extra rules, they are listed on that App's page.</p>"
            + apps_table()
        )
        game_intro = (
            "Each App is a free-to-play game. We may add, change or remove features, levels, virtual items or "
            "advertising at any time."
        )
        items_intro = (
            "Our games may include virtual items and virtual currency, and some include a random-item "
            "\u201cgacha\u201d mechanic. Odds, where they apply, are displayed in the App before you spend anything."
        )
        ads_on = any(a["ads"].get("admob") or a["ads"].get("applovin") for a in APPS)
        third_party = ["app store billing"]
        if any(a["ads"].get("admob") for a in APPS):
            third_party.append("Google Mobile Ads")
        if any(a["ads"].get("applovin") for a in APPS):
            third_party.append("AppLovin")
        if any(a.get("analytics") == "firebase" or a.get("crashlytics") for a in APPS):
            third_party.append("Firebase")
        services = ", ".join(third_party)
        ads_section = (
            "The App may show video ads, including optional rewarded videos that give you in-game rewards, and "
            "interstitial ads. Where the App offers a \"Remove Ads\" purchase, it removes interstitial ads; rewarded "
            "videos remain optional. Where required by law, we ask for your consent before using your data for "
            "personalised ads; if you decline, you may still see non-personalised ads. See the Privacy Policy for "
            "details."
        ) if ads_on else "The App does not show advertisements."
    else:
        heading = "Terms of Service — " + app["name"]
        subject = (
            "<p>These Terms cover <strong>{name}</strong> (<code>{package}</code>). The studio-wide version is at "
            "<a href=\"/terms/\">/terms/</a>.</p>"
        ).format(name=html.escape(app["name"]), package=html.escape(app["package"]))
        ads_on = bool(app["ads"].get("admob") or app["ads"].get("applovin"))
        game_intro = (
            "{name} is a {genre}. We may add, change or remove features, levels or virtual items at any time."
        ).format(name=app["name"], genre=app["genre"])
        if ads_on:
            game_intro = (
                "{name} is a {genre}. We may add, change or remove features, levels, virtual items or advertising at "
                "any time."
            ).format(name=app["name"], genre=app["genre"])
        items_intro = app["virtual_items"]
        third_party = ["app store billing"]
        if app["ads"].get("admob"):
            third_party.append("Google Mobile Ads")
        if app["ads"].get("applovin"):
            third_party.append("AppLovin")
        if app.get("analytics") == "firebase" or app.get("crashlytics"):
            third_party.append("Firebase")
        services = ", ".join(third_party)
        ads_section = (
            "The App may show video ads, including optional rewarded videos that give you in-game rewards, and "
            "interstitial ads. Where the App offers a \"Remove Ads\" purchase, it removes interstitial ads; rewarded "
            "videos remain optional. Where required by law, we ask for your consent before using your data for "
            "personalised ads; if you decline, you may still see non-personalised ads. See the Privacy Policy for "
            "details."
        ) if ads_on else "The App does not show advertisements."

    tokens = {
        "advertising": ads_section,
        "third_parties": services,
        "effective_date": EFFECTIVE,
        "studio_name": STUDIO_NAME,
        "operator": OPERATOR,
        "address": ADDRESS,
        "email": EMAIL,
        "law": LAW,
        "game_intro": game_intro,
        "items_intro": items_intro,
    }

    header = (
        f"<h1>{html.escape(heading)}</h1>"
        f'<p class="meta">Effective date: {EFFECTIVE} · Published by {html.escape(STUDIO_NAME)} '
        f'({html.escape(OPERATOR)}) · Contact: <a href="mailto:{EMAIL}">{EMAIL}</a></p>'
        + subject
    )
    return header + convert(fill(TERMS_MD, tokens))


def app_card(app: dict) -> str:
    status = "" if app.get("status") == "live" else '<span class="badge dev">in development</span>'
    return (
        '<div class="card"><h3><a href="{url}">{name}</a>{status}</h3>'
        "<p>{genre} · <code>{package}</code> · {store}</p>"
        "<p>Ads: {ads} · Purchases: {iap} · Analytics: {analytics}</p>"
        '<p><a href="{privacy}">Privacy policy</a> · <a href="{terms}">Terms of service</a></p></div>'
    ).format(
        url=app_url(app), name=html.escape(app["name"]), status=status,
        genre=html.escape(app["genre"]), package=html.escape(app["package"]),
        store=html.escape(app.get("store", "Google Play")),
        ads=html.escape(ads_label(app)),
        iap="yes" if app.get("iap") else "no",
        analytics="Firebase (opt-in)" if app.get("analytics_default") == "off" and app.get("analytics") == "firebase"
        else ("Firebase (on by default, can be disabled)" if app.get("analytics") == "firebase" else "none"),
        privacy=app_url(app, "privacy"), terms=app_url(app, "terms"),
    )


# --------------------------------------------------------------------------- #
# Emit
# --------------------------------------------------------------------------- #

if SITE.exists():
    shutil.rmtree(SITE)
SITE.mkdir(parents=True)

write_page(
    "",
    "Games, privacy policies and terms",
    "<h1>{studio}</h1><p>We are a small independent studio. This site hosts the privacy policy and terms of "
    "service for every game we publish, plus the app-ads.txt file our ad partners require.</p>"
    "<h2 id=\"apps\">Games</h2><div class=\"cards\">{cards}</div>"
    "<h2>Documents</h2><ul><li><a href=\"/privacy/\">Privacy Policy</a> — one policy, one page per App</li>"
    "<li><a href=\"/terms/\">Terms of Service</a> — one set of terms, one page per App</li>"
    "<li><a href=\"/app-ads.txt\">app-ads.txt</a> — authorized ad sellers</li></ul>"
    "<h2>Contact</h2><p>Questions about privacy, purchases or a bug: "
    "<a href=\"mailto:{email}\">{email}</a>.</p>".format(
        studio=html.escape(STUDIO_NAME),
        cards="".join(app_card(a) for a in APPS),
        email=EMAIL,
    ),
    "Privacy policies, terms of service and app-ads.txt for all Papernook Games titles.",
)

write_page("privacy", "Privacy Policy", privacy_body(None),
           "How Papernook Games collects, uses and shares data across its games.")
write_page("terms", "Terms of Service", terms_body(None),
           "Terms of service for Papernook Games titles.")

for app in APPS:
    write_page(f"apps/{app['slug']}", app["name"], (
        '<h1>{name}{status}</h1><p class="meta">{genre} · <code>{package}</code> · {store}</p>'
        "<h2>Legal</h2><ul>"
        '<li><a href="{privacy}">Privacy Policy for {name}</a></li>'
        '<li><a href="{terms}">Terms of Service for {name}</a></li></ul>'
        "<h2>Support</h2><p>Email <a href=\"mailto:{email}\">{email}</a> and mention the App name and version.</p>"
        "{note}"
    ).format(
        name=html.escape(app["name"]),
        status="" if app.get("status") == "live" else '<span class="badge dev">in development</span>',
        genre=html.escape(app["genre"]), package=html.escape(app["package"]),
        store=html.escape(app.get("store", "Google Play")),
        privacy=app_url(app, "privacy"), terms=app_url(app, "terms"), email=EMAIL,
        note=("<p>" + html.escape(app["note"]) + "</p>") if app.get("note") else "",
    ), f"{app['name']} — legal documents and support.")
    write_page(f"apps/{app['slug']}/privacy", f"Privacy Policy — {app['name']}", privacy_body(app),
               f"Privacy policy for {app['name']}.")
    write_page(f"apps/{app['slug']}/terms", f"Terms of Service — {app['name']}", terms_body(app),
               f"Terms of service for {app['name']}.")

# --- static files ---
app_ads = "google.com, {0}, DIRECT, {1}\n".format(STUDIO["admob_publisher_id"], STUDIO["admob_cert_authority_id"])
(SITE / "app-ads.txt").write_text(app_ads, encoding="utf-8")
well_known = SITE / ".well-known"
well_known.mkdir(parents=True, exist_ok=True)
(well_known / "app-ads.txt").write_text(app_ads, encoding="utf-8")

# GitHub Pages runs Jekyll by default, which skips dot-directories such as /.well-known
(SITE / ".nojekyll").write_text("", encoding="utf-8")

(SITE / "robots.txt").write_text("User-agent: *\nAllow: /\n\nSitemap: {0}/sitemap.xml\n".format(SITE_URL), encoding="utf-8")
(SITE / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join("  <url><loc>{0}</loc></url>\n".format(u) for u in PAGES + [SITE_URL + "/app-ads.txt"])
    + "</urlset>\n",
    encoding="utf-8",
)

(SITE / "404.html").write_text(
    '<!doctype html><html lang="en"><meta charset="utf-8"><title>Not found</title>'
    '<body style="font:16px/1.6 system-ui;max-width:640px;margin:80px auto;padding:0 18px">'
    f"<h1>Page not found</h1><p>Try the <a href=\"/\">{html.escape(STUDIO_NAME)} home page</a>, "
    "<a href=\"/privacy/\">Privacy Policy</a> or <a href=\"/terms/\">Terms of Service</a>.</p></body></html>",
    encoding="utf-8",
)

print("generated {0} pages + {1} static files into {2}".format(len(PAGES), 4, SITE))
for app in APPS:
    print("  app: {0:18s} {1}".format(app["slug"], SITE_URL + app_url(app, "privacy")))