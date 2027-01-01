#!/usr/bin/env python3
"""Recherche d'adresses .onion indexées par Ahmia — bibliothèque standard uniquement."""

from __future__ import annotations

import argparse
import html
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from dataclasses import dataclass

BASE_URL = "https://ahmia.fi"
USER_AGENT = "onion-find/2.0 (+https://github.com/)"
ONION_RE = re.compile(r"(?i)\b(?:[a-z2-7]{56}|[a-z2-7]{16})\.onion\b")
LINK_RE = re.compile(
    r'<a\b[^>]*\bhref=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
TAG_RE = re.compile(r"<[^>]+>")
HIDDEN_INPUT_RE = re.compile(r"<input\b[^>]*>", re.IGNORECASE)


@dataclass(frozen=True)
class Result:
    address: str
    title: str = ""
    url: str = ""
    description: str = ""


def clean_text(value: str) -> str:
    value = TAG_RE.sub(" ", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def fetch(url: str, *, referer: str | None = None, timeout: int = 20) -> str:
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html"}
    if referer:
        headers["Referer"] = referer
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def hidden_form_fields(page: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for tag in HIDDEN_INPUT_RE.findall(page):
        if not re.search(r'\btype\s*=\s*["\']hidden["\']', tag, re.I):
            continue
        name = re.search(r'\bname\s*=\s*["\']([^"\']+)["\']', tag, re.I)
        value = re.search(r'\bvalue\s*=\s*["\']([^"\']*)["\']', tag, re.I)
        if name:
            fields[html.unescape(name.group(1))] = (
                html.unescape(value.group(1)) if value else ""
            )
    return fields


def extract_results(page: str) -> list[Result]:
    found: dict[str, Result] = {}
    for match in LINK_RE.finditer(page):
        href = html.unescape(match.group(1))
        parsed = urllib.parse.urlparse(href)
        query = urllib.parse.parse_qs(parsed.query)
        redirect = query.get("redirect_url", [])
        if redirect:
            href = urllib.parse.unquote(redirect[0])

        address_match = ONION_RE.search(href)
        if not address_match:
            continue

        address = address_match.group(0).lower()
        title = clean_text(match.group(2))
        if title.lower() == address:
            title = ""

        url = href if href.startswith(("http://", "https://")) else f"http://{address}"
        tail = page[match.end():match.end() + 1800].split("</li>", 1)[0]
        paragraph = re.search(r"<p\b[^>]*>(.*?)</p>", tail, re.I | re.S)
        description = clean_text(paragraph.group(1)) if paragraph else ""

        previous = found.get(address)
        if previous is None or (not previous.title and title):
            found[address] = Result(address, title, url, description)

    # Ahmia peut présenter une adresse sans lien HTML exploitable.
    for match in ONION_RE.finditer(html.unescape(page)):
        address = match.group(0).lower()
        found.setdefault(address, Result(address, "", f"http://{address}", ""))

    return list(found.values())


def search(query: str, *, limit: int = 15, timeout: int = 20) -> list[Result]:
    fields: dict[str, str] = {}
    try:
        fields = hidden_form_fields(fetch(BASE_URL + "/", timeout=timeout))
    except (urllib.error.URLError, TimeoutError, OSError):
        # Le formulaire peut fonctionner sans jeton ; on tente quand même la recherche.
        pass

    fields["q"] = query
    url = BASE_URL + "/search/?" + urllib.parse.urlencode(fields)
    page = fetch(url, referer=BASE_URL + "/", timeout=timeout)
    results = extract_results(page)
    return results[:limit]


def print_results(results: list[Result], query: str) -> None:
    print(f"\nRésultats pour : {query}\n")
    if not results:
        print("Aucun résultat .onion trouvé.")
        return
    print(f"{len(results)} résultat(s)\n")
    for index, item in enumerate(results, 1):
        print(f"{index}. {item.title or '(sans titre)'}")
        print(f"   {item.url or 'http://' + item.address}")
        if item.description:
            print(f"   {item.description[:220]}")
        print()



def search_duckduckgo(query: str, *, limit: int = 15, timeout: int = 20) -> list[Result]:
    """Recherche Web classique via DuckDuckGo HTML ; ne recherche pas directement Tor."""
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    page = fetch(url, timeout=timeout)
    results: list[Result] = []
    seen: set[str] = set()
    for match in re.finditer(
        r'<a\b[^>]*class=["\'][^"\']*result__a[^"\']*["\'][^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
        page, re.I | re.S
    ):
        href = html.unescape(match.group(1))
        title = clean_text(match.group(2))
        parsed = urllib.parse.urlparse(href)
        params = urllib.parse.parse_qs(parsed.query)
        if params.get("uddg"):
            href = urllib.parse.unquote(params["uddg"][0])
        if not href.startswith(("http://", "https://")) or href in seen:
            continue
        seen.add(href)
        results.append(Result("", title, href, ""))
        if len(results) >= limit:
            break
    return results


def run_web_search(engine: str, query: str, limit: int, timeout: int) -> list[Result]:
    if engine == "ahmia":
        return search(query, limit=limit, timeout=timeout)
    if engine == "duckduckgo":
        return search_duckduckgo(query, limit=limit, timeout=timeout)
    if engine == "all":
        # Each provider is queried separately; one outage does not hide the other.
        combined: list[Result] = []
        for provider in ("ahmia", "duckduckgo"):
            try:
                items = run_web_search(provider, query, limit, timeout)
                combined.extend(items)
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
                continue
        return combined[:limit * 2]
    raise ValueError(f"Moteur inconnu : {engine}")


def render_page(engine: str = "all", query: str = "", results: list[Result] | None = None,
                error: str = "") -> str:
    engines = [("all", "Tous les moteurs"), ("ahmia", "Ahmia (.onion)"),
               ("duckduckgo", "DuckDuckGo (Web classique)")]
    options = "".join(
        f'<option value="{key}"{" selected" if engine == key else ""}>{label}</option>'
        for key, label in engines
    )
    cards = ""
    if results is not None:
        if not results:
            cards = '<p class="muted">Aucun résultat trouvé.</p>'
        else:
            for item in results:
                title = html.escape(item.title or item.address or item.url)
                url = html.escape(item.url, quote=True)
                desc = html.escape(item.description)
                tag = '<span class="tag">.onion</span>' if item.address else '<span class="tag">Web</span>'
                cards += f'<article><h3><a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a> {tag}</h3><p class="url">{url}</p><p>{desc}</p></article>'
    error_html = f'<div class="error">{html.escape(error)}</div>' if error else ""
    query_value = html.escape(query, quote=True)
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>onion_find — recherche</title><style>
:root{{color-scheme:dark}}*{{box-sizing:border-box}}body{{margin:0;background:#101522;color:#edf1f8;font:16px system-ui,sans-serif}}
main{{max-width:850px;margin:6vh auto;padding:24px}}.brand{{font-size:2rem;font-weight:800}}.muted{{color:#aab4c5}}
form{{display:flex;flex-wrap:wrap;gap:10px;margin:24px 0}}input,select,button{{font:inherit;padding:13px;border-radius:10px;border:1px solid #35425b;background:#1a2435;color:#fff}}
input{{flex:1;min-width:190px}}button{{background:#526dfe;border:0;font-weight:700;cursor:pointer}}article{{background:#1a2435;border:1px solid #2c3951;border-radius:12px;padding:16px;margin:12px 0}}
a{{color:#91adff;overflow-wrap:anywhere}}.url{{font-size:.85rem;color:#9caac0;overflow-wrap:anywhere}}.tag{{font-size:.7rem;background:#2b3952;border-radius:20px;padding:3px 8px}}.notice,.error{{padding:13px;border-radius:10px;margin:16px 0;background:#202d42}}.error{{background:#512c35}}
footer{{margin-top:32px;color:#9caac0;font-size:.85rem}}
</style></head><body><main><div class="brand">🧅 onion_find</div>
<p class="muted">Recherche locale avec Ahmia et DuckDuckGo.</p>
<div class="notice">Cette interface interroge des moteurs externes. Elle n'est pas un navigateur Tor et ne garantit pas la sécurité des sites trouvés. Pour ouvrir les sites .onion, utilise le navigateur Tor officiel.</div>
<form method="get" action="/"><select name="engine">{options}</select><input name="q" value="{query_value}" placeholder="Que souhaites-tu rechercher ?" required><button type="submit">Rechercher</button></form>
{error_html}<section>{cards}</section>
<footer>onion_find · Interface accessible uniquement depuis cet appareil par défaut · Ne saisis jamais de données sensibles sur un site inconnu.</footer>
</main></body></html>"""


def start_web_server(engine: str = "all", host: str = "127.0.0.1",
                     port: int = 8080, limit: int = 15, timeout: int = 20) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            selected = params.get("engine", [engine])[0].lower()
            query = params.get("q", [""])[0].strip()
            results = None
            error = ""
            if query:
                if selected not in {"all", "ahmia", "duckduckgo"}:
                    error = "Moteur non reconnu."
                else:
                    try:
                        results = run_web_search(selected, query, limit, timeout)
                    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
                        error = f"Erreur de recherche : {getattr(exc, 'reason', exc)}"
            body = render_page(selected, query, results, error).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            print("[web] " + (fmt % args))

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Interface onion_find disponible sur http://{host}:{port}")
    print("Appuie sur Ctrl+C pour arrêter le serveur.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\\nArrêt du serveur.")
    finally:
        server.server_close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Recherche Ahmia/DuckDuckGo et interface Web locale."
    )
    parser.add_argument("query", nargs="*", help="mots-clés à rechercher")
    parser.add_argument(
        "--web", nargs="?", const="all", choices=("all", "ahmia", "duckduckgo"),
        help="lance l'interface Web locale (all, ahmia ou duckduckgo)"
    )
    parser.add_argument("--host", default="127.0.0.1",
                        help="adresse d'écoute (défaut : 127.0.0.1, local uniquement)")
    parser.add_argument("--port", type=int, default=8080,
                        help="port HTTP (défaut : 8080)")
    parser.add_argument("-n", "--limit", type=int, default=15,
                        help="nombre maximum de résultats par moteur (défaut : 15)")
    parser.add_argument("--timeout", type=int, default=20,
                        help="délai réseau en secondes (défaut : 20)")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.limit < 1 or args.timeout < 1 or not (1 <= args.port <= 65535):
        print("--limit, --timeout et --port doivent être des valeurs positives valides.", file=sys.stderr)
        return 2

    if args.web:
        start_web_server(args.web, args.host, args.port, args.limit, args.timeout)
        return 0

    if args.query:
        query = " ".join(args.query)
        try:
            results = run_web_search("ahmia", query, args.limit, args.timeout)
            print_results(results, query)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            print(f"Erreur réseau : {getattr(exc, 'reason', exc)}", file=sys.stderr)
            return 1
        return 0

    print("=== onion_find — recherche Ahmia ===")
    print("Tape 'exit' ou 'quit' pour quitter.\n")
    while True:
        try:
            query = input("Recherche .onion > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nÀ bientôt !")
            break
        if query.lower() in {"exit", "quit"}:
            print("À bientôt !")
            break
        if query:
            try:
                print_results(search(query, limit=args.limit, timeout=args.timeout), query)
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
                print(f"Erreur réseau : {getattr(exc, 'reason', exc)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
