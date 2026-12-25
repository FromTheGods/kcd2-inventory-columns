"""The build script's choice of files for its two builds (no game files or FFDec needed).

    python -I -m unittest discover -s tests
"""
import importlib.util
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_build():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("build_script", os.path.join(ROOT, "build.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


build = load_build()
TABLES = "".join(f"   static var {t} = {{}};\n" for t in ("XS_DATA", "XS_ARCH", "XS_IMP", "XS_PART"))


class EngineTweaksBuild(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.addCleanup(setattr, build, "ROOT", build.ROOT)
        build.ROOT = self.root
        os.makedirs(os.path.join(self.root, "src", "ours"))
        self.write("src/generated/XsData.snippet", TABLES)
        self.write("src/shared/scripts/__Packages/InventoryItem.as", "main item\n/*XS_DATA*/\n")
        self.write("src/shared/scripts/__Packages/ItemView.as", "main view\n")
        self.write("src/transfer/scripts/frame_1/DoAction.as", "main frame\n")
        self.write("src/et/shared/scripts/__Packages/InventoryItem.as", "other item\n/*XS_DATA*/\n")
        self.write("src/et/transfer/scripts/frame_1/DoAction.as", "other frame\n")

    def write(self, rel, text):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def staged(self, et):
        out = os.path.join(self.root, "stage")
        build.stage("transfer", out, set(), et)
        found = {}
        for rel in ("__Packages/InventoryItem.as", "__Packages/ItemView.as", "frame_1/DoAction.as"):
            with open(os.path.join(out, "scripts", *rel.split("/")), encoding="utf-8") as f:
                found[rel] = f.read().splitlines()[0]
        return found

    def test_the_main_build_never_takes_the_other_mods_scripts(self):
        self.assertEqual(self.staged(False), {"__Packages/InventoryItem.as": "main item",
                                              "__Packages/ItemView.as": "main view",
                                              "frame_1/DoAction.as": "main frame"})

    def test_the_other_build_takes_them_where_there_is_one_and_ours_elsewhere(self):
        self.assertEqual(self.staged(True), {"__Packages/InventoryItem.as": "other item",
                                             "__Packages/ItemView.as": "main view",
                                             "frame_1/DoAction.as": "other frame"})

    def test_the_item_table_goes_into_either(self):
        for et in (False, True):
            build.stage("transfer", os.path.join(self.root, "stage"), set(), et)
            with open(os.path.join(self.root, "stage", "scripts", "__Packages", "InventoryItem.as"),
                      encoding="utf-8") as f:
                self.assertIn("static var XS_PART", f.read())

    def test_only_the_two_screens_engine_tweaks_replaces_use_its_files(self):
        other = os.path.join(self.root, "vanilla", "et")
        game = os.path.join(self.root, "vanilla")
        self.assertEqual(set(build.ET_SCREENS), {"ApseInventoryList", "ItemTransfer"})
        for name in build.SCREENS:
            self.assertEqual(build.base_dir(name, False), game)
            self.assertEqual(build.base_dir(name, True), other if name in build.ET_SCREENS else game)


if __name__ == "__main__":
    unittest.main()
