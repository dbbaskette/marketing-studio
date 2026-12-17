"""Editable technical prints. Use the supplied graph for every arrow and its label."""

from . import brand, evidence, print_art
from .checks import contrast
from .contracts import PRESETS, Invalid, TooDense, digest
from .scene import wrapped
from .validation import require, validate_project
from .visual_scene import diagram_nodes, element_id


def mode(project, story):
    if not story:
        return "diagram"
    facts = {f["id"]: f for f in project["facts"]}
    if any(evidence.quantitative(b, [facts[k] for k in b["fact_ids"]]) for b in story["blocks"]):
        return "data"
    return "technical"


def plan(project, *, compact=False, start=0):
    """Try a connected print first. Complex graphs and exact charts retain the native renderer."""
    from . import visual_scene

    story = next((s for s in project["stories"] if s["id"] == project["selected_story"]), None)
    require(
        story and not story.get("omissions") and project["brand"], "Choose a complete story and brand first."
    )
    design = mode(project, story)
    if design == "technical":
        size = PRESETS[project["brief"]["preset"]]
        floor, foot = brand.type_floors(project["brand"], size["unit"] == "px")
        for scale in (1.28, 1.14, 1):
            try:
                return _compose(project, story, size, floor * scale, foot, compact, start)
            except Invalid:
                continue
    fallback = visual_scene.plan(project, art_mode="diagram", compact=compact)
    fallback["art_mode"] = design
    return fallback


def _compose(project, story, size, body, foot, compact, start):
    w, h = size["width"], size["height"]
    wide = w > h
    pad = w * 0.052
    span = w - 2 * pad
    gap = body * (0.38 if compact else 0.64)
    blocks = story["blocks"]
    facts = {f["id"]: f for f in project["facts"]}
    paper, ink, *accents = print_art.palette(project["brand"])
    require(contrast(ink, paper) >= 4.5, "Choose a legible brand palette.")
    heading = project["brand"]["colors"]["headingPrimary"]
    items, reading = [], []
    groups = [diagram_nodes(b, facts) for b in blocks]
    require(all(1 <= len(g) <= 4 for g in groups), "Choose up to four items per section.")
    subjects = [n["icon"] for group in groups for n in group]
    hero = (
        "cluster"
        if "database" in subjects and any(s in subjects for s in ("server", "cycle", "network"))
        else subjects[0]
    )

    def art(key, motif, x, y, width, height, tone=0, reverse=False):
        items.append(
            dict(
                id=element_id(key),
                kind="shape",
                motif=motif,
                tone=tone % 4,
                reverse=reverse,
                bounds=[x, y, width, height],
                color=accents[tone % 4],
                fact_ids=[],
            )
        )

    def text(
        key,
        copy,
        x,
        y,
        width,
        fs,
        *,
        weight=400,
        reverse=False,
        center=False,
        refs=(),
        block=None,
        role="body",
        paint=None,
    ):
        lines = wrapped(copy, width, fs)
        depth = fs * len(lines) * 1.4
        fg, bg = (paper, ink) if reverse else (ink, paper)
        color = paint if paint and contrast(paint, bg) >= 4.5 else fg
        ident = element_id(key)
        items.append(
            dict(
                id=ident,
                kind="text",
                text=copy,
                lines=lines,
                font=project["brand"]["font"],
                font_size=fs,
                color=color,
                background=bg,
                weight=weight,
                centered=center,
                bounds=[x, y, width, depth],
                role=role,
                block_id=block,
                fact_ids=list(refs),
            )
        )
        reading.append(ident)
        return depth

    def arrow(key, edge, x1, x2, y, block, reverse):
        left, right = sorted((x1, x2))
        ident = element_id(key)
        color = gold if reverse else heading
        if contrast(color, ink if reverse else paper) < 3:
            color = paper if reverse else ink
        items.append(
            dict(
                id=ident,
                kind="connector",
                bounds=[left - body * 0.5, y - body * 0.5, right - left + body, body],
                points=[[x1, y], [x2, y]],
                arrow=True,
                arrow_size=body * 0.55,
                stroke_width=body * 0.14,
                meaning="Directed relationship",
                color=color,
                fact_ids=edge["fact_ids"],
                block_id=block,
            )
        )
        reading.append(ident)

    gold = accents[2]
    source = "Supplied sources: " + "; ".join(s.get("name", "Source") for s in project["sources"])
    if story["qualifications"]:
        source += ". " + " ".join(story["qualifications"])
    bottom = h - foot * (len(wrapped(source, span, foot)) * 1.4 + 2.4)
    y = body * (1 if wide else 1.45)
    hero_w = w * ((0.14 if start or len(blocks) > 1 else 0.218) if wide else 0.35)
    head_w = span - hero_w
    title = story["headline"] if not start else blocks[0]["title"]
    fs = min(body * (2.15 if wide else 2.72), head_w / (0.58 * max(map(len, title.split()))))
    require(fs >= body * 1.4, "Shorten the headline.")
    title_h = text(
        "headline" if not start else blocks[0]["id"] + "_heading",
        title,
        pad,
        y,
        head_w,
        fs,
        weight=700,
        role="heading",
    )
    deck = story["takeaway"] if not start else story["headline"]
    intro_h = text(
        "takeaway" if not start else "headline",
        deck,
        pad,
        y + title_h + gap * 0.3,
        head_w,
        body * 1.08,
        weight=400,
        paint=heading,
    )
    reserve = max(title_h + gap * 0.3 + intro_h, hero_w * 0.76)
    art_y = y + (reserve - hero_w * 0.8) / 2
    art("engraving", "horizon", w - hero_w - pad, art_y, hero_w, hero_w * 0.8, 3)
    art(
        "frontispiece",
        groups[0][0]["icon"] if start else hero,
        w - hero_w - pad,
        art_y,
        hero_w,
        hero_w * 0.8,
        start,
    )
    y += reserve + gap
    require(bottom > y, "The opening needs more space.")

    def section(index, top, room, spare=0):
        block, nodes = blocks[index], groups[index]
        bid = block["id"]
        links = (block.get("visual") or {}).get("links", [])
        if not links and block["kind"] in ("process", "timeline"):
            links = [
                dict(
                    label="",
                    fact_ids=list(dict.fromkeys(a["fact_ids"] + b["fact_ids"])),
                    **{"from": a["id"], "to": b["id"]},
                )
                for a, b in zip(nodes, nodes[1:])
            ]
        idx = {n["id"]: i for i, n in enumerate(nodes)}
        pairs = [tuple(sorted((idx[e["from"]], idx[e["to"]]))) for e in links]
        require(
            all(b - a == 1 for a, b in pairs) and len(set(pairs)) == len(pairs),
            "Keep non-linear links in the graph layout.",
        )
        reverse = (index + start) % 2 == 1
        inset = max(body * 1.4, room * 0.115) if reverse else gap
        if reverse:
            art(bid + "_field", "wave", 0, top, w, room)
        extra = max(0, spare - 2 * (inset - body * 1.4)) if reverse else spare
        cursor = top + inset + extra * 0.15
        args = dict(block=bid, reverse=reverse)
        prefix = dict(**args, refs=block["fact_ids"])
        if not (index == 0 and start):
            cursor += text(
                bid + "_heading",
                block["title"],
                pad,
                cursor,
                span,
                body * 1.47,
                weight=700,
                role="heading",
                paint=gold if reverse else heading,
                **prefix,
            )
        cursor += text(bid + "_text", block["text"], pad, cursor, span, body, **prefix) + gap * 0.65
        if reverse and not links and len(nodes) <= 3:
            # A cutaway beside its annotations, instead of a second row of repeated cards.
            handoff = "failover" in (block["title"] + " " + block["text"]).lower() and any(
                n["icon"] == "database" for n in nodes
            )
            motif = "handoff" if handoff else nodes[0]["icon"]
            column = span * 0.36
            cursor += extra * 0.13
            first = cursor
            for i, node in enumerate(nodes):
                key = bid + "_node_" + node["id"]
                offset = pad + column + body
                label_w = span - column - body
                cursor += text(
                    key + "_label",
                    node["label"],
                    offset,
                    cursor,
                    label_w,
                    body * 1.06,
                    weight=700,
                    paint=accents[(i * 2) % 3],
                    refs=node["fact_ids"],
                    **args,
                )
                if node.get("caption"):
                    cursor += text(
                        key + "_caption",
                        node["caption"],
                        offset,
                        cursor,
                        label_w,
                        body,
                        refs=node["fact_ids"],
                        **args,
                    )
                cursor += gap * 0.4 + (extra * 0.37 / len(nodes) if i + 1 < len(nodes) else 0)
            dim = min(column, max(body * 6, (cursor - first) / 0.8))
            art(
                bid + "_detail",
                motif,
                pad + (column - dim) / 2,
                first + (cursor - first - dim * 0.8) / 2,
                dim,
                dim * 0.8,
                1,
                True,
            )
            cursor = max(cursor, first + dim * 0.8)
        else:
            col = span / len(nodes)
            centers = [pad + col * (i + 0.5) for i in range(len(nodes))]
            # Grow the artwork into the available space. Reserve enough room
            # between subjects for the widest arrow label.
            base_dim = min(
                col * 0.65, body * (4 if compact else 8 if wide and len(blocks) == 1 else 5.25), w * 0.18
            )
            text_space = max((len(edge["label"]) for edge in links), default=0) * body * 0.58
            dim = max(base_dim, min(col * 0.66, base_dim + extra * 0.72, (col - text_space - 1) / 0.8))
            cursor += extra * 0.10
            arrow_y = cursor + dim * 0.43
            lowest = cursor
            for i, node in enumerate(nodes):
                key = bid + "_node_" + node["id"]
                art(
                    key + "_art",
                    node["icon"],
                    centers[i] - dim / 2,
                    cursor,
                    dim,
                    dim * 0.8,
                    i + start + index,
                    reverse,
                )
                base = cursor + dim * 0.8 + gap * 0.25
                common = dict(
                    x=pad + i * col + gap / 2, width=col - gap, center=True, refs=node["fact_ids"], **args
                )
                base += text(key + "_label", node["label"], y=base, fs=body * 1.05, weight=700, **common)
                if node.get("caption"):
                    base += text(key + "_caption", node["caption"], y=base, fs=body, **common)
                lowest = max(lowest, base)
            for i, edge in enumerate(links):
                x1, x2 = centers[idx[edge["from"]]], centers[idx[edge["to"]]]
                sign = 1 if x2 > x1 else -1
                arrow(
                    bid + "_link_" + str(i),
                    edge,
                    x1 + sign * dim * 0.43,
                    x2 - sign * dim * 0.43,
                    arrow_y,
                    bid,
                    reverse,
                )
                # Resolve endpoints from editable labels in the transcript, including
                # after a revision. Never repeat a detached verb below the diagram.
                connector = items[-1]
                connector["endpoints"] = [
                    element_id(bid + "_node_" + edge[side] + "_label") for side in ("from", "to")
                ]
                if edge["label"]:
                    available = col - dim * 0.8
                    lines = wrapped(edge["label"], available, body)
                    require(
                        len(lines) * body * 1.4 + body * 0.25 <= dim * 0.43 + gap * 0.65,
                        "Shorten the arrow label.",
                    )
                    text(
                        bid + "_relationship_" + str(i),
                        edge["label"],
                        (x1 + x2 - available) / 2,
                        arrow_y - 0.25 * body - len(lines) * body * 1.4,
                        available,
                        body,
                        center=True,
                        weight=700,
                        refs=edge["fact_ids"],
                        **args,
                    )
                    connector["verb_id"] = reading[-1]
            cursor = lowest
        return cursor - top + inset

    # Measure each section independently, then distribute extra space without changing type.
    floor = y
    marks = len(items), len(reading)
    depths = [section(i, floor, 0) for i in range(len(blocks))]
    depths = [max(d, (d - 2.8 * body) / 0.77) if (i + start) % 2 else d for i, d in enumerate(depths)]
    del items[marks[0] :], reading[marks[1] :]
    slack = (bottom - y - sum(depths)) / len(depths)
    if slack < 0:
        raise TooDense("The print needs more room.")
    for i, depth in enumerate(depths):
        room = depth + slack
        used = section(i, y, room, slack)
        require(used <= room + 0.01, "Leave space around the illustration.")
        y += room
    text("sources", source, pad, bottom, span, foot, role="source")
    result = dict(
        id="scene_" + digest(items)[:20],
        width=w,
        height=h,
        unit=size["unit"],
        art_mode="technical",
        arrangement="infographic",
        visual_version=4,
        elements=items,
        reading_order=reading,
        art_regions=[],
        background=paper,
    )
    validate_project(
        {**project, "scene": result, "image_briefs": [], "attempts": [], "checks": [], "approval": None}
    )
    return result
