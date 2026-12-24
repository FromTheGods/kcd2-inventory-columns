"""Tests for tools/scripts/comment_watch.py (a push when a mod page gets a new comment).

Nothing here goes on the network: the Steam feed, the Nexus file and the pushes are made up in
this file. The feed's shape is Steam's, the people and the words are not.

Run:  python -I -m unittest discover -s tests -v
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "tools", "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cw = load("comment_watch")

TOPIC = "made-up-topic-123"


def steam_block(cid, who, text, stamp="1798038597", account="387285495"):
    return f'''
    <div data-panel="{{&quot;type&quot;:&quot;PanelGroup&quot;}}" class="commentthread_comment responsive_body_text   " id="comment_{cid}" style="">
      <div class="commentthread_comment_content">
        <div class="commentthread_comment_author">
          <a class="hoverunderline commentthread_author_link" href="https://steamcommunity.com/profiles/1"  data-miniprofile="{account}">
            <bdi>{who}</bdi></a>
          <div class="commentthread_comment_timestamp" title="x" data-timestamp="{stamp}">23 Dec @ 7:09am&nbsp;</div>
        </div>
        <div class="commentthread_comment_text" id="comment_content_{cid}">
          {text} </div>
        <div class="comment_footer_ctn"></div>
      </div>
    </div>'''


def feed(*blocks):
    return {"success": True, "total_count": len(blocks), "comments_html": "".join(blocks)}


class Run:
    """One made-up run: a folder for the state, a Steam page, and a record of the pushes."""

    def __init__(self, case, topic=TOPIC):
        self.dir = tempfile.mkdtemp()
        case.addCleanup(shutil.rmtree, self.dir, True)
        if topic:
            with open(os.path.join(self.dir, "ntfy-topic"), "w", encoding="utf-8") as f:
                f.write(topic + "\n")
        self.pushes, self.lines, self.fail = [], [], False

    def sender(self, topic, site, comment):
        if self.fail:
            raise OSError("no network")
        self.pushes.append((topic, site, comment["id"], comment["author"], comment["text"]))

    def go(self, steam=None, nexus=None, *extra):
        self.lines.clear()
        argv = ["--dir", self.dir, *extra]
        if steam is None:
            argv.append("--no-steam")
        if nexus is not None:
            path = os.path.join(self.dir, "nexus.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(nexus, f)
            argv += ["--nexus-json", path]
        return cw.main(argv, steam=lambda: cw.parse_steam(steam), sender=self.sender, say=self.lines.append)

    def said(self):
        return "\n".join(self.lines)

    def state(self):
        with open(os.path.join(self.dir, "state.json"), encoding="utf-8") as f:
            return json.load(f)


class ReadingThePages(unittest.TestCase):
    def test_the_steam_feed_gives_id_author_time_and_text(self):
        got = cw.parse_steam(feed(steam_block("22", "Second &amp; Co", "works<br>great &quot;really&quot;"),
                                  steam_block("11", "First", "thanks", "1797000000")))
        self.assertEqual(got, [
            {"id": "22", "author": "Second & Co", "date": "1798038597", "text": 'works great "really"', "own": False},
            {"id": "11", "author": "First", "date": "1797000000", "text": "thanks", "own": False},
        ])
        self.assertEqual(cw.parse_steam({"success": True, "comments_html": ""}), [])

    def test_a_steam_answer_that_is_not_the_feed_is_an_error(self):
        class Answer:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"success": false}'
        with self.assertRaises(ValueError):
            cw.fetch_steam(opener=lambda req, timeout: Answer())

    def test_the_nexus_file_is_checked(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, "n.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump([{"id": "comment-182160486", "author": " someone ", "date": "20 Dec", "text": "a\n  b"}], f)
        self.assertEqual(cw.read_nexus(path), [{"id": "182160486", "author": "someone", "date": "20 Dec", "text": "a b", "own": False}])
        for bad in ({"id": "1"}, [{"author": "no id"}], ["text"]):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(bad, f)
            with self.assertRaises(ValueError):
                cw.read_nexus(path)


class WhatGetsSent(unittest.TestCase):
    def test_the_first_look_sends_nothing_and_notes_what_is_there(self):
        run = Run(self)
        self.assertEqual(run.go(feed(steam_block("2", "B", "two"), steam_block("1", "A", "one"))), 0)
        self.assertEqual(run.pushes, [])
        self.assertEqual(run.state()["steam"], ["1", "2"])
        self.assertIn("first look, 2 comments noted", run.said())

    def test_a_new_comment_is_pushed_once(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")))
        page = feed(steam_block("3", "C", "three"), steam_block("2", "B", "two"), steam_block("1", "A", "one"))
        self.assertEqual(run.go(page), 0)
        self.assertEqual([(p[2], p[3], p[4]) for p in run.pushes], [("2", "B", "two"), ("3", "C", "three")])  # oldest first
        self.assertEqual(run.go(page), 0)
        self.assertEqual(len(run.pushes), 2)
        self.assertIn("nothing new (3 comments)", run.said())

    def test_a_push_that_fails_is_sent_again_next_run(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")))
        page = feed(steam_block("2", "B", "two"), steam_block("1", "A", "one"))
        run.fail = True
        self.assertEqual(run.go(page), 1)
        self.assertEqual(run.state()["steam"], ["1"])
        self.assertIn("will be tried again", run.said())
        run.fail = False
        self.assertEqual(run.go(page), 0)
        self.assertEqual([p[2] for p in run.pushes], ["2"])

    def test_the_authors_own_comment_needs_no_push(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")))
        own = steam_block("2", "Any Name", "thanks!", account=cw.STEAM_OWNER_ACCOUNT)
        self.assertEqual(run.go(feed(own, steam_block("1", "A", "one"))), 0)
        self.assertEqual(run.pushes, [])
        self.assertEqual(run.state()["steam"], ["1", "2"])

    def test_someone_using_the_authors_name_on_steam_is_still_pushed(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")))
        self.assertEqual(run.go(feed(steam_block("2", "FromTheGods", "not him"), steam_block("1", "A", "one"))), 0)
        self.assertEqual([p[2] for p in run.pushes], ["2"])

    def test_the_authors_own_nexus_comment_needs_no_push(self):
        run = Run(self)
        run.go(None, [{"id": "7", "author": "N", "text": "old"}])
        self.assertEqual(run.go(None, [{"id": "8", "author": "FromTheGods", "text": "thanks"}, {"id": "7", "author": "N", "text": "old"}]), 0)
        self.assertEqual(run.pushes, [])

    def test_a_damaged_list_is_exit_1_and_is_left_alone(self):
        run = Run(self)
        path = os.path.join(run.dir, "state.json")
        for bad in ('{"steam": ["1"', '{"steam": "1"}', '[]'):
            with open(path, "w", encoding="utf-8") as f:
                f.write(bad)
            self.assertEqual(run.go(feed(steam_block("2", "B", "two"))), 1)
            self.assertIn("could not be read", run.said())
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), bad)
        self.assertEqual(run.pushes, [])

    def test_the_list_is_written_after_each_push(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")))
        seen_on_disk = []
        real = run.sender
        def sender(topic, site, comment):
            seen_on_disk.append(run.state()["steam"])
            real(topic, site, comment)
        run.sender = sender
        run.go(feed(steam_block("3", "C", "three"), steam_block("2", "B", "two"), steam_block("1", "A", "one")))
        self.assertEqual(seen_on_disk, [["1"], ["1", "2"]])

    def test_a_feed_with_comments_that_cannot_be_found_is_an_error(self):
        class Answer:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"success": true, "total_count": 3, "comments_html": "<div class=\\"new_shape\\">x</div>"}'
        with self.assertRaises(ValueError):
            cw.fetch_steam(opener=lambda req, timeout: Answer())

    def test_nexus_comments_come_from_the_file_and_each_page_has_its_own_list(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")), [{"id": "7", "author": "N", "text": "old"}])
        self.assertEqual(run.go(feed(steam_block("1", "A", "one")),
                                [{"id": "8", "author": "M", "text": "new one"}, {"id": "7", "author": "N", "text": "old"}]), 0)
        self.assertEqual(run.pushes, [(TOPIC, "nexus", "8", "M", "new one")])
        self.assertEqual(run.state(), {"nexus": ["7", "8"], "steam": ["1"]})

    def test_a_run_without_the_nexus_file_leaves_nexus_alone(self):
        run = Run(self)
        run.go(None, [{"id": "7", "author": "N", "text": "old"}])
        self.assertEqual(run.go(feed(steam_block("1", "A", "one"))), 0)
        self.assertIn("Nexus Mods: left out", run.said())
        self.assertEqual(run.state()["nexus"], ["7"])

    def test_no_topic_means_exit_3_and_the_comment_is_kept_for_later(self):
        run = Run(self, topic=None)
        run.go(feed(steam_block("1", "A", "one")))
        page = feed(steam_block("2", "B", "two"), steam_block("1", "A", "one"))
        self.assertEqual(run.go(page), 3)
        self.assertEqual(run.state()["steam"], ["1"])
        with open(os.path.join(run.dir, "ntfy-topic"), "w", encoding="utf-8") as f:
            f.write(TOPIC)
        self.assertEqual(run.go(page), 0)
        self.assertEqual([p[2] for p in run.pushes], ["2"])

    def test_a_dry_run_sends_nothing_and_remembers_nothing(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")))
        self.assertEqual(run.go(feed(steam_block("2", "B", "two"), steam_block("1", "A", "one")), None, "--dry-run"), 0)
        self.assertEqual(run.pushes, [])
        self.assertEqual(run.state()["steam"], ["1"])
        self.assertIn("new comment by B: two", run.said())

    def test_a_page_that_cannot_be_read_is_exit_1_and_changes_nothing(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")))
        def broken():
            raise OSError("offline")
        self.assertEqual(cw.main(["--dir", run.dir], steam=broken, sender=run.sender, say=run.lines.append), 1)
        self.assertEqual(run.state()["steam"], ["1"])

    def test_the_topic_is_never_printed(self):
        run = Run(self)
        run.go(feed(steam_block("1", "A", "one")))
        run.fail = True
        run.go(feed(steam_block("2", "B", "two"), steam_block("1", "A", "one")))
        self.assertNotIn(TOPIC, run.said())


class ThePush(unittest.TestCase):
    def test_what_goes_to_ntfy(self):
        sent = []

        class Answer:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def opener(req, timeout):
            sent.append(req)
            return Answer()

        cw.push(TOPIC, "nexus", {"id": "8", "author": "Ünï", "text": "x" * 500}, opener=opener)
        req = sent[0]
        self.assertEqual(req.full_url, "https://ntfy.sh/" + TOPIC)
        self.assertEqual(req.get_method(), "POST")
        body = req.data.decode("utf-8")
        self.assertTrue(body.startswith("Ünï: xxx"))
        self.assertLessEqual(len(body), len("Ünï: ") + cw.TEXT_LIMIT)
        self.assertTrue(body.endswith("…"))
        self.assertEqual(req.get_header("Title"), "New comment on Inventory Columns - Nexus Mods")
        self.assertIn("mods/4127", req.get_header("Click"))
        for value in req.headers.values():
            value.encode("ascii")           # a header that is not ASCII would fail on the way out

    def test_a_bad_topic_file_counts_as_no_topic(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, "ntfy-topic")
        self.assertIsNone(cw.read_topic(path))
        with open(path, "w", encoding="utf-8") as f:
            f.write("two words/and a slash")
        self.assertIsNone(cw.read_topic(path))
        with open(path, "w", encoding="utf-16") as f:
            f.write(TOPIC)
        self.assertIsNone(cw.read_topic(path))
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(TOPIC + "\n")
        self.assertEqual(cw.read_topic(path), TOPIC)


if __name__ == "__main__":
    unittest.main()
