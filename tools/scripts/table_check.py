"""Read-only: how well does (UIName, IconId) identify an item's stats in the vanilla tables?"""
import glob
import os
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

ARMOR = ("Armor", "Hood", "Helmet")
WEAPON = ("MeleeWeapon", "MissileWeapon", "Ammo")


def rows(folder):
    for path in sorted(glob.glob(os.path.join(folder, "item*.xml"))):
        root = ET.parse(path).getroot()
        for classes in root:
            for el in classes:
                yield os.path.basename(path), el


def stats(el):
    g = el.attrib.get
    if el.tag in ARMOR:
        return (el.tag, g("Charisma"), g("Conspicuousness"), g("Visibility"), g("Noise"),
                g("DefenseStab"), g("DefenseSlash"), g("DefenseSmash"))
    if el.tag == "MeleeWeapon":
        return (el.tag, g("Charisma"), g("Conspicuousness"), g("Visibility"), None,
                g("Attack"), g("AttackModStab"), g("AttackModSlash"), g("AttackModSmash"))
    if el.tag == "MissileWeapon":
        return (el.tag, g("Charisma"), g("Conspicuousness"), g("Visibility"), None, g("Power"))
    if el.tag == "Ammo":
        return (el.tag, g("Charisma"), None, None, None, g("AttackStab"), g("AttackSlash"), g("AttackSmash"))
    return None


if __name__ == "__main__":
    folder = sys.argv[1]
    by_key = defaultdict(set)
    by_icon = defaultdict(set)
    by_name = defaultdict(set)
    n = 0
    per_file = defaultdict(int)
    missing_icon = 0
    for fname, el in rows(folder):
        st = stats(el)
        if st is None:
            continue
        n += 1
        per_file[fname] += 1
        ui, icon = el.attrib.get("UIName"), el.attrib.get("IconId")
        if not icon:
            missing_icon += 1
        by_key[(ui, icon)].add(st)
        by_icon[icon].add(st)
        by_name[ui].add(st)
    print("stat-bearing rows:", n, dict(per_file))
    print("rows with no IconId:", missing_icon)
    for label, d in (("(UIName, IconId)", by_key), ("IconId only", by_icon), ("UIName only", by_name)):
        clash = {k: v for k, v in d.items() if len(v) > 1}
        print(f"{label}: {len(d)} keys, {len(clash)} keys with more than one stat set")
        for k, v in list(clash.items())[:6]:
            print("   ", k, "->", len(v), "variants")
            for s in list(v)[:3]:
                print("       ", s)
