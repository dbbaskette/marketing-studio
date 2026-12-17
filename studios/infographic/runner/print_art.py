"""Small, original vector illustrations for the local technical print layout.

All geometry comes from this module. Saved stories can choose only known subjects,
never provide drawing commands. Each illustration uses a 200 by 160 artboard.
"""

import math
import xml.etree.ElementTree as ET

from .checks import contrast
from .pictograms import PATHS


def palette(brand):
    colors = brand["colors"]
    paper, ink = colors["canvasPrimary"], colors["inkPrimary"]
    # A stored record can come back with its keys sorted. Keep illustration
    # colors consistent between the first preview and a later export.
    priority = ("accentAqua", "accentCoral", "accentGold", "accentBlue")
    accents = [
        colors[key]
        for key in (*priority, *sorted(colors))
        if key.startswith("accent") and key in colors and colors[key] not in (paper, ink)
    ]
    if not brand.get("color_policy"):
        accents.extend(["#20CCAD", "#FF7554", "#FFCB49", "#638AFF"])
    accents.extend([colors["headingPrimary"], ink])
    accents = list(dict.fromkeys(accents))
    return [paper, ink, *(accents[i % len(accents)] for i in range(4))]


def draw(root, element, brand):
    x, y, w, h = element["bounds"]
    paper, ink, teal, coral, gold, blue = palette(brand)
    colors = (teal, coral, gold, blue)
    accent = colors[element["tone"]]
    dark = element.get("reverse")
    line = paper if dark else ink
    group = ET.SubElement(root, "g", {"transform": f"translate({x} {y}) scale({w / 200} {h / 160})"})

    def path(d, fill="none", stroke="none", width=2, opacity=1):
        ET.SubElement(
            group,
            "path",
            {"d": d, "fill": fill, "stroke": stroke, "stroke-width": str(width), "opacity": str(opacity)},
        )

    def dot(a, b, r, fill):
        ET.SubElement(group, "circle", {"cx": str(a), "cy": str(b), "r": str(r), "fill": fill})

    def star(a, b, r, fill):
        path(
            f"M{a} {b - r}l{r * 0.25} {r * 0.75} {r * 0.75} {r * 0.25} -{r * 0.75} {r * 0.25} "
            f"-{r * 0.25} {r * 0.75} -{r * 0.25} -{r * 0.75} -{r * 0.75} -{r * 0.25} {r * 0.75} -{r * 0.25}Z",
            fill,
        )

    def drum(cx, cy, r, color):
        for j in (2, 1, 0):
            top = cy + j * r * 0.54
            path(f"M{cx - r} {top}v{0.49 * r}a{r} {r * 0.36} 0 0 0 {2 * r} 0v{-r * 0.49}Z", color, ink, 2.4)
            path(
                f"M{cx - r} {top}v{0.49 * r}q{r * 0.1} {r * 0.2} {r * 0.58} {r * 0.3}v{-r * 0.56}Z",
                ink,
                opacity=0.25,
            )
            path(
                f"M{cx - r} {top}a{r} {r * 0.36} 0 1 0 {2 * r} 0a{r} {r * 0.36} 0 1 0 {-2 * r} 0",
                paper if j == 0 else color,
                ink,
                2.4,
            )
            dot(cx + r * 0.64, top + r * 0.52, r * 0.066, ink)
        path(
            f"M{cx - 0.65 * r} {cy}q{0.35 * r} {-0.25 * r} {1.25 * r} 0q{-0.6 * r} {0.26 * r} {-1.25 * r} 0",
            color,
        )

    def rack(cx, cy, color):
        for j in range(2, -1, -1):
            top = cy + j * 24
            path(f"M{cx - 56} {top}l54 -23 58 22 -55 24Z", paper, ink, 2.5)
            path(f"M{cx - 56} {top}l57 23 55 -24v18l-55 25 -57 -23Z", color, ink, 2.5)
            path(f"M{cx + 1} {top + 23}l55 -24v18l-55 25Z", ink, opacity=0.45)
            for i in range(3):
                dot(cx - 46 + i * 7, top + 13 + i * 2.9, 2, ink)
            path(f"M{cx + 11} {top + 28}l29 -13", stroke=paper, width=2.3)

    motif = element["motif"]
    if motif == "wave":
        path("M0 13Q40 0 103 10T200 8V148Q140 159 96 150T0 153Z", ink)
        for i in range(4):
            path(
                f"M0 {13 + i * 1.4}Q40 {i * 1.4} 103 {10 + i * 1.4}T200 {8 + i * 1.4}",
                stroke=teal,
                width=0.48,
                opacity=0.65 - i * 0.13,
            )
        return
    if motif == "horizon":
        for j in range(13):
            path(
                f"M1 {135 - j * 2}Q68 {153 - j * 4} 102 {107 - j * 4}T199 {14 + j * 4}",
                stroke=accent,
                width=0.24,
                opacity=0.45,
            )
        return
    if motif == "cluster":
        # An exploded view, with the control loop encircling the moving parts.
        dot(103, 76, 70, teal)
        for i in range(7):
            for j in range(6):
                dot(146 + 6 * i, 91 + j * 6, 0.9, line)
        path("M14 84Q3 43 86 28M176 46Q201 89 122 124", stroke=line, width=2)
        path("M78 23L93 27 81 36Z M130 116L115 127 134 128Z", line)
        path("M21 100L107 62 183 96 96 139Z", paper, ink, 2)
        path("M21 100L96 139 183 96V106L96 150 21 111Z", blue, ink)
        path("M96 139V150L21 111V100Z", ink, opacity=0.4)
        rack(105, 41, blue)
        drum(60, 69, 28, gold)
        drum(143, 78, 23, coral)
        star(34, 29, 10, gold)
        star(164, 23, 7, paper)
        star(181, 41, 4, gold)
        return
    if motif == "handoff":
        # A change of role: one copy goes away, the live copy takes over.
        dot(102, 80, 68, blue)
        drum(56, 66, 34, paper)
        drum(142, 59, 35, teal)
        path("M56 43Q93 5 136 32", stroke=line, width=4)
        path("M132 21L146 39 123 37Z", line)
        dot(44, 115, 19, coral)
        path("M36 107L52 123M52 107L36 123", stroke=ink, width=5)
        dot(153, 112, 19, gold)
        path("M143 112L151 120 164 104", stroke=ink, width=5)
        star(31, 37, 8, gold)
        star(170, 24, 7, line)
        return
    dot(100, 80, 66, accent)
    for i in range(4):
        for j in range(4):
            dot(29 + 6 * i, 101 + j * 6, 1.25, line)
    star(158, 27, 9, line)
    star(172, 45, 4, line)
    if motif == "database":
        drum(100, 49, 46, gold if accent != gold else teal)
    elif motif in ("server", "layers"):
        rack(99, 45, teal if accent != teal else blue)
    elif motif in ("document", "code"):
        path("M48 32L115 21 145 43 159 125 65 141Z", ink)
        path("M43 29L112 17 142 39 155 121 59 136Z", paper, ink, 3)
        path("M112 17L116 44 142 39Z", gold, ink, 3)
        for i in range(5):
            path(f"M{65 + i * 2} {56 + 13 * i}l{[34, 58, 46, 55, 27][i]} -8", stroke=ink, width=4)
        dot(135, 109, 23, coral)
        path("M124 108L133 117 148 98", stroke=ink, width=5)
    elif motif == "clock":
        dot(100, 80, 52, ink)
        dot(100, 80, 47, paper)
        for i in range(12):
            a = i * math.pi / 6
            dot(100 + 39 * math.cos(a), 80 + 39 * math.sin(a), 2.5, ink)
        path("M100 46V80L125 95", stroke=ink, width=6)
        dot(100, 80, 6, coral)
        path("M39 80A61 61 0 0 1 101 19", stroke=ink, width=4)
        path("M27 70L41 91 52 68Z", ink)
    elif motif == "archive":
        path("M40 54L118 33 157 52V111L84 138 40 110Z", coral, ink, 3)
        for j in range(3):
            ax, ay = 51 + 12 * j, 45 + 7 * j
            path(f"M{ax} {ay}l64 -21v68l-64 21Z", paper, ink, 3)
            for k in range(3):
                path(f"M{ax + 9} {ay + 8 + k * 8}l40 -13", stroke=ink, width=2)
        path("M40 55L84 78 157 54V111L84 138 40 110Z", teal, ink, 3)
        path("M40 55L84 78V138L40 110Z", ink, opacity=0.35)
        path("M102 86L138 74V93L102 105Z", paper, ink, 2)
        path("M110 92L130 85", stroke=ink, width=3)
    elif motif == "cycle":
        for i in range(12):
            a = math.pi * i / 6
            path(
                f"M{100 + 43 * math.cos(a)} {80 + 43 * math.sin(a)}l{14 * math.cos(a)} {14 * math.sin(a)}",
                stroke=ink,
                width=15,
            )
        dot(100, 80, 48, ink)
        dot(100, 80, 36, paper)
        path("M79 78A22 22 0 0 1 117 66M121 82A22 22 0 0 1 83 94", stroke=ink, width=5)
        path("M122 75L105 70 122 58Z M78 85L95 90 78 102Z", ink)
    else:
        glyph = ET.SubElement(group, "g", {"transform": "translate(52 32) scale(4)"})
        ET.SubElement(
            glyph,
            "path",
            {
                "d": PATHS[motif],
                "stroke": ink if contrast(ink, accent) > 3 else paper,
                "fill": "none",
                "stroke-width": "2",
            },
        )
