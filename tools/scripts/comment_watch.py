"""Tell the mod's author when a new comment lands on one of the mod's pages.

The two sites do not do this well by themselves: Steam shows a new comment only on the site, and
Nexus Mods lists it among its site notifications with no text. This tool keeps a list of the
comments it has seen, and when a page has one that is not on the list it sends one push per
comment through ntfy (https://ntfy.sh), then adds it to the list.

    python -I tools/scripts/comment_watch.py
    python -I tools/scripts/comment_watch.py --nexus-json <file>
    python -I tools/scripts/comment_watch.py --dry-run

Where the comments come from.

  - Steam: the Workshop's own comment feed for the item, which anyone may read.
  - Nexus Mods: NOT fetched by this tool. Nexus keeps scripts off its pages on purpose (a bot
    check), and this tool does not try to get past it. Its comments are handed in with
    --nexus-json: a file holding a list of {"id", "author", "date", "text"}, written by whoever
    read the page in a real browser. Without the file, Nexus is left out of that run.

What it keeps, outside the repository (nothing of it is ever committed):

  - the list of comments seen: state.json in the folder given by --dir
    (default: .config/kcd2-mod-watch in the home folder)
  - the ntfy topic, the name pushes are sent to: the file ntfy-topic in the same folder, one
    line. Anyone who knows the name can read the pushes, so it is kept like a password: this
    tool never prints it.

Rules it follows. The first run on a page only fills the list and sends nothing. A comment is
added to the list only after its push was accepted, so a push that fails is sent again on the
next run. A comment by the author is added without a push.
A run that cannot read its own list, or cannot find Steam's comments in the feed, ends with 1.

Exit code: 0 all fine; 1 a page could not be read or a push failed; 3 there are new comments
and no ntfy topic to send them to.
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request

STEAM_OWNER = "76561198144913637"      # the Workshop author's public id, part of the feed's address
STEAM_ITEM = "3852185579"
STEAM_FEED = ("https://steamcommunity.com/comment/PublishedFile_Public/render/"
              + STEAM_OWNER + "/" + STEAM_ITEM + "/?start=0&count=50")
PAGES = {
    "steam": ("Steam Workshop", "https://steamcommunity.com/sharedfiles/filedetails/comments/" + STEAM_ITEM),
    "nexus": ("Nexus Mods", "https://www.nexusmods.com/kingdomcomedeliverance2/mods/4127?tab=posts"),
}
STEAM_OWNER_ACCOUNT = str(int(STEAM_OWNER) - 76561197960265728)   # the same id, as Steam writes it on a comment
# The author's own comments need no push. On Steam a display name is anyone's to take, so the
# author is known there by account; a Nexus name belongs to one account.
NEXUS_OWN_NAMES = {"fromthegods"}
NTFY = "https://ntfy.sh/"
TEXT_LIMIT = 300


def plain(text):
    """Page markup to one line of plain text."""
    text = re.sub(r"<br\s*/?>", " ", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_steam(feed):
    """The Workshop feed (already read from JSON) to a list of comments, newest first."""
    out = []
    blocks = re.split(r'(?=<div[^>]*class="commentthread_comment )', feed.get("comments_html") or "")
    for block in blocks:
        m = re.search(r'id="comment_(\d+)"', block)
        if not m:
            continue
        author = re.search(r"<bdi>(.*?)</bdi>", block, re.S)
        account = re.search(r'commentthread_author_link"[^>]*data-miniprofile="(\d+)"', block)
        when = re.search(r'data-timestamp="(\d+)"', block)
        text = re.search(r'class="commentthread_comment_text"[^>]*>(.*?)</div>', block, re.S)
        out.append({
            "id": m.group(1),
            "author": plain(author.group(1)) if author else "?",
            "date": when.group(1) if when else "",
            "text": plain(text.group(1)) if text else "",
            "own": bool(account) and account.group(1) == STEAM_OWNER_ACCOUNT,
        })
    return out


def read_nexus(path):
    """The handed-in Nexus comments, checked: a list of things with an id."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("the Nexus file must hold a list")
    out = []
    for item in data:
        if not isinstance(item, dict) or not str(item.get("id", "")).strip():
            raise ValueError("every Nexus comment needs an id")
        out.append({
            "id": re.sub(r"\D", "", str(item["id"])) or str(item["id"]).strip(),
            "author": plain(str(item.get("author", "?"))) or "?",
            "date": str(item.get("date", "")),
            "text": plain(str(item.get("text", ""))),
            "own": plain(str(item.get("author", ""))).lower() in NEXUS_OWN_NAMES,
        })
    return out


def fetch_steam(opener=urllib.request.urlopen):
    req = urllib.request.Request(STEAM_FEED, headers={"User-Agent": "kcd2-inventory-columns comment watch"})
    with opener(req, timeout=30) as r:
        feed = json.loads(r.read().decode("utf-8", "replace"))
    if not feed.get("success"):
        raise ValueError("Steam did not give the comment feed")
    comments = parse_steam(feed)
    if not comments and int(feed.get("total_count") or 0) > 0:
        # the page changed shape: better a failed run than "nothing new" for ever
        raise ValueError("Steam's comments could not be read from the feed")
    return comments


def load_state(path):
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(state, dict) or not all(isinstance(v, list) for v in state.values()):
        raise ValueError("state.json is not a list of seen comments")
    return state


def save_state(path, state):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def read_topic(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            topic = f.read().strip()
    except (FileNotFoundError, ValueError):       # ValueError: not saved as UTF-8
        return None
    return topic if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", topic) else None


def push(topic, site, comment, opener=urllib.request.urlopen):
    """One push for one comment. Raises when ntfy does not take it."""
    name, link = PAGES[site]
    text = comment["text"] or "(no text)"
    if len(text) > TEXT_LIMIT:
        text = text[:TEXT_LIMIT - 1].rstrip() + "…"
    body = f"{comment['author']}: {text}"
    req = urllib.request.Request(NTFY + topic, data=body.encode("utf-8"), method="POST", headers={
        # header values must be plain ASCII, so the page name carries the title and the body the rest
        "Title": "New comment on Inventory Columns - " + name,
        "Click": link,
        "Tags": "speech_balloon",
    })
    with opener(req, timeout=30) as r:
        if getattr(r, "status", 200) >= 300:
            raise ValueError("ntfy answered " + str(r.status))


def check(site, comments, state, topic, dry_run=False, sender=push, say=print, keep=None):
    """Compare one page's comments with the list of seen ones. Returns (new, sent, failed).

    keep, when given, is called after each accepted push to write the list down, so a run that
    stops half way does not send the same comment twice."""
    name = PAGES[site][0]
    first_time = site not in state
    seen = set(state.get(site, []))
    fresh = [c for c in comments if c["id"] not in seen]
    if first_time:
        if not dry_run:
            state[site] = sorted(seen | {c["id"] for c in comments})
        say(f"{name}: first look, {len(comments)} comments noted, nothing sent")
        return 0, 0, 0
    new = sent = failed = 0
    for c in reversed(fresh):                      # oldest first, so pushes arrive in order
        if c.get("own"):
            seen.add(c["id"])
            continue
        new += 1
        say(f"{name}: new comment by {c['author']}: {c['text'][:120]}")
        if dry_run:
            continue
        if not topic:
            continue
        try:
            sender(topic, site, c)
        except (OSError, ValueError) as e:
            failed += 1
            say(f"{name}: the push for it failed ({type(e).__name__}); it will be tried again next run")
            continue
        sent += 1
        seen.add(c["id"])
        state[site] = sorted(seen)
        if keep:
            keep()
    if not dry_run:
        state[site] = sorted(seen)
    if not new:
        say(f"{name}: nothing new ({len(comments)} comments)")
    return new, sent, failed


def main(argv=None, steam=fetch_steam, sender=push, say=print):
    home = os.path.join(os.path.expanduser("~"), ".config", "kcd2-mod-watch")
    ap = argparse.ArgumentParser(description="Push new comments on the mod's pages to the author's phone.")
    ap.add_argument("--dir", default=home, help="where state.json and ntfy-topic are kept")
    ap.add_argument("--nexus-json", help="a file with the Nexus comments, read from the page in a real browser")
    ap.add_argument("--no-steam", action="store_true", help="leave Steam out of this run")
    ap.add_argument("--dry-run", action="store_true", help="say what is new; send nothing, remember nothing")
    args = ap.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):       # a comment may hold what the console cannot show
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    state_path = os.path.join(args.dir, "state.json")
    try:
        state = load_state(state_path)
    except (OSError, ValueError):
        say("The list of seen comments (state.json in " + args.dir + ") could not be read. "
            "Nothing was checked and the file was left as it is.")
        return 1
    topic = read_topic(os.path.join(args.dir, "ntfy-topic"))
    trouble = False
    new = sent = failed = 0

    pages = []
    if not args.no_steam:
        try:
            pages.append(("steam", steam()))
        except (OSError, ValueError) as e:
            trouble = True
            say(f"Steam Workshop: could not be read ({type(e).__name__})")
    if args.nexus_json:
        try:
            pages.append(("nexus", read_nexus(args.nexus_json)))
        except (OSError, ValueError) as e:
            trouble = True
            say(f"Nexus Mods: the comments file could not be used ({e})")
    else:
        say("Nexus Mods: left out (no --nexus-json)")

    for site, comments in pages:
        n, s, f = check(site, comments, state, topic, args.dry_run, sender, say,
                        keep=lambda: save_state(state_path, state))
        new, sent, failed = new + n, sent + s, failed + f
    if not args.dry_run:
        save_state(state_path, state)

    if failed or trouble:
        return 1
    if new and not topic and not args.dry_run:
        say("New comments, and no ntfy topic to send them to: put the topic name in the file "
            "ntfy-topic in " + args.dir)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
