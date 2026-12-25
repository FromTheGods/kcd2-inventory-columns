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


class Packing(unittest.TestCase):
    """What goes into the main mod and into the Engine Tweaks add-on (no FFDec needed)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = tmp.name
        self.built = {}
        for name in build.SCREENS:
            path = os.path.join(self.out, name + ".gfx")
            with open(path, "wb") as f:
                f.write(b"CFX " + name.encode())
            self.built[name] = path
        # the files the main mod ships beside its screens: made up here, since a checkout
        # without the game's files has no src/uielements
        self.addCleanup(setattr, build, "ROOT", build.ROOT)
        build.ROOT = os.path.join(self.out, "root")
        for src in list(build.EXTRA_FILES) + [f"localization/text__{build.MOD_ID}.xml"]:
            path = os.path.join(build.ROOT, "src", *src.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(f'version = "{build.VERSION_MARK}"\n' if src.endswith(".lua") else "made up\n")

    def packed(self, et):
        names = build.ET_SCREENS if et else build.SCREENS
        mod = os.path.join(self.out, "mod")
        pak = build.pack(mod, {n: self.built[n] for n in names}, et)
        with build.zipfile.ZipFile(pak) as z:
            inside = {n: z.read(n) for n in z.namelist()}
        files = sorted(os.path.relpath(os.path.join(d, n), mod).replace(os.sep, "/")
                       for d, _dirs, ns in os.walk(mod) for n in ns)
        with open(os.path.join(mod, "mod.manifest"), encoding="utf-8") as f:
            return inside, files, f.read()

    def test_the_add_on_holds_the_two_screens_and_nothing_else(self):
        inside, files, manifest = self.packed(True)
        self.assertEqual(inside, {"Libs/UI/ApseInventoryList.gfx": b"CFX ApseInventoryList",
                                  "Libs/UI/ItemTransfer.gfx": b"CFX ItemTransfer"})
        self.assertEqual(files, ["Data/inventory_columns_et.pak", "mod.manifest"])
        self.assertIn("<modid>inventory_columns_et</modid>", manifest)
        self.assertIn(f"<version>{build.VERSION}</version>", manifest)
        self.assertIn(f"<kcd_version>{build.GAME_VERSION}*</kcd_version>", manifest)

    def test_the_main_mod_is_whole_and_says_its_own_version(self):
        inside, files, manifest = self.packed(False)
        self.assertEqual({n for n in inside if n.endswith(".gfx")},
                         {f"Libs/UI/{name}.gfx" for name in build.SCREENS})
        self.assertEqual(set(inside) - {f"Libs/UI/{name}.gfx" for name in build.SCREENS},
                         set(build.EXTRA_FILES.values()) | {build.SETTINGS_SHAPE_PATH})
        # the shape of the script's kept settings, as the game was seen to take it
        self.assertEqual(inside["Scripts/mods/inventory_columns_settings.xml"],
                         b'<Definition root="Settings">\n\t<Property name="columns" type="int"/>\n'
                         b'\t<Property name="buttons" type="int"/>\n</Definition>\n')
        lua = inside["Scripts/mods/inventory_columns.lua"].decode("utf-8")
        self.assertNotIn(build.VERSION_MARK, lua)
        self.assertIn(f'"{build.VERSION}"', lua)
        self.assertEqual(files, ["Data/inventory_columns.pak", "Localization/English_xml.pak", "mod.manifest"])
        self.assertIn("<modid>inventory_columns</modid>", manifest)

    def test_a_build_handed_the_wrong_screens_is_refused(self):
        with self.assertRaises(AssertionError):
            build.pack(os.path.join(self.out, "mod"), self.built, True)
        with self.assertRaises(AssertionError):
            build.pack(os.path.join(self.out, "mod"), {n: self.built[n] for n in build.ET_SCREENS}, False)

    def test_the_add_on_is_opened_after_both_other_mods(self):
        # the game uses the mod opened last; in its Mods folder that went by folder name
        order = sorted(["engine_tweaks", build.MOD_ID, build.ET_MOD_ID])
        self.assertEqual(order[-1], build.ET_MOD_ID)
        self.assertEqual(set(build.ET_BEATS), {"engine_tweaks", build.MOD_ID})

    def test_the_add_on_has_its_own_readme(self):
        with open(os.path.join(ROOT, "dist-src", "README-EngineTweaks.txt"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn(build.ET_MOD_ID, text)
        self.assertIn(build.GAME_VERSION, text)

    def test_the_link_to_engine_tweaks_stays(self):
        # its author's one condition for building on its files
        link = "https://www.nexusmods.com/kingdomcomedeliverance2/mods/3975"
        with open(os.path.join(ROOT, "dist-src", "README-EngineTweaks.txt"), encoding="utf-8") as f:
            self.assertIn(link, f.read())
        with open(os.path.join(ROOT, "publish", "nexus-page.txt"), encoding="utf-8") as f:
            self.assertGreaterEqual(f.read().count(f"[url={link}]Engine Tweaks[/url]"), 2)


if __name__ == "__main__":
    unittest.main()
