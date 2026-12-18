"""Editable visual explanations with explicit information-bearing diagrams."""

from copy import deepcopy
import math

from . import brand, evidence, visuals
from .checks import contrast
from .contracts import PRESETS, Invalid, TooDense, digest
from .scene import wrapped
from .validation import require, validate_project


def tint(ink, canvas, fraction=0.07):
    return "#" + "".join(
        f"{round(int(ink[i : i + 2], 16) * fraction + int(canvas[i : i + 2], 16) * (1 - fraction)):02x}"
        for i in (1, 3, 5)
    )


def element_id(value):
    """Model IDs are bounded individually; composed IDs must stay bounded too."""
    return value if len(value) <= 64 else "v_" + digest(value)[:24]


def diagram_nodes(block, facts):
    nodes = deepcopy(visuals.nodes(block, facts))
    if block["kind"] == "timeline":
        for node in nodes:
            periods = list(
                dict.fromkeys(facts[key]["period"] for key in node["fact_ids"])
            )
            node["caption"] = " · ".join(periods) + (
                " · " + node["caption"] if node.get("caption") else ""
            )
    return nodes


def artwork(story, mode, facts):
    """An explicit build choice affects the layout only. Preserve the selected story."""
    if mode == "story":
        return story
    require(mode in ("illustrated", "diagram"), "Choose a supported illustration mode.")
    copy = deepcopy(story)
    focal = None
    if mode == "illustrated":
        eligible = [
            b
            for b in copy["blocks"]
            if not evidence.quantitative(b, [facts[key] for key in b["fact_ids"]])
        ]
        require(eligible, "Use the exact chart for a quantitative story.")
        focal = next((b for b in eligible if b["illustration"]), eligible[0])
    for block in copy["blocks"]:
        block["illustration"] = block is focal
        if block is focal and not block.get("illustration_role"):
            block["illustration_role"] = block["title"] + ". " + block["text"]
    return copy


def plan(project, *, body_size=None, art_mode="story", compact=False):
    require(
        project["brand"] is not None,
        "Select a pinned brand before composing the infographic.",
    )
    story = next(
        (s for s in project["stories"] if s["id"] == project["selected_story"]), None
    )
    require(
        story is not None and not story.get("omissions"),
        "Choose a story with all required ideas first.",
    )
    if art_mode == "editorial":
        from . import editorial

        return editorial.plan(project, story)
    size = PRESETS[project["brief"]["preset"]]
    width, height, digital = size["width"], size["height"], size["unit"] == "px"
    # A landscape page is laid out across (blocks side by side), with margins from its short
    # side and type from its height, never below the brand's floors.
    wide = width > height
    scale = min(1, height / 1080) if digital and wide else 1
    body, foot = brand.type_floors(project["brand"], digital)
    if body_size is None:
        count = len(
            (
                " ".join(
                    [
                        story["headline"],
                        story["takeaway"],
                        *(b["title"] + " " + b["text"] for b in story["blocks"]),
                    ]
                )
            ).split()
        )
        preferred = (
            round((40 if count < 80 else 32) * scale)
            if digital
            else (16 if count < 80 else 14)
        )
        failure = None
        for chosen in dict.fromkeys(
            (
                max(body, preferred),
                max(body, round(32 * scale) if digital else 14),
                body,
            )
        ):
            try:
                return plan(project, body_size=chosen, art_mode=art_mode, compact=compact)
            except Invalid as problem:
                failure = problem
        raise failure
    body = max(body, body_size)
    font, colors = project["brand"]["font"], project["brand"]["colors"]
    ink, accent, canvas = (
        colors["inkPrimary"],
        colors["headingPrimary"],
        colors["canvasPrimary"],
    )
    if contrast(accent, canvas) < 4.5 <= contrast(ink, canvas):
        accent = ink
    surface = tint(accent, canvas)
    if min(contrast(c, surface) for c in (ink, accent)) < 4.5:
        surface = canvas
    margin, gap = (height if wide else width) * 0.05, body * (0.62 if compact else 0.85)
    usable = width - margin * 2
    elements, regions, reading = [], [], []
    facts = {f["id"]: f for f in project["facts"]}

    story = artwork(story, art_mode, facts)

    def words(
        ident,
        value,
        x,
        y,
        w,
        font_size=body,
        *,
        color=ink,
        role="body",
        block=None,
        refs=(),
        background=canvas,
        weight=400,
        min_lines=1,
        centered=False,
    ):
        ident = element_id(ident)
        lines = wrapped(value, w, font_size)
        h = max(min_lines, len(lines)) * font_size * 1.4
        elements.append(
            {
                "id": ident,
                "kind": "text",
                "text": value,
                "lines": lines,
                "font": font,
                "font_size": font_size,
                "bounds": [x, y, w, h],
                "color": color,
                "role": role,
                "block_id": block,
                "fact_ids": list(refs),
                "background": background,
                "weight": weight,
            }
        )
        if centered:
            elements[-1]["centered"] = True
        reading.append(ident)
        return h

    def shape(ident, x, y, w, h, *, color=surface, glyph=None, refs=(), block=None):
        ident = element_id(ident)
        node = {
            "id": ident,
            "kind": "shape",
            "bounds": [x, y, w, h],
            "color": color,
            "radius": body * 0.45,
            "fact_ids": list(refs),
            "block_id": block,
        }
        if glyph:
            node.update(glyph=glyph, alt="Illustrative " + glyph + " symbol")
        elements.append(node)
        return node

    def link(
        ident,
        start,
        end,
        *,
        arrow=False,
        color=accent,
        refs=(),
        block=None,
        meaning="Grouped components; no measured flow.",
    ):
        ident = element_id(ident)
        # Include arrowheads in their measurable reservation, including reverse/diagonal links.
        pad = body * 0.4
        x, y = max(0, min(start[0], end[0]) - pad), max(0, min(start[1], end[1]) - pad)
        w, h = max(start[0], end[0]) - x + pad, max(start[1], end[1]) - y + pad
        elements.append(
            {
                "id": ident,
                "kind": "connector",
                "bounds": [x, y, w, h],
                "points": [list(start), list(end)],
                "color": color,
                "stroke_width": max(1, body * 0.13),
                "arrow": arrow,
                "arrow_size": body * 0.49,
                "fact_ids": list(refs),
                "block_id": block,
                "meaning": meaning,
            }
        )
        reading.append(ident)

    footer = "Supplied sources: " + "; ".join(
        s.get("name", "Source") for s in project["sources"]
    )
    if story.get("qualifications"):
        footer += ". " + " ".join(story["qualifications"])
    footer_h = len(wrapped(footer, usable, foot)) * foot * 1.4
    bottom = height - margin - footer_h - gap
    blocks = story["blocks"]

    def field_guide():
        """Give related questions their own bands. Keep the detail beside each label."""
        if wide or not 2 <= len(blocks) <= 4:
            return False
        art = [b for b in blocks if b["illustration"]]
        if len(art) > 1:
            return False
        groups = []
        for b in blocks:
            visual = b.get("visual") or {}
            # Do not flatten relationships, measurements or dated events.
            if (
                b["kind"] not in ("parts", "concept", "comparison")
                or evidence.quantitative(b, [facts[k] for k in b["fact_ids"]])
                or visual.get("links")
                or not 2 <= len(visual.get("nodes", [])) <= 4
            ):
                return False
            groups.append(visual["nodes"])
        if sum(bool(n.get("caption")) for group in groups for n in group) < 6:
            return False

        def depth(value, span, size):
            return len(wrapped(value, span, size)) * size * 1.4

        # The lead image shares the masthead. Reserve the body for comparisons.
        title_w = usable * 0.52 if art else usable
        art_w = usable - title_w - gap
        title_size = max(body, min(usable * 0.071, body * 2.85))
        title_h = depth(story["headline"], title_w, title_size)
        intro_h = depth(story["takeaway"], title_w, body * 1.08)
        mast = max(title_h + intro_h + gap * 0.4, art_w * 0.5 if art else 0)
        y = margin + mast + gap * 1.25
        if art and mast > height * 0.25:
            return False
        side = usable * 0.285
        icon = body * 2.05
        icon_x = margin + side + gap * 2
        left = icon_x + icon + gap
        measure = width - margin - left
        label_size = body * 1.17
        head_size = body * 1.43
        sections = []
        for b, nodes in zip(blocks, groups):
            heading_h = depth(b["title"], side, head_size)
            summary_h = depth(b["text"], side, body)
            rows = []
            for n in nodes:
                label_h = depth(n["label"], measure, label_size)
                detail_h = depth(n["caption"], measure, body) if n.get("caption") else 0
                rows.append((label_h, detail_h))
            minimum = max(
                heading_h + gap * 2.3 + summary_h,
                sum(max(icon, a + c) for a, c in rows) + (len(rows) - 1) * gap * 0.65,
            )
            sections.append((minimum + 2 * gap, rows))
        spare = bottom - y - sum(section[0] for section in sections)
        if spare < 0:
            return False

        top = margin + (mast - title_h - intro_h - gap * 0.4) / 2
        words(
            "headline",
            story["headline"],
            margin,
            top,
            title_w,
            title_size,
            role="heading",
            color=ink,
            weight=700,
        )
        words(
            "takeaway",
            story["takeaway"],
            margin,
            top + title_h + gap * 0.4,
            title_w,
            body * 1.08,
            color=accent,
            weight=600,
        )
        if art:
            reserve(
                art[0],
                width - margin - art_w,
                margin + (mast - art_w * 0.5) / 2,
                art_w,
                art_w * 0.5,
            )
        for i, (b, nodes, section) in enumerate(zip(blocks, groups, sections)):
            bid = b["id"]
            minimum, rows = section
            h = minimum + spare / len(blocks)
            last = i == len(blocks) - 1
            field = ink if last else surface if i % 2 == 0 else canvas
            rail = ink if last else accent if i % 2 == 0 else surface
            side_fg = ink if not last and i % 2 else canvas
            fg = canvas if last else ink
            mark = canvas if last else accent
            shape(bid + "_field", 0, y, width, h, color=field, block=bid)["radius"] = 0
            shape(bid + "_rail", 0, y, margin + side + gap, h, color=rail, block=bid)[
                "radius"
            ] = 0
            shape(
                bid + "_rule",
                margin,
                y + gap * 1.35,
                side * 0.24,
                body * 0.26,
                color=side_fg,
                block=bid,
            )["radius"] = 0
            sy = y + gap * 2.3
            sy += words(
                bid + "_heading",
                b["title"],
                margin,
                sy,
                side,
                head_size,
                role="heading",
                weight=700,
                block=bid,
                refs=b["fact_ids"],
                color=side_fg,
                background=rail,
            )
            words(
                bid + "_text",
                b["text"],
                margin,
                sy + gap,
                side,
                body,
                block=bid,
                refs=b["fact_ids"],
                color=side_fg,
                background=rail,
            )
            padding = (h - sum(max(icon, a + c) for a, c in rows)) / len(rows)
            cy = y
            for n, (label_h, detail_h) in zip(nodes, rows):
                key = bid + "_node_" + n["id"]
                refs = n["fact_ids"]
                row_h = max(icon, label_h + detail_h) + padding
                center = cy + row_h / 2
                shape(
                    key + "_icon",
                    icon_x,
                    center - icon / 2,
                    icon,
                    icon,
                    color=mark,
                    glyph=n["icon"],
                    refs=refs,
                    block=bid,
                )
                ty = center - (label_h + detail_h) / 2
                words(
                    key + "_label",
                    n["label"],
                    left,
                    ty,
                    measure,
                    label_size,
                    weight=700,
                    refs=refs,
                    block=bid,
                    color=mark,
                    background=field,
                )
                if n.get("caption"):
                    words(
                        key + "_caption",
                        n["caption"],
                        left,
                        ty + label_h,
                        measure,
                        body,
                        refs=refs,
                        block=bid,
                        color=fg,
                        background=field,
                    )
                cy += row_h
            y += h
        return True

    # A single portrait sequence gets one continuous reading path, with space
    # reserved for the focal image before any image request. Complex graphs,
    # charts and landscape pages keep their relationship-aware grid.
    def sequence():
        if wide or len(blocks) != 1 or blocks[0]["kind"] not in ("process", "timeline"):
            return False
        block = blocks[0]
        nodes = diagram_nodes(block, facts)
        if not 2 <= len(nodes) <= 4:
            return False
        edges = (block.get("visual") or {}).get("links", [])
        pairs = list(zip(nodes, nodes[1:]))
        if edges and (
            [(e["from"], e["to"]) for e in edges]
            != [(a["id"], b["id"]) for a, b in pairs]
            or any(e.get("label") for e in edges)
        ):
            return False
        bid = block["id"]
        illustrated = block["illustration"]
        # Try a poster headline, retaining space for the takeaway and every label.
        title_size = min(body * 3.2, usable / (0.58 * max(1, len(story["headline"]))))
        title_size = max(body * 2, title_size)
        label_size = body * (1.24 if illustrated else 1.5)
        icon = body * (2.8 if illustrated else 3.7)
        left = margin + icon + body
        measure = width - margin - left

        def depth(text, w, size):
            return len(wrapped(text, w, size)) * 1.4 * size

        top = margin + depth(story["headline"], usable, title_size) + gap * 0.4
        y = top + depth(story["takeaway"], usable, body * 1.18) + gap
        heading_h = depth(block["title"], usable, body * 1.48)
        intro_h = depth(block["text"], usable, body)
        lines = []
        for node in nodes:
            h = depth(node["label"], measure, label_size)
            if node.get("caption"):
                h += depth(node["caption"], measure, body)
            lines.append(h)
        rows = [max(icon, h) for h in lines]
        # Text gets its measured height even on small portrait presets.
        free = (
            bottom
            - y
            - heading_h
            - intro_h
            - gap * 2.7
            - sum(rows)
            - gap * (len(rows) - 1)
        )
        if free < 0 or (illustrated and free < usable * 0.29):
            return False
        art_h = min(usable * 0.55, free) if illustrated else 0
        # Let the reader enter through the headline, cross the illustration and
        # follow its movement down the page. Only split when BOTH fit at the
        # original type size. Long headings keep the full-width illustration.
        span = usable * 0.48
        split = False
        if illustrated:
            try:
                title_depth = depth(story["headline"], span, title_size)
                intro_depth = depth(story["takeaway"], span, body * 1.18)
                split = title_depth + gap * 0.4 + intro_depth <= y + art_h - margin - gap
            except Invalid:
                pass
        if split:
            top = margin + title_depth + gap * 0.4
        extra = (free - art_h) / len(rows)
        words(
            "headline",
            story["headline"],
            margin,
            margin,
            span if split else usable,
            title_size,
            color=ink,
            role="heading",
            weight=700,
            centered=not split,
        )
        words(
            "takeaway",
            story["takeaway"],
            margin,
            top,
            span if split else usable,
            body * 1.18,
            color=accent,
            weight=600,
            centered=not split,
        )
        if illustrated:
            if split:
                reserve(block, width - margin - span, margin, span, y + art_h - margin)
            else:
                reserve(block, margin, y, usable, art_h)
            y += art_h
        # A dark field binds all stages. The source lives on the page canvas.
        y += gap * 0.65
        shape(bid + "_field", 0, y, width, bottom - y, color=ink, block=bid)[
            "radius"
        ] = 0
        y += gap * 0.8
        y += words(
            bid + "_heading",
            block["title"],
            margin,
            y,
            usable,
            body * 1.48,
            weight=700,
            role="heading",
            refs=block["fact_ids"],
            block=bid,
            color=canvas,
            background=ink,
        )
        y += words(
            bid + "_text",
            block["text"],
            margin,
            y,
            usable,
            refs=block["fact_ids"],
            block=bid,
            color=canvas,
            background=ink,
        )
        y += gap * 0.65
        previous = None
        for i, node in enumerate(nodes):
            key = bid + "_node_" + node["id"]
            refs = node["fact_ids"]
            row_h = rows[i] + extra
            center = y + row_h / 2
            cx = margin + icon / 2
            if previous is not None:
                edge_refs = (
                    edges[i - 1]["fact_ids"]
                    if edges
                    else list(dict.fromkeys(nodes[i - 1]["fact_ids"] + refs))
                )
                link(
                    bid + "_link_" + str(i - 1),
                    (cx, previous + icon / 2),
                    (cx, center - icon / 2),
                    refs=edge_refs,
                    block=bid,
                    arrow=True,
                    meaning=nodes[i - 1]["label"] + " → " + node["label"],
                    color=canvas,
                )
            previous = center
            shape(
                key + "_disc",
                margin,
                center - icon / 2,
                icon,
                icon,
                color=canvas,
                refs=refs,
                block=bid,
            )["radius"] = icon / 2
            shape(
                key + "_icon",
                margin + icon * 0.18,
                center - icon * 0.32,
                icon * 0.64,
                icon * 0.64,
                color=accent,
                glyph=node["icon"],
                refs=refs,
                block=bid,
            )
            ty = center - lines[i] / 2
            ty += words(
                key + "_label",
                node["label"],
                left,
                ty,
                measure,
                label_size,
                weight=700,
                refs=refs,
                block=bid,
                color=canvas,
                background=ink,
            )
            if node.get("caption"):
                words(
                    key + "_caption",
                    node["caption"],
                    left,
                    ty,
                    measure,
                    body,
                    refs=refs,
                    block=bid,
                    color=canvas,
                    background=ink,
                )
            y += row_h + gap
        return True

    def reserve(block, x, y, w, h):
        ident = element_id(block["id"] + "_art")
        regions.append(
            {
                "id": ident,
                "block_id": block["id"],
                "bounds": [x, y, w, h],
                "role": block["illustration_role"],
                "fit": "contain",
                "asset_id": None,
            }
        )
        reading.append(ident)

    def finish():
        words(
            "sources",
            footer,
            margin,
            height - margin - footer_h,
            usable,
            foot,
            role="source",
        )
        result = {
            "id": "scene_"
            + digest(
                {
                    "story": story,
                    "brand": project["brand"]["sha256"],
                    "preset": project["brief"]["preset"],
                    "visual_version": 2,
                    "art_mode": art_mode,
                }
            )[:20],
            **{key: size[key] for key in ("width", "height", "unit")},
            "elements": elements,
            "art_regions": regions,
            "reading_order": reading,
            "arrangement": "infographic",
            "background": canvas,
            "visual_version": 2,
            "art_mode": art_mode,
        }
        candidate = deepcopy(project)
        candidate.update(
            scene=result, image_briefs=[], attempts=[], checks=[], approval=None
        )
        validate_project(candidate)
        return result

    try:
        composed = field_guide() or sequence()
    except Invalid:
        # A word may need the wider grid. Do not drop content to force a style.
        elements.clear()
        regions.clear()
        reading.clear()
        composed = False
    if composed:
        return finish()

    # Give short headlines more weight on portrait pages with a single diagram.
    y = margin
    y += (
        words(
            "headline",
            story["headline"],
            margin,
            y,
            usable,
            max(body * 2, min(body * 2.8, usable / (0.58 * len(story["headline"]))))
            if not wide and len(blocks) == 1
            else body * 2,
            color=accent,
            role="heading",
            weight=700,
        )
        + gap * 0.5
    )
    y += (
        words("takeaway", story["takeaway"], margin, y, usable, body * 1.1, weight=600)
        + gap
    )
    shape("page_rule", margin, y, usable, body * 0.16, color=accent)
    y += gap

    # Use only the lines the words need when fitting a crowded story. Keep type floors.
    label_lines = 1 if compact else 2
    icon_size = 1.35 if compact else 1.9

    def block_metrics(block, w):
        inside = w - body * 1.5
        heading_h = (
            max(2, len(wrapped(block["title"], inside - body * 2, body * 1.15)))
            * body
            * 1.15
            * 1.4
        )
        caption_h = len(wrapped(block["text"], inside, body)) * body * 1.4
        numeric = evidence.quantitative(
            block, [facts[key] for key in block["fact_ids"]]
        )
        meta = {"heading": heading_h, "caption": caption_h, "numeric": numeric}
        if numeric:
            used = [facts[key] for key in block["fact_ids"]]
            evidence.comparable(used)
            context = "; ".join(used[0][key] for key in evidence.CONTEXT)
            context_h = len(wrapped(context, inside, foot)) * foot * 1.4
            # Measured rows need exact values, readable labels and a zero baseline.
            chart_h = sum(
                len(wrapped(f["statement"], inside, body)) * body * 1.4
                + (
                    len(
                        wrapped(
                            f.get("literal", str(f["value"])) + " " + f["unit"],
                            inside,
                            body * 1.65,
                        )
                    )
                    * body
                    * 1.65
                    * 1.4
                    + body * 0.15
                    if block["kind"] == "numbers"
                    else body * 2
                )
                for f in used
            )
            if block["kind"] == "parts":
                chart_h += body * 1.1
            meta.update(chart_h=chart_h, context=context, context_h=context_h)
            visual_h = chart_h + context_h + gap * 0.5
        else:
            nodes = diagram_nodes(block, facts)
            require(
                1 <= len(nodes) <= 4,
                "Prioritize at most four visual items per section before composing.",
            )
            cols = (
                4
                if compact and wide and len(nodes) == 4 and inside >= body * 36
                else 3
                if len(nodes) == 3 and inside >= body * 27
                else min(len(nodes), 2)
                if inside >= body * 18
                else 1
            )
            nw = (inside - gap * (cols - 1)) / cols
            rows = []
            for i in range(0, len(nodes), cols):
                heights = []
                for node in nodes[i : i + cols]:
                    label_h = (
                        max(label_lines, len(wrapped(node["label"], nw - body, body)))
                        * body
                        * 1.4
                    )
                    caption = node.get("caption", "")
                    detail_h = (
                        len(wrapped(caption, nw - body, body)) * body * 1.4
                        if caption
                        else 0
                    )
                    heights.append(body * (icon_size + 1.2) + label_h + detail_h)
                rows.append(max(heights))
            visual_h = sum(rows) + gap * (len(rows) - 1)
            for edge in (block.get("visual") or {}).get("links", []):
                if edge.get("label"):
                    visual_h += (
                        len(wrapped(edge["label"], inside, body)) * body * 1.4
                        + gap * 0.3
                    )
            meta.update(nodes=nodes, node_cols=cols, node_width=nw, node_rows=rows)
        if block["illustration"]:
            # Budget the focal scene before expanding the diagram to fill spare space.
            meta["art_min"] = max(body * 4, inside * 0.25) if not wide else body * 4
            visual_h += meta["art_min"] + gap
        meta["minimum"] = body * 1.5 + heading_h + caption_h + visual_h + gap * 2
        return meta

    candidates, over = [], None
    sequential = all(b["kind"] in ("process", "timeline") for b in blocks)
    if wide:
        # Across a landscape page: every block in one row (up to four), else two rows.
        most = len(blocks) if len(blocks) <= 4 else math.ceil(len(blocks) / 2)
        order = list(range(most, 0, -1))
    else:
        order = [2, 1] if len(blocks) >= 3 and not sequential else [1, 2]
    for cols in order:
        if cols >= 2 and len(blocks) < 2:
            continue
        bw = (usable - gap * (cols - 1)) / cols
        try:
            metrics = [
                dict(
                    block_metrics(
                        b,
                        usable
                        if cols == 2 and len(blocks) % 2 and i == len(blocks) - 1
                        else bw,
                    ),
                    width=usable
                    if cols == 2 and len(blocks) % 2 and i == len(blocks) - 1
                    else bw,
                )
                for i, b in enumerate(blocks)
            ]
            rows = [
                max(m["minimum"] for m in metrics[i : i + cols])
                for i in range(0, len(blocks), cols)
            ]
        except Invalid:
            continue
        needed = sum(rows) + gap * (len(rows) - 1)
        if needed <= bottom - y:
            candidates.append((cols, bw, metrics, rows))
            break
        if bottom - y > 0:
            over = min(
                over or 999,
                max(1, min(999, math.ceil((needed / (bottom - y) - 1) * 100))),
            )
    if not candidates:
        # How far over, at this type size, so the person and their assistant know how much to cut.
        raise TooDense(
            "The visual story is too dense for a readable infographic. Shorten captions or combine ideas; text was not shrunk or discarded.",
            over,
        )
    cols, column_width, metrics, rows = candidates[0]
    extra = (bottom - y - sum(rows) - gap * (len(rows) - 1)) / len(rows)
    row_tops = []
    cursor = y
    for rh in rows:
        row_tops.append(cursor)
        cursor += rh + extra + gap
    for index, (block, meta) in enumerate(zip(blocks, metrics)):
        bw = meta["width"]
        bid = block["id"]
        x = margin + (index % cols) * (column_width + gap)
        top = row_tops[index // cols]
        bh = rows[index // cols] + extra
        spare = max(0, bh - meta["minimum"])
        pad = body * 0.75
        inside = bw - pad * 2
        if block["illustration"]:
            # Put the image before the details. Keep the image canvas clear of
            # the section tint, including the letterbox around a nonmatching PNG.
            art_h = meta["art_min"] + min(
                spare * 0.78, max(0, inside * 0.55 - meta["art_min"])
            )
            reserve(block, x + pad, top, inside, art_h)
            top += art_h + gap
            bh -= art_h + gap
            spare -= art_h - meta["art_min"]
        shape(bid + "_panel", x, top, bw, bh, block=bid)
        shape(
            bid + "_symbol",
            x + pad,
            top + pad,
            body * 1.5,
            body * 1.5,
            color=accent,
            glyph=visuals.icon_for(block["title"] + " " + block["text"]),
            refs=block["fact_ids"],
            block=bid,
        )
        cursor = top + pad
        cursor += (
            words(
                bid + "_heading",
                block["title"],
                x + pad + body * 2,
                cursor,
                inside - body * 2,
                body * 1.15,
                color=accent,
                role="heading",
                refs=block["fact_ids"],
                block=bid,
                background=surface,
                weight=700,
                min_lines=2,
            )
            + gap * 0.5
        )
        cursor += (
            words(
                bid + "_text",
                block["text"],
                x + pad,
                cursor,
                inside,
                refs=block["fact_ids"],
                block=bid,
                background=surface,
            )
            + gap
        )
        if meta["numeric"]:
            used = [facts[key] for key in block["fact_ids"]]
            values = [f["value"] for f in used]
            require(
                block["kind"] == "numbers" or all(v >= 0 for v in values),
                "Use number callouts for signed values.",
            )
            chart_height = meta["chart_h"]
            value_scale = 1.65
            if block["kind"] == "numbers":
                for scale in (3.2, 2.4, 1.65):
                    desired = sum(
                        len(wrapped(f["statement"], inside, body)) * body * 1.4
                        + len(
                            wrapped(
                                f.get("literal", str(f["value"])) + " " + f["unit"],
                                inside,
                                body * scale,
                            )
                        )
                        * body
                        * scale
                        * 1.4
                        + body * 0.15
                        for f in used
                    )
                    if desired <= chart_height + spare:
                        chart_height, value_scale = desired, scale
                        break
            elements.append(
                {
                    "id": element_id(bid + "_chart"),
                    "kind": "chart",
                    "bounds": [x + pad, cursor, inside, chart_height],
                    "values": values,
                    "fact_ids": block["fact_ids"],
                    "unit": used[0]["unit"],
                    "display_values": [f.get("literal", str(f["value"])) for f in used],
                    "labels": [f["statement"] for f in used],
                    "baseline": 0,
                    "form": block["kind"],
                    "color": accent,
                    "font": font,
                    "font_size": body,
                    "block_id": bid,
                    "visual": True,
                    "value_scale": value_scale,
                }
            )
            reading.append(element_id(bid + "_chart"))
            cursor += chart_height + gap * 0.5
            cursor += words(
                bid + "_context",
                meta["context"],
                x + pad,
                cursor,
                inside,
                foot,
                refs=block["fact_ids"],
                block=bid,
                background=surface,
                role="source",
            )
        else:
            nodes = meta["nodes"]
            nc = meta["node_cols"]
            nw = meta["node_width"]
            positions = {}
            node_extra = spare / len(meta["node_rows"])
            node_rows = [h + node_extra for h in meta["node_rows"]]
            node_top = cursor
            # Draw supported relationships behind the object panels, not over labels.
            slots = []
            for i, node in enumerate(nodes):
                if i and i % nc == 0:
                    node_top += node_rows[i // nc - 1] + gap
                column = (
                    nc - 1 - i % nc
                    if block["kind"] in ("process", "timeline") and (i // nc) % 2
                    else i % nc
                )
                nx = x + pad + column * (nw + gap)
                nh = node_rows[i // nc]
                positions[node["id"]] = (nx, node_top, nw, nh)
                slots.append((node, nx, node_top, nh))
            links = (block.get("visual") or {}).get("links", [])
            if not links and block["kind"] in ("process", "timeline"):
                links = [
                    {
                        "from": a["id"],
                        "to": b["id"],
                        "label": "",
                        "fact_ids": list(dict.fromkeys(a["fact_ids"] + b["fact_ids"])),
                    }
                    for a, b in zip(nodes, nodes[1:])
                ]
            # Component maps show membership with a shared rail, not invented causal arrows.
            if block["kind"] == "parts" and not links and len(nodes) > 1:
                if nc == 2 and len(nodes) > 2:
                    hub = (x + bw / 2, cursor + node_rows[0] + gap / 2)
                    for i, (_, nx, ny, nh) in enumerate(slots):
                        edge = (
                            nx + nw if nx < hub[0] else nx,
                            ny + nh if ny < hub[1] else ny,
                        )
                        link(
                            bid + "_member_" + str(i),
                            hub,
                            edge,
                            refs=nodes[i]["fact_ids"],
                            block=bid,
                        )
                    shape(
                        bid + "_hub",
                        hub[0] - body * 0.3,
                        hub[1] - body * 0.3,
                        body * 0.6,
                        body * 0.6,
                        color=accent,
                        block=bid,
                    )
                else:
                    rail_y = cursor - body * 0.25
                    centers = [(nx + nw / 2, ny) for _, nx, ny, _ in slots]
                    link(
                        bid + "_membership",
                        (centers[0][0], rail_y),
                        (centers[-1][0], rail_y),
                        refs=block["fact_ids"],
                        block=bid,
                    )
                    for i, point in enumerate(centers):
                        link(
                            bid + "_member_" + str(i),
                            (point[0], rail_y),
                            point,
                            refs=nodes[i]["fact_ids"],
                            block=bid,
                        )
            for i, edge in enumerate(links):
                a, b = positions[edge["from"]], positions[edge["to"]]
                if abs(a[1] - b[1]) < 0.01:
                    start = (a[0] + (a[2] if b[0] > a[0] else 0), a[1] + a[3] / 2)
                    end = (b[0] + (0 if b[0] > a[0] else b[2]), b[1] + b[3] / 2)
                else:
                    start = (a[0] + a[2] / 2, a[1] + a[3])
                    end = (b[0] + b[2] / 2, b[1])
                link(
                    bid + "_link_" + str(i),
                    start,
                    end,
                    arrow=True,
                    refs=edge["fact_ids"],
                    block=bid,
                    meaning=edge.get("label")
                    or "Supplied " + block["kind"] + " relationship",
                )
            for i, (node, nx, ny, nh) in enumerate(slots):
                nodeid = bid + "_node_" + node["id"]
                refs = node["fact_ids"]
                shape(
                    nodeid + "_panel",
                    nx,
                    ny,
                    nw,
                    nh,
                    color=canvas,
                    refs=refs,
                    block=bid,
                )
                icon = min(body * 6, body * icon_size + node_extra * 0.62, nw - body)
                label_h = (
                    max(label_lines, len(wrapped(node["label"], nw - body, body))) * body * 1.4
                )
                detail_h = (
                    len(wrapped(node["caption"], nw - body, body)) * body * 1.4
                    if node.get("caption")
                    else 0
                )
                icon_y = ny + max(
                    body * 0.3, (nh - icon - body * 0.3 - label_h - detail_h) / 2
                )
                shape(
                    nodeid + "_icon",
                    nx + (nw - icon) / 2,
                    icon_y,
                    icon,
                    icon,
                    color=accent,
                    glyph=node["icon"],
                    refs=refs,
                    block=bid,
                )
                text_y = icon_y + icon + body * 0.3
                text_y += words(
                    nodeid + "_label",
                    node["label"],
                    nx + body * 0.5,
                    text_y,
                    nw - body,
                    refs=refs,
                    block=bid,
                    weight=700,
                    centered=True,
                    min_lines=label_lines,
                )
                if node.get("caption"):
                    words(
                        nodeid + "_caption",
                        node["caption"],
                        nx + body * 0.5,
                        text_y,
                        nw - body,
                        centered=True,
                        refs=refs,
                        block=bid,
                    )
            cursor = node_top + node_rows[-1]
            for i, edge in enumerate(links):
                if edge.get("label"):
                    cursor += gap * 0.3
                    cursor += words(
                        bid + "_relationship_" + str(i),
                        edge["label"],
                        x + pad,
                        cursor,
                        inside,
                        refs=edge["fact_ids"],
                        block=bid,
                        background=surface,
                    )
        require(
            cursor <= top + bh - pad + 0.01,
            "The diagram needs shorter labels or fewer visual items.",
        )
    return finish()
