"""Build the Inventory Columns mod for Kingdom Come: Deliverance II.

Steps: stage the edited scripts (with our own code from src/ours/ and the generated stats table
spliced in), import them into a copy of the game's own screen file with FFDec, check the result,
pack it as a mod.

Run:  python -I build.py            (build only)
      python -I build.py --install  (build, then copy into Documents\\kingdomcome_mods)
      python -I build.py --engine-tweaks  (build the add-on for players who run Engine Tweaks too)
"""
import filecmp
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
JAR = os.path.join(ROOT, "tools", "ffdec", "ffdec.jar")
MOD_ID = "inventory_columns"
VERSION = "0.14.0"
# The game version the screen files were taken from. The manifest tells the game to load the mod
# only on this version (and its hotfix letters), so after a game update the mod is switched off
# instead of putting stale screens over new ones. Change it only after rebuilding from new files.
GAME_VERSION = "1.5.6"
# where the script holds the mod's version; replaced with VERSION when the mod is packed
VERSION_MARK = "@VERSION@"
# screen name -> source folder under src/ (ApseInventoryList: player inventory and traders;
# ItemTransfer: chests and looting)
SCREENS = {"ApseInventoryList": "list", "ItemTransfer": "transfer", "ApseCharacter": "character"}
# screens whose build also takes the shared row, data and sort classes
SHARED = ("list", "transfer")
# The second build, `--engine-tweaks`: an add-on for players who run the Engine Tweaks mod (Nexus
# mod 3975) too. It is a second small mod that holds only the two screen files both mods replace,
# made on top of Engine Tweaks' files in place of the game's, and it is installed beside both.
# Their base files are in vanilla/et/ (ui/ and as/, laid out like vanilla/), and the three scripts
# both mods change are in src/et/, rebuilt from patches/et/ like the rest of src/. See docs/NOTES.md.
ET_FLAG = "--engine-tweaks"
ET_SCREENS = ("ApseInventoryList", "ItemTransfer")
# For a file in two mods the game uses the one it opened last. kcd.log: the Steam Workshop mods
# are opened first, then the Mods folder, "in alphabetical order" unless there is a
# Mods/mod_order.txt. So this name is made to sort after both "engine_tweaks" and MOD_ID, and the
# add-on's screens are the ones shown.
ET_MOD_ID = MOD_ID + "_et"
ET_BEATS = ("engine_tweaks", MOD_ID)
# other files shipped as they are: source under src/ -> path inside the pak
EXTRA_FILES = {
    # the game's own element definition with key events switched on, one function and one event added
    "uielements/ApseInventoryList.xml": "Libs/UI/UIElements/ApseInventoryList.xml",
    "uielements/ApseCharacter.xml": "Libs/UI/UIElements/ApseCharacter.xml",
    # the chest and loot screen's definition with one function added (the player's choice of columns)
    "uielements/ItemTransfer.xml": "Libs/UI/UIElements/ItemTransfer.xml",
    # answers the screen's request for the player's strength and agility:
    # Loaded by the game as the mod's init script ("Loading lua init script for mod <modid>"),
    # which runs after the UI exists. The file name must be the modid. Do NOT put it in
    # Scripts/Startup: registering a UI element listener that early crashes the game at launch.
    "lua/inventory_columns.lua": f"Scripts/mods/{MOD_ID}.lua",
}
# What the script's kept settings hold. The game's call that writes a table to a file, and the
# one that reads it back, want a file like this beside the table. It is written into the main
# mod's pak from here, byte for byte as it was tried in the game. The script names the path
# (STORE_SHAPE), and the names in it are the ones the script saves.
SETTINGS_SHAPE_PATH = f"Scripts/mods/{MOD_ID}_settings.xml"
SETTINGS_SHAPE = ('<Definition root="Settings">\n'
                  '\t<Property name="columns" type="int"/>\n'
                  '\t<Property name="buttons" type="int"/>\n'
                  '</Definition>\n')
MANIFEST_SHAPE = """<?xml version="1.0" encoding="utf-8"?>
<kcd_mod>
  <info>
    <name>{name}</name>
    <modid>{modid}</modid>
    <description>{description}</description>
    <author>FromTheGods</author>
    <version>{version}</version>
    <created_on>{created}</created_on>
    <modifies_level>false</modifies_level>
  </info>
  <supports>
    <kcd_version>{game}*</kcd_version>
  </supports>
</kcd_mod>
"""
MANIFEST = MANIFEST_SHAPE.format(
    name="Inventory Columns", modid=MOD_ID, version=VERSION, created="2026-12-05", game=GAME_VERSION,
    description="Adds sortable charisma, conspicuousness, visibility, noise, stab, slash and blunt columns "
                "to the inventory list, and auto equip buttons.")
# the add-on carries the main mod's version: its screens call the script and definitions of that version
ET_MANIFEST = MANIFEST_SHAPE.format(
    name="Inventory Columns for Engine Tweaks", modid=ET_MOD_ID, version=VERSION, created="2026-12-24",
    game=GAME_VERSION,
    description=f"Add-on. The Inventory Columns screens made on top of the Engine Tweaks screens. Needs "
                f"Inventory Columns {VERSION} and Engine Tweaks.")


def load_tool(name):
    """Load tools/scripts/<name>.py as a module (python -I has no script folder on its path)."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "tools", "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


splicer = load_tool("splice")


def run(args):
    p = subprocess.run(["java", "-jar", JAR, "-cli"] + args, capture_output=True, text=True, errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    bad = [line for line in out.splitlines() if any(w in line for w in ("SEVERE", "Exception", "rror"))]
    if p.returncode != 0 or bad:
        print("\n".join(out.splitlines()[-40:]))
        sys.exit(f"ffdec failed (exit {p.returncode}, {len(bad)} error lines)")
    return out


def read_ours(path):
    with open(os.path.join(ROOT, "src", splicer.OURS_DIR, *path.split("/")), encoding="utf-8", newline="") as f:
        return f.read()


def ours_files():
    """Every file under src/ours, as "/" paths relative to it."""
    top = os.path.join(ROOT, "src", splicer.OURS_DIR)
    return {os.path.relpath(os.path.join(d, n), top).replace(os.sep, "/")
            for d, _dirs, names in os.walk(top) for n in names}


def base_dir(name, et):
    """The folder a screen's base files come from: the game's, or Engine Tweaks' for its two."""
    return os.path.join(ROOT, "vanilla", "et") if et and name in ET_SCREENS else os.path.join(ROOT, "vanilla")


def stage(src_name, stage_dir, used, et=False):
    """Copy a screen's scripts to stage_dir, ready for FFDec. Returns the scripts staged.

    Our own code is put in where the patched game scripts hold a marker line: the files under
    src/ours/ (tools/scripts/splice.py), then the generated stats table at the XS_DATA line,
    which one of those files carries. `used` collects the src/ours files that went in.
    """
    if os.path.exists(stage_dir):
        shutil.rmtree(stage_dir)
    if src_name in SHARED:
        # the row, data and sort classes are the same in both list screens
        shutil.copytree(os.path.join(ROOT, "src", "shared", "scripts"), os.path.join(stage_dir, "scripts"))
    shutil.copytree(os.path.join(ROOT, "src", src_name, "scripts"), os.path.join(stage_dir, "scripts"),
                    dirs_exist_ok=True)
    if et:
        # the scripts both mods change: Engine Tweaks' own with our lines in them
        for part in (("shared",) if src_name in SHARED else ()) + (src_name,):
            over = os.path.join(ROOT, "src", "et", part, "scripts")
            if os.path.isdir(over):
                shutil.copytree(over, os.path.join(stage_dir, "scripts"), dirs_exist_ok=True)
    staged = [os.path.join(d, n) for d, _dirs, names in os.walk(os.path.join(stage_dir, "scripts")) for n in names]
    for path in staged:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        spliced, files = splicer.splice(text, read_ours)
        if files:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(spliced)
            used.update(files)
    if src_name in SHARED:
        with open(os.path.join(ROOT, "src", "generated", "XsData.snippet"), encoding="utf-8") as f:
            snippet = f.read()
        # every table the mod reads; a snippet from an older gen_stats.py lacks the newer ones
        for table in ("XS_DATA", "XS_ARCH", "XS_IMP", "XS_PART"):
            assert f"static var {table} =" in snippet, (
                f"src/generated/XsData.snippet has no {table}: run tools/scripts/gen_stats.py again")
        item = os.path.join(stage_dir, "scripts", "__Packages", "InventoryItem.as")
        with open(item, encoding="utf-8") as f:
            text = f.read()
        assert text.count("/*XS_DATA*/") == 1, "marker missing in InventoryItem.as"
        with open(item, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace("/*XS_DATA*/", snippet.rstrip("\n")))
    for path in staged:
        with open(path, encoding="utf-8", newline="") as f:
            assert "/*XS_" not in f.read(), f"a marker was left in {path}"
    return [os.path.relpath(path, os.path.join(stage_dir, "scripts")) for path in staged]


def same_code(a, b):
    """True if two decompiled scripts hold the same code.

    The decompiler guesses a class's `var Name;` member list from how other scripts use the class,
    so that list can gain or lose a line when a different script changes. Those lines compile to
    nothing; everything else must match exactly.
    """
    if filecmp.cmp(a, b, shallow=False):
        return True

    def code(path):
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
        return [ln for ln in lines if not re.fullmatch(r"\s+var \w+;", ln)]

    return code(a) == code(b)


def build_screen(name, src_name, work, used, et=False):
    stage_dir = os.path.join(work, "stage", src_name)
    changed = stage(src_name, stage_dir, used, et and name in ET_SCREENS)
    vanilla = os.path.join(base_dir(name, et), "ui", name + ".gfx")
    assert os.path.isfile(vanilla), f"base file missing: {vanilla}"
    swf_in = os.path.join(work, name + ".swf")
    gfx_out = os.path.join(work, name + ".gfx")
    shutil.copyfile(vanilla, swf_in)
    run(["-importScript", swf_in, gfx_out, os.path.join(stage_dir, "scripts")])
    assert open(gfx_out, "rb").read(3) == b"CFX", "output is not a compressed GFX file"
    # check: decompile the result; untouched scripts must match the vanilla export exactly
    check = os.path.join(work, "check", name)
    if os.path.exists(check):
        shutil.rmtree(check)
    run(["-format", "script:as", "-export", "script", check, gfx_out])
    vdir = os.path.join(base_dir(name, et), "as", name, "scripts")
    cdir = os.path.join(check, "scripts")
    drift = []
    for d, _dirs, names in os.walk(vdir):
        for n in names:
            rel = os.path.relpath(os.path.join(d, n), vdir)
            if rel in changed:
                continue
            other = os.path.join(cdir, rel)
            if not os.path.exists(other) or not same_code(os.path.join(d, n), other):
                drift.append(rel)
    assert not drift, f"scripts I did not touch changed: {drift}"
    for rel in changed:
        assert os.path.exists(os.path.join(cdir, rel)), f"edited script missing after import: {rel}"
    print(f"{name}: {len(changed)} scripts replaced, all other scripts unchanged, "
          f"{os.path.getsize(vanilla)} -> {os.path.getsize(gfx_out)} bytes")
    return gfx_out


def pack(mod, built, et=False):
    """Write the mod folder `mod` from the built screen files ({screen name: path}). Returns the pak.

    The main mod gets everything: the screens, the definitions, the script and its text. The
    Engine Tweaks add-on gets its two screens and nothing else, so the rest is in the game once,
    from the main mod.
    """
    mod_id = ET_MOD_ID if et else MOD_ID
    assert set(built) == set(ET_SCREENS if et else SCREENS), f"wrong screens for this build: {sorted(built)}"
    if os.path.exists(mod):
        shutil.rmtree(mod)
    os.makedirs(os.path.join(mod, "Data"))
    with open(os.path.join(mod, "mod.manifest"), "w", encoding="utf-8", newline="\n") as f:
        f.write(ET_MANIFEST if et else MANIFEST)
    pak = os.path.join(mod, "Data", mod_id + ".pak")
    with zipfile.ZipFile(pak, "w", zipfile.ZIP_STORED) as z:
        for name, path in built.items():
            z.write(path, f"Libs/UI/{name}.gfx")
        for src, dest in ({} if et else EXTRA_FILES).items():
            path = os.path.join(ROOT, "src", *src.split("/"))
            if src.endswith(".lua"):
                # the script writes its version to the log when it loads: put the number in
                with open(path, encoding="utf-8", newline="") as f:
                    text = f.read()
                assert text.count(VERSION_MARK) == 1, f"{src}: expected exactly one {VERSION_MARK}"
                z.writestr(dest, text.replace(VERSION_MARK, VERSION))
            else:
                z.write(path, dest)
        if not et:
            z.writestr(SETTINGS_SHAPE_PATH, SETTINGS_SHAPE)
    if not et:
        # the mod's own text (hover text for the auto equip controls). The game falls back to the
        # English pak for players on another language. File name must be <anything>_<modid>.xml.
        os.makedirs(os.path.join(mod, "Localization"))
        with zipfile.ZipFile(os.path.join(mod, "Localization", "English_xml.pak"), "w", zipfile.ZIP_STORED) as z:
            z.write(os.path.join(ROOT, "src", "localization", f"text__{MOD_ID}.xml"), f"text__{MOD_ID}.xml")
    return pak


def main():
    et = ET_FLAG in sys.argv
    mod_id = ET_MOD_ID if et else MOD_ID
    assert all(ET_MOD_ID > other for other in ET_BEATS), f"{ET_MOD_ID} has to sort after {ET_BEATS}"
    work = os.path.join(ROOT, "build", "work-et" if et else "work")
    os.makedirs(work, exist_ok=True)
    used = set()
    built = {name: build_screen(name, src, work, used, et)
             for name, src in SCREENS.items() if not et or name in ET_SCREENS}
    if not et:
        # the add-on builds two of the three screens, so only the main build can say this
        unused = ours_files() - used
        assert not unused, f"files under src/ours that no marker line asks for: {sorted(unused)}"
    print(f"our own code: {len(used)} files from src/ours spliced in")
    mod = os.path.join(ROOT, "build", "mod-et" if et else "mod", mod_id)
    pak = pack(mod, built, et)
    print("packed:", pak, os.path.getsize(pak), "bytes")
    if "--dist" in sys.argv:
        dist = os.path.join(ROOT, "dist")
        os.makedirs(dist, exist_ok=True)
        zpath = os.path.join(dist, f"InventoryColumns-{VERSION}{'-for-EngineTweaks' if et else ''}.zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(os.path.join(ROOT, "dist-src", "README-EngineTweaks.txt" if et else "README.txt"), "README.txt")
            for d, _dirs, names in os.walk(mod):
                for n in names:
                    full = os.path.join(d, n)
                    z.write(full, os.path.join(mod_id, os.path.relpath(full, mod)))
        print("zip for sharing:", zpath, os.path.getsize(zpath), "bytes")
    if "--install" in sys.argv:
        dest = os.path.join(os.path.expanduser("~"), "Documents", "kingdomcome_mods", mod_id)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        shutil.copytree(mod, dest)
        print("installed to:", dest)


if __name__ == "__main__":
    main()
