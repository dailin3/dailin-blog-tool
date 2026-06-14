#!/usr/bin/env python3
"""dailin — blog query tool for dailin.tech"""

import argparse
import json
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

DEFAULT_DATA_DIR = os.path.expanduser("~/quartz/public/data")


def resolve_dirs(args):
    data_dir = (getattr(args, "data_dir", None) or
                os.environ.get("DAILIN_DATA_DIR") or
                DEFAULT_DATA_DIR)
    return data_dir, os.path.join(data_dir, "articles.json"), os.path.join(data_dir, "content")


def load_articles(articles_json):
    if not os.path.exists(articles_json):
        print(f"Error: {articles_json} not found. Run quartz build first.", file=sys.stderr)
        sys.exit(1)
    with open(articles_json) as f:
        return json.load(f)


def cmd_recent(args):
    _, articles_json, _ = resolve_dirs(args)
    articles = load_articles(articles_json)
    for a in articles[:args.n]:
        date_str = a["date"][:10] if a["date"] else "unknown"
        tags = " ".join(f"#{t}" for t in a["tags"])
        print(f"{date_str}  {a['slug']}  {a['title']}")
        if tags:
            print(f"         {tags}")
        print()


def cmd_tag(args):
    _, articles_json, _ = resolve_dirs(args)
    articles = load_articles(articles_json)
    tag = args.tag.lower()
    matched = [
        a for a in articles
        if any(t.lower() == tag or t.lower().startswith(tag + "/") for t in a["tags"])
    ]
    if args.n:
        matched = matched[:args.n]
    if not matched:
        print(f"No articles found with tag '{tag}'")
        return
    for a in matched:
        date_str = a["date"][:10] if a["date"] else "unknown"
        tags = " ".join(f"#{t}" for t in a["tags"])
        print(f"{date_str}  {a['slug']}  {a['title']}")
        print(f"         {tags}")
        print()


def cmd_tags(args):
    _, articles_json, _ = resolve_dirs(args)
    articles = load_articles(articles_json)
    tag_counts: dict[str, int] = {}
    for a in articles:
        for t in a["tags"]:
            tag_counts[t] = tag_counts.get(t, 0) + 1
    for tag, count in sorted(tag_counts.items(), key=lambda x: -x[1]):
        print(f"{tag:30s}  {count} articles")


def cmd_get(args):
    _, _, content_dir = resolve_dirs(args)
    slug = args.slug
    # Try exact match first
    content_path = os.path.join(content_dir, slug + ".md")
    if os.path.exists(content_path):
        with open(content_path) as f:
            print(f.read().rstrip())
        return
    # Try fuzzy match — search all content dirs for filename match
    for root, _dirs, files in os.walk(content_dir):
        for f in files:
            if f == slug + ".md" or f.startswith(slug + "."):
                with open(os.path.join(root, f)) as fp:
                    print(fp.read().rstrip())
                return
    print(f"Error: article '{slug}' not found", file=sys.stderr)
    sys.exit(1)


def cmd_search(args):
    _, articles_json, _ = resolve_dirs(args)
    articles = load_articles(articles_json)
    q = args.query.lower()
    matched = [
        a for a in articles
        if q in a["title"].lower() or q in a["description"].lower() or q in a["slug"].lower()
    ]
    if not matched:
        print(f"No articles matching '{args.query}'")
        return
    for a in matched:
        date_str = a["date"][:10] if a["date"] else "unknown"
        tags = " ".join(f"#{t}" for t in a["tags"])
        print(f"{date_str}  {a['slug']}  {a['title']}")
        print(f"         {tags}")
        print()


# --- HTTP API Server ---

class DailinAPI(BaseHTTPRequestHandler):
    data_dir: str = ""

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        qs = parse_qs(parsed.query)

        articles_json = os.path.join(self.data_dir, "articles.json")

        if path.startswith("/api/article/"):
            slug = path[len("/api/article/"):]
            if slug.endswith(".md"):
                slug = slug[:-3]
            content_path = os.path.join(self.data_dir, "content", slug + ".md")
            if not os.path.exists(content_path):
                self.send_error(404, f"Article '{slug}' not found")
                return
            with open(content_path) as f:
                self._text(f.read())
            return

        # All remaining endpoints need articles.json
        articles = load_articles(articles_json)

        if path == "/api/articles" or path == "/api/articles/recent":
            tag = qs.get("tag", [None])[0]
            if tag:
                tag_lower = tag.lower()
                articles = [
                    a for a in articles
                    if any(t.lower() == tag_lower or t.lower().startswith(tag_lower + "/") for t in a["tags"])
                ]
            if "recent" in path:
                n = int(qs.get("n", [10])[0])
                articles = articles[:n]
            self._json(articles)

        elif path == "/api/tags":
            tag_counts: dict[str, int] = {}
            for a in articles:
                for t in a["tags"]:
                    tag_counts[t] = tag_counts.get(t, 0) + 1
            self._json(tag_counts)

        elif path == "/api/search":
            q = qs.get("q", [None])[0]
            if not q:
                self._json({"error": "missing ?q="}, 400)
                return
            ql = q.lower()
            matched = [
                a for a in articles
                if ql in a["title"].lower() or ql in a["description"].lower() or ql in a["slug"].lower()
            ]
            self._json(matched)

        elif path == "/api/ping":
            self._json({"status": "ok"})

        else:
            self.send_error(404)

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _text(self, data, status=200):
        body = data.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        sys.stderr.write(f"[dailin] {args[0]} {args[1]} {args[2]}\n")


def cmd_serve(args):
    data_dir, _, _ = resolve_dirs(args)
    port = args.port
    DailinAPI.data_dir = data_dir
    server = HTTPServer(("127.0.0.1", port), DailinAPI)
    print(f"[dailin] API server at http://127.0.0.1:{port}")
    print(f"[dailin] Data: {data_dir}")
    print(f"[dailin] Endpoints:")
    print(f"  GET /api/articles             all articles")
    print(f"  GET /api/articles?tag=ai      filter by tag")
    print(f"  GET /api/articles/recent?n=5  recent articles")
    print(f"  GET /api/tags                 all tags with counts")
    print(f"  GET /api/article/<slug>       article content (markdown)")
    print(f"  GET /api/search?q=<query>     full-text search")
    print(f"  GET /api/ping                 health check")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[dailin] server stopped")
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description="dailin — blog query tool")
    parser.add_argument("--data-dir", help=f"Data directory (default: {DEFAULT_DATA_DIR})")
    sub = parser.add_subparsers(dest="command")

    p_recent = sub.add_parser("recent", help="Show recent articles")
    p_recent.add_argument("-n", type=int, default=10)

    p_tag = sub.add_parser("tag", help="Show articles by tag")
    p_tag.add_argument("tag")
    p_tag.add_argument("-n", type=int)

    p_tags = sub.add_parser("tags", help="List all tags")

    p_get = sub.add_parser("get", help="Get article content by slug")
    p_get.add_argument("slug")

    p_search = sub.add_parser("search", help="Search articles")
    p_search.add_argument("query")

    p_serve = sub.add_parser("serve", help="Start API server")
    p_serve.add_argument("--port", type=int, default=8766)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    {
        "recent": cmd_recent,
        "tag": cmd_tag,
        "tags": cmd_tags,
        "get": cmd_get,
        "search": cmd_search,
        "serve": cmd_serve,
    }[args.command](args)


if __name__ == "__main__":
    main()
