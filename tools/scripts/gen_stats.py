"""Build the item stats table for the screen scripts from the game's own item tables.

Reads vanilla/tables/item*.xml (local game data, trusted) and writes an ActionScript 2
snippet holding one compact string row per item:

    key|kind|charisma|conspicuousness|visibility|noise|stab|slash|blunt|weight|slot|strength|agility|archetype

key  = lower(UIName) + "~" + lower(IconId)   (how the list screen can identify an item)
kind = A armour, W melee weapon, M missile weapon, P ammunition
slot = for armour, the Id of its row in equipment_slot.xml (which body slot it takes);
       for weapons, "w" + the weapon class number
strength, agility = what the item needs from the wearer (StrReq, AgiReq)
archetype = for armour, its ArmorArchetypeId: which body subparts it covers, and on which layer

It also writes two small tables the outfit goals need (see README, "How the game adds up an outfit"):
    XS_ARCH  "archetype:subpart.layerorder,subpart.layerorder;..."  (armor_archetype2body_subpart.xml,
             with body_layer.xml's layer_order; only human subparts that have an importance)
    XS_IMP   "subpart:importance,..."  (body_subpart.xml, body parts 1 to 6 = the human body)
    XS_PART  "subpart:equipment part,..."  (body_subpart.xml's equipment_part_id: head, torso, arms,
             hands, legs, feet, neck, waist), for the subparts that count for defence: those in
             XS_IMP that some archetype covers on a layer under the decoration layers (layer order
             8 and 9). That leaves out the necklace and spur subparts. See docs/NOTES.md, "How the
             game adds up defence".
Empty field = the item has no such number.

The slot comes from a chain of tables: the item's Clothing name -> CharacterComponent.xml
(ArmorType and ArmorArchetypeId, set on that Clothing node or inherited from the nearest one
above it) -> the equipment_slot row that lists that ArmorType, or, for slots that list none
(coat, gloves, boots, hood, collar, ring, necklace), the row whose body layer type and equipment
part match the archetype's body subparts.

Run: python -I gen_stats.py <tables folder> <out snippet> [<out report>]
"""
import glob
import os
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict

ARMOR = ("Armor", "Hood", "Helmet")
SKIP_FILES = ("item__autotests.xml", "item__test.xml", "item__deprecated.xml")
CHUNK = 30000


def num(v, digits=3):
    if v is None or v == "":
        return ""
    f = round(float(v), digits)
    if f == int(f):
        return str(int(f))
    return repr(f)


class Slots:
    """Resolves a Clothing name to an equipment slot Id."""

    def __init__(self, tables):
        def rows(name):
            return list(ET.parse(os.path.join(tables, name)).getroot().iter())

        self.by_type, self.by_pair, self.names = {}, {}, {}
        for el in rows("equipment_slot.xml"):
            if el.tag != "EquipmentSlot":
                continue
            sid = int(el.attrib["Id"])
            self.names[sid] = el.attrib["Name"]
            types = el.attrib.get("ArmorTypes", "").split()
            for t in types:
                self.by_type[t] = sid
            if not types:
                self.by_pair[(el.attrib["BodyLayerTypeId"], el.attrib["EquipmentPartId"])] = sid
        layer_type = {el.attrib["body_layer_id"]: el.attrib["body_layer_type_id"]
                      for el in rows("body_layer.xml") if el.tag == "body_layer"}
        part = {el.attrib["body_subpart_id"]: el.attrib["equipment_part_id"]
                for el in rows("body_subpart.xml") if el.tag == "body_subpart"}
        layer_order = {el.attrib["body_layer_id"]: int(el.attrib["layer_order"])
                       for el in rows("body_layer.xml") if el.tag == "body_layer"}
        # human body subparts that count: body parts 1 to 6, importance above 0
        self.importance = OrderedDict()
        for el in rows("body_subpart.xml"):
            if el.tag == "body_subpart" and int(el.attrib["body_part_id"]) <= 6:
                imp = float(el.attrib["body_subpart_importance"])
                if imp > 0:
                    self.importance[el.attrib["body_subpart_id"]] = imp
        self.cover = OrderedDict()  # archetype id -> [(subpart id, layer order)]
        self.arch_pairs = {}
        for el in rows("armor_archetype2body_subpart.xml"):
            if el.tag != "armor_archetype2body_subpart":
                continue
            if el.attrib["body_subpart_id"] in self.importance:
                self.cover.setdefault(el.attrib["armor_archetype_id"], []).append(
                    (el.attrib["body_subpart_id"], layer_order[el.attrib["body_layer_id"]]))
            pair = (layer_type.get(el.attrib["body_layer_id"]), part.get(el.attrib["body_subpart_id"]))
            counts = self.arch_pairs.setdefault(el.attrib["armor_archetype_id"], {})
            counts[pair] = counts.get(pair, 0) + 1
        # the subparts that count for defence, and the equipment part each is in
        reach = {s for pairs in self.cover.values() for s, o in pairs if o < 8}
        self.part = OrderedDict((s, part[s]) for s in self.importance if s in reach)
        # Clothing name -> (ArmorType, ArmorArchetypeId), inherited down the tree
        self.clothing = {}
        stack = [(None, None)]
        for event, el in ET.iterparse(os.path.join(tables, "CharacterComponent.xml"), events=("start", "end")):
            if event == "start":
                t, a = stack[-1]
                if el.tag == "Clothing":
                    t = el.attrib.get("ArmorType", t)
                    a = el.attrib.get("ArmorArchetypeId", a)
                    name = el.attrib.get("Name")
                    if name:
                        self.clothing.setdefault(name.lower(), (t, a))
                stack.append((t, a))
            else:
                stack.pop()
                el.clear()

    def archetype(self, clothing):
        if not clothing:
            return ""
        a = self.clothing.get(clothing.lower(), (None, None))[1]
        return a if a in self.cover else ""

    def slot(self, clothing):
        if not clothing:
            return ""
        t, a = self.clothing.get(clothing.lower(), (None, None))
        if t in self.by_type:
            return str(self.by_type[t])
        if t == "Hood":
            # a hood's archetype covers more torso than neck, so the body-part match below
            # would call it a coat; the head_hood slot (decoration layer on the neck) is its own
            return "23"
        best, best_n = "", 0
        for pair, n in self.arch_pairs.get(a, {}).items():
            if pair in self.by_pair and n > best_n:
                best, best_n = str(self.by_pair[pair]), n
        return best


def row_for(el, slots):
    g = el.attrib.get
    if el.tag in ARMOR:
        return ["A", num(g("Charisma")), num(g("Conspicuousness")), num(g("Visibility")), num(g("Noise")),
                num(g("DefenseStab")), num(g("DefenseSlash")), num(g("DefenseSmash"))]
    if el.tag == "MeleeWeapon":
        attack = float(g("Attack") or 0)
        dmg = [num(attack * float(g(m) or 0), 1) if attack > 0 else "" for m in
               ("AttackModStab", "AttackModSlash", "AttackModSmash")]
        return ["W", num(g("Charisma")), num(g("Conspicuousness")), num(g("Visibility")), ""] + dmg
    if el.tag == "MissileWeapon":
        return ["M", num(g("Charisma")), num(g("Conspicuousness")), num(g("Visibility")), "", "", "", ""]
    if el.tag == "Ammo":
        return ["P", num(g("Charisma")), "", "", "",
                num(g("AttackStab")), num(g("AttackSlash")), num(g("AttackSmash"))]
    return None


def main():
    tables, out = sys.argv[1], sys.argv[2]
    report = sys.argv[3] if len(sys.argv) > 3 else None
    slots = Slots(tables)
    slot_count = {}
    rows = OrderedDict()  # key -> list of row strings (unique)
    files = sorted(glob.glob(os.path.join(tables, "item*.xml")),
                   key=lambda p: (os.path.basename(p) != "item.xml", os.path.basename(p)))
    total = 0
    for path in files:
        if os.path.basename(path) in SKIP_FILES:
            continue
        root = ET.parse(path).getroot()
        for classes in root:
            for el in classes:
                r = row_for(el, slots)
                # one vanilla row carries stray whitespace inside the attribute; the key never does
                ui = "".join((el.attrib.get("UIName") or "").split())
                icon = "".join((el.attrib.get("IconId") or "").split())
                if r is None or not ui or not icon:
                    continue
                total += 1
                key = ui.lower() + "~" + icon.lower()
                for ch in key:
                    assert ch not in '|;"\\' and " " <= ch < "\x7f", key
                arch = ""
                if r[0] == "A":
                    arch = slots.archetype(el.attrib.get("Clothing"))
                    slot = slots.slot(el.attrib.get("Clothing"))
                    label = slots.names.get(int(slot), "?") if slot else "(no slot found)"
                elif r[0] == "W":
                    slot = "w" + (el.attrib.get("Class") or "")
                    label = "weapon class " + (el.attrib.get("Class") or "?")
                else:
                    slot, label = "", "(missile or ammo)"
                slot_count[label] = slot_count.get(label, 0) + 1
                line = "|".join([key] + r + [num(el.attrib.get("Weight"), 2), slot,
                                             num(el.attrib.get("StrReq")), num(el.attrib.get("AgiReq")), arch])
                rows.setdefault(key, [])
                if line not in rows[key]:
                    rows[key].append(line)
    flat = [line for lines in rows.values() for line in lines]
    chunks, cur, size = [], [], 0
    for line in flat:
        if size + len(line) + 1 > CHUNK and cur:
            chunks.append(";".join(cur))
            cur, size = [], 0
        cur.append(line)
        size += len(line) + 1
    if cur:
        chunks.append(";".join(cur))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("   // ---- generated by tools/scripts/gen_stats.py from the game's item tables; do not edit ----\n")
        f.write("   static var XS_DATA = [\n")
        f.write(",\n".join('      "' + c + '"' for c in chunks))
        f.write("\n   ];\n")
        f.write('   static var XS_ARCH = "' + ";".join(
            a + ":" + ",".join(f"{s}.{o}" for s, o in pairs) for a, pairs in slots.cover.items()) + '";\n')
        f.write('   static var XS_IMP = "' + ",".join(f"{s}:{num(i)}" for s, i in slots.importance.items()) + '";\n')
        f.write('   static var XS_PART = "' + ",".join(f"{s}:{p}" for s, p in slots.part.items()) + '";\n')
    dup = {k: v for k, v in rows.items() if len(v) > 1}
    summary = (f"item rows read: {total}\nunique keys: {len(rows)}\nrows written: {len(flat)}\n"
               f"keys with more than one stat set: {len(dup)}\nchunks: {len(chunks)}\n"
               f"snippet bytes: {os.path.getsize(out)}\n")
    summary += (f"archetypes with cover: {len(slots.cover)}, human subparts that count: {len(slots.importance)}, "
                f"importance total: {num(sum(slots.importance.values()))}, "
                f"subparts that count for defence: {len(slots.part)}\n")
    summary += "items per slot: " + ", ".join(f"{k} {v}" for k, v in sorted(slot_count.items())) + "\n"
    print(summary, end="")
    if report:
        with open(report, "w", encoding="utf-8", newline="\n") as f:
            f.write(summary + "\nkeys with more than one stat set (told apart by weight, else first wins):\n")
            for k, v in dup.items():
                f.write(k + "\n")
                for line in v:
                    f.write("    " + line.split("|", 1)[1] + "\n")


if __name__ == "__main__":
    main()
