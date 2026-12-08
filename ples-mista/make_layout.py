#!/usr/bin/env python3
"""Builds layout.json: the map of the Společenský sál (Kongresové centrum Praha).

    python3 make_layout.py        # writes layout.json next to this file

Positions were measured on photos of the venue's printed plans (Ples 2027 sheets).
The printed plans are landscape with the bar on the left; the app shows them turned
a quarter clockwise (bar at the top, podium at the bottom), which suits phones.

To change which tables the class can book, edit L below and run this again.
To change one detail by hand, editing layout.json directly works too (see HANDOVER.md).
"""

import json
import math
import os

# Tables the class may book (the brown "L" tables on the plans).
L = {
    "ground": [*range(85, 93), *range(99, 111)],          # 20 tables, 80 seats
    "balcony": [*range(114, 122), *range(155, 163)],      # 16 tables, 64 seats
}
# The two balcony rows along the lower side look side by side on the plan but are on
# different floors: they are never neighbours, and the map draws a line between them.
BALCONY_LEVELS = {**{n: 1 for n in range(113, 125)}, **{n: 2 for n in range(151, 168)}}
SEATS = 4  # chairs per table: two on each long side

# Other classes, only for colouring their tables (as coloured on the plans).
GROUPS_GROUND = {
    "G": [*range(3, 9), *range(21, 29)], "M": [*range(9, 15), *range(29, 37)],
    "A": [*range(37, 53)], "D": [*range(53, 77)], "F": [*range(77, 85), *range(93, 99)],
}
GROUPS_BALCONY = {
    "F": [113, 149, 150, 151, 152, 153, 154, 195, 196, 203, 204, 213, 214, 224, 225, 226],
    "D": [146, 147, 148, 192, 193, 194, 200, 201, 202, 209, 210, 211, 212, 220, 221, 222, 223],
    "A": [144, 145, 190, 191, 198, 199, 205, 206, 207, 208, 215, 216, 217, 218, 219],
    "M": [143, 189, 197, *range(137, 143), *range(180, 189)],
    "G": [*range(131, 137), *range(172, 180)],
    "U": [*range(125, 131), *range(168, 172), 227, 228],  # teachers / association
}


def rotate_to_portrait(points, width, x0):
    """Plan photo coordinates (landscape) -> app coordinates (portrait)."""
    return [(round(width - y, 1), round(x - x0, 1)) for x, y in points]


def pts(points):
    return " ".join(f"{x},{y}" for x, y in points)


def line_of(center, angle, step, numbers):
    """Tables in a row along `angle` (degrees), `step` apart, centred on `center`."""
    a = math.radians(angle)
    k0 = (len(numbers) - 1) / 2
    return [(n, center[0] + (k - k0) * step * math.cos(a), center[1] + (k - k0) * step * math.sin(a), angle)
            for k, n in enumerate(numbers)]


def ground_tables():
    out = []
    # The block in the middle: 9 rows (one per class) of 4 long tables, each made of 2 tables.
    for r in range(9):
        y = 197 + 40.6 * r
        base = 21 + 8 * r
        for c, x in enumerate((272, 352, 433, 516)):
            hi, lo = base + 7 - 2 * c, base + 6 - 2 * c
            out += [(hi, x - 14, y, 0), (lo, x + 14, y, 0)]
    # Along the lower wall (left on the phone): long tables of 3, angled.
    out += line_of((292.8, 674.8), -60, 28, [93, 94, 95])
    out += line_of((342.0, 664.5), -62, 28, [96, 97, 98])
    out += line_of((397.8, 652.4), -60, 28, [99, 100, 101])
    out += line_of((460.9, 645.0), -60, 28, [102, 103, 104])
    out += [(106, 683.4, 612.6, 20), (105, 712.0, 622.9, 20), (108, 753.1, 595.4, 21), (107, 779.4, 605.7, 21),
            (110, 820.6, 580.6, 22), (109, 845.7, 590.9, 22), (112, 880.0, 562.3, 22), (111, 905.1, 572.6, 22)]
    # Along the upper wall (right on the phone).
    out += line_of((282, 72), 52, 28, [18, 19, 20])
    out += line_of((342, 75), 52, 28, [15, 16, 17])
    out += line_of((400, 80), 52, 28, [12, 13, 14])
    out += line_of((462, 88), 52, 28, [9, 10, 11])
    for center, (hi, lo) in (((672, 95), (8, 7)), ((735, 103), (6, 5)), ((797, 110), (4, 3)), ((865, 118), (2, 1))):
        out += line_of(center, -24, 28, [hi, lo])
    return out


def balcony_tables():
    rows = {
        # inner and outer rows along the lower side (left on the phone): tables across the row
        "across": [
            [(113, 428.6, 581.4), (114, 471.4, 580), (115, 514.3, 580), (116, 562.9, 578.6), (117, 605.7, 577.1),
             (118, 651.5, 577.1), (119, 695.7, 575.7), (120, 740, 572.9), (121, 780, 567.1), (122, 820, 561.4),
             (123, 857.1, 557.1), (124, 897.1, 552.9)],
            [(151, 292.9, 681.4), (152, 335.7, 677.1), (153, 381.4, 668.6), (154, 427.1, 661.4), (155, 472.9, 652.9),
             (156, 520, 645.7), (157, 567.1, 640), (158, 612.9, 634.3), (159, 658.6, 627.1), (160, 701.4, 621.4),
             (161, 751.4, 615.7), (162, 794.3, 608.6), (163, 838.6, 600), (164, 882.9, 595.7), (165, 925.7, 588.6),
             (166, 967.1, 582.9), (167, 1011.4, 577.1)],
            # inner and outer rows along the upper side (right on the phone)
            [(142, 442.7, 152.5), (141, 485.5, 152.5), (140, 525.7, 152.5), (139, 568.6, 152.5), (138, 611.4, 152.5),
             (137, 659.6, 152.5), (136, 705.2, 155.2), (135, 748, 157.9), (134, 788.2, 160.5), (133, 825.7, 173.9),
             (132, 865.9, 179.3), (131, 908.8, 187.3)],
            [(188, 319.5, 61.4), (187, 357, 64.1), (186, 397.1, 72.1), (185, 437.3, 80.2), (184, 477.5, 88.2),
             (183, 520.4, 96.3), (182, 565.9, 104.3), (181, 608.8, 109.6), (180, 654.3, 115), (179, 697.1, 117.7),
             (178, 742.7, 120.4), (177, 785.5, 125.7), (176, 825.7, 133.8), (175, 868.6, 141.8), (174, 911.4, 149.8),
             (173, 957, 160.5), (172, 999.8, 163.2)],
        ],
        # tiers at the back (top on the phone) and the far end: tables along the row
        "along": [
            [(143, 375, 205), (144, 370.7, 245.7), (145, 368.6, 286.4), (146, 368.6, 325), (147, 362.1, 389.3),
             (148, 364.3, 430), (149, 368.6, 472.9), (150, 375, 513.6)],
            [(189, 345, 205), (190, 338.6, 241.4), (191, 334.3, 282.1), (192, 327.9, 322.9), (193, 321.4, 385),
             (194, 323.6, 427.9), (195, 330, 468.6), (196, 332.1, 509.3)],
            [(197, 306.4, 200.7), (198, 302.1, 241.4), (199, 293.6, 282.1), (200, 287.1, 322.9), (201, 280.7, 382.9),
             (202, 282.9, 423.6), (203, 287.1, 466.4), (204, 289.3, 509.3)],
            [(205, 270, 155.7), (206, 261.4, 200.7), (207, 252.9, 241.4), (208, 246.4, 282.1), (209, 242.1, 325),
             (210, 240, 382.9), (211, 242.1, 425.7), (212, 242.1, 468.6), (213, 246.4, 511.4), (214, 252.9, 552.1)],
            [(215, 231.4, 115), (216, 227.1, 155.7), (217, 220.7, 200.7), (218, 214.3, 239.3), (219, 207.9, 280),
             (220, 201.4, 325), (221, 195, 385), (222, 197.1, 427.9), (223, 199.3, 470.7), (224, 203.6, 509.3),
             (225, 205.7, 550), (226, 212.1, 588.6)],
            [(130, 990, 250), (129, 996, 290), (128, 1004, 330), (127, 1012, 390), (126, 1004, 434), (125, 998, 480)],
            [(171, 1044, 288), (170, 1050, 334), (169, 1054, 392), (168, 1050, 436)],
            [(228, 1098, 334), (227, 1102, 376)],
        ],
    }
    out = []
    for kind, row_list in rows.items():
        for row in row_list:
            for i, (n, x, y) in enumerate(row):
                a, b = row[max(i - 1, 0)], row[min(i + 1, len(row) - 1)]
                direction = math.degrees(math.atan2(b[2] - a[2], b[1] - a[1]))
                if direction < -45:  # keep "along" angles near +90
                    direction += 180
                out.append((n, x, y, direction + 90 if kind == "across" else direction))
    return out


def make_floor(fid, name, width, x0, view_h, tables, groups, pick, near_dist, size, decor, focus, levels=None):
    group_of = {n: g for g, nums in groups.items() for n in nums}
    w, h = size
    items = []
    for n, x, y, angle in tables:
        (px, py), = rotate_to_portrait([(x, y)], width, x0)
        t = {"id": str(n), "x": px, "y": py, "w": w, "h": h, "rot": round(angle), "seats": SEATS,
             "pick": n in pick, "group": "L" if n in pick else group_of.get(n, "")}
        items.append(t)
    bookable = [t for t in items if t["pick"]]
    level = lambda t: (levels or {}).get(int(t["id"]), 0)
    for t in bookable:
        t["near"] = sorted((o["id"] for o in bookable
                            if o is not t and level(o) == level(t)
                            and math.dist((t["x"], t["y"]), (o["x"], o["y"])) <= near_dist), key=int)
    items.sort(key=lambda t: int(t["id"]))
    return {"id": fid, "name": name, "viewBox": f"0 0 {width} {view_h}", "chair": 5.5, "focus": focus,
            "decor": decor, "tables": items}


def ground():
    width, x0 = 790, 140
    p = lambda points: pts(rotate_to_portrait(points, width, x0))
    decor = [
        {"type": "area", "cls": "hall", "points": p([(195, 10), (640, 42), (1010, 72), (1155, 330), (1050, 578),
                                                      (700, 676), (185, 765)])},
        {"type": "area", "cls": "bar", "points": pts([(300, 60), (590, 60), (590, 86), (300, 86)]), "label": "BAR"},
        {"type": "area", "cls": "podium", "points": p([(712, 150), (915, 168), (948, 500), (762, 530)]),
         "label": "PÓDIUM"},
        {"type": "area", "cls": "stairs", "points": p([(437, 654), (643, 612), (647, 654), (442, 695)])},
        {"type": "area", "cls": "stairs", "points": p([(436, 50), (621, 62), (618, 100), (433, 88)])},
    ]
    for i, g in enumerate("GMAADDDFL"):
        (x, y), = rotate_to_portrait([(560, 197 + 40.6 * i)], width, x0)
        decor.append({"type": "label", "x": x, "y": y, "text": g, "group": g})
    for g, (x, y) in (("F", (330, 610)), ("L", (500, 600)), ("L", (770, 545)), ("M", (405, 125)), ("G", (760, 150))):
        (lx, ly), = rotate_to_portrait([(x, y)], width, x0)
        decor.append({"type": "label", "x": lx, "y": ly, "text": g, "group": g})
    return make_floor("prizemi", "Přízemí", width, x0, 1030, ground_tables(), GROUPS_GROUND, set(L["ground"]),
                      65, (11, 27), decor, [50, 85, 270, 360])


def balcony():
    width, x0 = 770, 130
    p = lambda points: pts(rotate_to_portrait(points, width, x0))
    decor = [
        {"type": "area", "cls": "hall", "points": p([(230, 8), (765, 60), (1080, 110), (1200, 365), (1095, 605),
                                                      (760, 660), (195, 750), (152, 330)])},
        {"type": "area", "cls": "void", "points": p([(403, 165), (975, 215), (985, 535), (385, 568)]),
         "label": "průhled do sálu"},
        {"type": "area", "cls": "stairs", "points": p([(395, 88), (430, 92), (428, 130), (393, 126)])},
        {"type": "area", "cls": "stairs", "points": p([(1000, 178), (1040, 182), (1038, 208), (998, 204)])},
        {"type": "area", "cls": "stairs", "points": p([(1003, 528), (1048, 524), (1050, 556), (1005, 560)])},
        {"type": "area", "cls": "stairs", "points": p([(380, 608), (420, 604), (422, 648), (382, 652)])},
        {"type": "label", "x": 405, "y": 1010, "text": "učitelé", "group": "U"},
    ]
    # dashed line between the two lower rows, which are on different floors
    split = rotate_to_portrait([(430, 621), (600, 607), (800, 586), (900, 574), (945, 568)], width, x0)
    (a, b), (c, d), (lx, ly) = rotate_to_portrait([(600, 607), (800, 586), (660, 601)], width, x0)
    decor.append({"type": "split", "points": pts(split), "label": "jiné patro", "x": lx, "y": ly,
                  "rot": round(math.degrees(math.atan2(d - b, c - a))) - 180})
    return make_floor("balkon", "Balkon", width, x0, 1090, balcony_tables(), GROUPS_BALCONY, set(L["balcony"]),
                      76, (10, 20), decor, [70, 280, 160, 420], BALCONY_LEVELS)


def main():
    layout = {"title": "Ples 2027 · místa L", "venue": "Společenský sál, Kongresové centrum Praha",
              "floors": [ground(), balcony()]}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layout.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(layout, f, ensure_ascii=False, indent=1)
        f.write("\n")
    for floor in layout["floors"]:
        mine = [t for t in floor["tables"] if t["pick"]]
        print(f"{floor['name']}: {len(floor['tables'])} tables, {len(mine)} bookable, {len(mine) * SEATS} seats")


if __name__ == "__main__":
    main()
