"""CLI entry point: python -m collector (run from ds/ directory)."""

import argparse
import asyncio
import logging
import sys

from . import db, cookies, scraper, xhs


def main():
    parser = argparse.ArgumentParser(
        prog="collector",
        description="Xianyu & XHS data collector for DS analysis",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Debug logging")
    sub = parser.add_subparsers(dest="command")

    # -- collect (Xianyu) -----------------------------------------------
    p_collect = sub.add_parser("collect", help="Scrape Xianyu search results")
    p_collect.add_argument("keywords", nargs="+", help="Search keywords")
    p_collect.add_argument("--pages", type=int, default=3, help="Max pages per keyword (default: 3)")
    p_collect.add_argument("--min-price", type=float, default=None)
    p_collect.add_argument("--max-price", type=float, default=None)
    p_collect.add_argument("--account", default="default", help="Cookie account name")
    p_collect.add_argument("--no-headless", action="store_true", help="Show browser window")

    # -- collect-xhs ----------------------------------------------------
    p_xhs = sub.add_parser("collect-xhs", help="Collect XHS posts via MCP for signal discovery")
    p_xhs.add_argument("--keywords", nargs="*", default=None,
                        help="Keywords to search (default: built-in seed keywords)")
    p_xhs.add_argument("--detail", action="store_true",
                        help="Fetch full post detail for each result")
    p_xhs.add_argument("--sort-by", default="综合",
                        choices=["综合", "最新", "最多点赞", "最多评论", "最多收藏"])
    p_xhs.add_argument("--publish-time", default="不限",
                        choices=["不限", "一天内", "一周内", "半年内"])

    # -- import-cookies -------------------------------------------------
    p_import = sub.add_parser("import-cookies", help="Import Xianyu login cookies")
    p_import.add_argument("cookie_string", nargs="?", help="Raw cookie header string")
    p_import.add_argument("--file", dest="cookie_file", help="Path to exported cookies JSON file")
    p_import.add_argument("--account", default="default")

    # -- accounts -------------------------------------------------------
    sub.add_parser("accounts", help="List saved cookie accounts")

    # -- stats ----------------------------------------------------------
    sub.add_parser("stats", help="Show Xianyu collection statistics")

    # -- xhs-stats ------------------------------------------------------
    sub.add_parser("xhs-stats", help="Show XHS collection statistics")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    if args.command == "collect":
        asyncio.run(_cmd_collect(args))
    elif args.command == "collect-xhs":
        asyncio.run(_cmd_collect_xhs(args))
    elif args.command == "import-cookies":
        _cmd_import_cookies(args)
    elif args.command == "accounts":
        _cmd_accounts()
    elif args.command == "stats":
        _cmd_stats()
    elif args.command == "xhs-stats":
        _cmd_xhs_stats()


# ======================================================================
# Commands
# ======================================================================

async def _cmd_collect(args):
    conn = db.get_connection()
    db.ensure_tables(conn)

    headless = not args.no_headless

    async with scraper.XianyuScraper(account_name=args.account, headless=headless) as s:
        for keyword in args.keywords:
            run_id = db.start_scrape_run(conn, keyword)
            new_count = 0
            change_count = 0

            try:
                items = await s.search(
                    keyword,
                    min_price=args.min_price,
                    max_price=args.max_price,
                    max_pages=args.pages,
                )

                for item in items:
                    is_new, price_changed = db.upsert_product(conn, item, keyword)
                    if is_new:
                        new_count += 1
                    if price_changed:
                        change_count += 1

                conn.commit()
                db.finish_scrape_run(conn, run_id, args.pages, len(items), new_count, change_count, "done")
                print(f"✓ '{keyword}': {len(items)} found, {new_count} new, {change_count} price changes")

            except Exception as e:
                db.finish_scrape_run(conn, run_id, 0, 0, 0, 0, f"error: {e}")
                logging.error("Collect failed for '%s': %s", keyword, e)

    conn.close()


async def _cmd_collect_xhs(args):
    conn = db.get_connection()
    db.ensure_tables(conn)

    keywords = args.keywords or xhs.SEED_KEYWORDS
    posts = await xhs.collect(
        keywords,
        fetch_detail=args.detail,
        sort_by=args.sort_by,
        publish_time=args.publish_time,
    )

    for kw in keywords:
        kw_posts = [p for p in posts if p.get("keyword") == kw]
        run_id = db.start_xhs_scrape_run(conn, kw)
        new_count = 0
        try:
            for post in kw_posts:
                is_new = db.upsert_xhs_post(conn, post, kw)
                if is_new:
                    new_count += 1
            conn.commit()
            db.finish_xhs_scrape_run(conn, run_id, len(kw_posts), new_count, "done")
            print(f"✓ XHS '{kw}': {len(kw_posts)} found, {new_count} new")
        except Exception as e:
            db.finish_xhs_scrape_run(conn, run_id, 0, 0, f"error: {e}")
            logging.error("XHS collect failed for '%s': %s", kw, e)

    conn.close()
    print(f"\nTotal: {len(posts)} XHS posts collected across {len(keywords)} keywords")


def _cmd_import_cookies(args):
    if args.cookie_file:
        cookie_list = cookies.load_cookies_from_file(args.cookie_file)
    elif args.cookie_string:
        cookie_list = cookies.parse_cookie_string(args.cookie_string)
    else:
        print("Error: provide a cookie string or --file path", file=sys.stderr)
        sys.exit(1)

    if not cookie_list:
        print("Error: no cookies parsed from input", file=sys.stderr)
        sys.exit(1)

    cookies.save_cookies(cookie_list, args.account)
    print(f"✓ Saved {len(cookie_list)} cookies to account '{args.account}'")


def _cmd_accounts():
    accs = cookies.list_accounts()
    if not accs:
        print("No accounts found. Run 'import-cookies' first.")
        return
    print(f"Accounts ({len(accs)}):")
    for name in accs:
        c = cookies.load_cookies(name)
        print(f"  {name} ({len(c)} cookies)")


def _cmd_stats():
    conn = db.get_connection()
    db.ensure_tables(conn)
    s = db.get_stats(conn)
    conn.close()

    print(f"Products:       {s['total_products']}")
    print(f"Scrape runs:    {s['total_runs']}")
    print(f"Price changes:  {s['total_price_changes']}")
    print()

    if s["keywords"]:
        print("Products by keyword:")
        for kw, cnt in s["keywords"]:
            print(f"  {kw}: {cnt}")
        print()

    if s["last_run"]:
        lr = s["last_run"]
        print(f"Last run: '{lr['keyword']}' at {lr['started_at']} — {lr['status']}")
        print(f"  Found {lr['products_found']}, new {lr['new_products']}, price changes {lr['price_changes']}")


def _cmd_xhs_stats():
    conn = db.get_connection()
    db.ensure_tables(conn)
    s = db.get_xhs_stats(conn)
    conn.close()

    print(f"XHS Posts:      {s['total_posts']}")
    print(f"XHS Runs:       {s['total_runs']}")
    print()

    if s["keywords"]:
        print("Posts by keyword:")
        for kw, cnt in s["keywords"]:
            print(f"  {kw}: {cnt}")
        print()

    if s["last_run"]:
        lr = s["last_run"]
        print(f"Last run: '{lr['keyword']}' at {lr['started_at']} — {lr['status']}")
        print(f"  Found {lr['posts_found']}, new {lr['new_posts']}")


if __name__ == "__main__":
    main()
