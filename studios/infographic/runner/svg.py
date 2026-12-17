"""Compose safe editable SVG. Generated artwork remains explicitly raster."""
from __future__ import annotations

import base64
import math
import xml.etree.ElementTree as ET

from . import render, sources
from .validation import require

NS = render.SVG
ET.register_namespace('', NS)


def compose(store, project: dict, *, draft=False) -> str:
    scene = project['scene']
    require(scene is not None, 'Plan the scene before rendering it.')
    root = ET.Element('{' + NS + '}svg', {'viewBox': f'0 0 {scene["width"]} {scene["height"]}',
                      'role': 'img', 'aria-label': project['brief']['title']})
    ET.SubElement(root, 'title').text = project['brief']['title']
    editorial_page = scene.get('art_mode') == 'editorial'
    ET.SubElement(root, 'desc').text = (scene['transcript'] + '\n' + scene['source_line'] if editorial_page else
        'Multipage infographic. Each section remains editable.' if scene.get('page_count') else
        'Single-page infographic. Text, diagrams, pictograms and chart marks are editable; embedded artwork is raster.')
    ET.SubElement(root, 'rect', {'width': str(scene['width']), 'height': str(scene['height']), 'fill': scene['background']})
    for element in scene['elements']:
        x, y, width, height = element['bounds']
        common = {'id': element['id'], 'data-id': element['id'],
                  'data-box': ' '.join(str(v) for v in element['bounds'])}
        if element['kind'] == 'text':
            if element.get('centered'):
                x += width / 2
                common['text-anchor'] = 'middle'
            attrs = {**common, 'x': str(x), 'y': str(y + element['font_size']),
                     'font-family': element['font'], 'font-size': str(element['font_size']), 'fill': element['color'],
                     'font-weight': str(element.get('weight', 400)), 'aria-label': element['text']}
            node = ET.SubElement(root, 'text', attrs)
            for index, line in enumerate(element['lines']):
                ET.SubElement(node, 'tspan', {'x': str(x), 'y': str(y + element['font_size'] * (1 + 1.4 * index))}).text = line
        elif element['kind'] == 'chart':
            group = ET.SubElement(root, 'g', common)
            if element.get('visual'):
                from .native_charts import draw
                draw(group, element, project['brand']['colors'])
                continue
            values, size = element['values'], element['font_size']
            maximum = 1 if element['form'] == 'numbers' else sum(values) if element['form'] == 'parts' else max(values)
            # All-zero data has no positive extent. Show its exact zero labels
            # with zero-length marks, never inventing a positive measurement.
            maximum = maximum or 1
            row_height = height / len(values)
            offset = 0
            for i, (label, value) in enumerate(zip(element['labels'], values)):
                literal = element.get('display_values', [str(v) for v in values])[i]
                wording = f'{label}: {literal} {element["unit"]}'
                require(len(wording) * size * .58 <= width, 'A numeric label will not fit legibly. Edit the label or widen its region.')
                if element['form'] == 'parts':
                    # Shared whole, labeled segments, exact values. Never infer a
                    # percentage or a source total from the width of an image.
                    length = width * value / maximum
                    roles = ['headingPrimary', 'inkDeep', 'accentAqua', 'accentPurple', 'accentAzure']
                    colors = project['brand']['colors']
                    fill = colors.get(roles[i % len(roles)], element['color'])
                    ET.SubElement(group, 'rect', {'x': str(x + offset), 'y': str(y + size * .2),
                        'width': str(length), 'height': str(size * .6), 'fill': fill,
                        'stroke': scene['background'], 'stroke-width': '1'})
                    offset += length
                    label_y = y + size * 2 + i * (height - size * 2) / len(values)
                else:
                    label_y = y + row_height * i + size
                text = ET.SubElement(group, 'text', {'x': str(x), 'y': str(label_y),
                         'font-family': element['font'], 'font-size': str(size), 'fill': project['brand']['colors']['inkPrimary']})
                text.text = label if element['form'] == 'numbers' else wording
                if element['form'] == 'numbers':
                    # The exact value is a callout, rather than a length-encoded bar.
                    ET.SubElement(group, 'text', {'x': str(x), 'y': str(label_y + size * 1.45),
                        'font-family': element['font'], 'font-size': str(size * 1.2),
                        'fill': element['color']}).text = literal + ' ' + element['unit']
                    continue
                if element['form'] == 'parts':
                    continue
                ET.SubElement(group, 'rect', {'x': str(x), 'y': str(y + row_height * i + size * 1.35),
                              'width': str(width * value / maximum), 'height': str(size * .5), 'fill': element['color']})
        elif element['kind'] == 'artwork':
            mime, raw = store.read_asset(project['id'], element['asset_id'])
            attrs = {**common, 'x': str(x), 'y': str(y), 'width': str(width), 'height': str(height),
                          'href': 'data:' + mime + ';base64,' + base64.b64encode(raw).decode(),
                          'preserveAspectRatio': 'xMidYMid meet', 'aria-label': element.get('alt', 'Illustrative artwork')}
            if scene.get('visual_version'):
                ident = 'art_clip_' + element['id']
                clip = ET.SubElement(ET.SubElement(root, 'defs'), 'clipPath', {'id': ident})
                for region in scene['art_regions']:
                    rx, ry, rw, rh = region['bounds']
                    ET.SubElement(clip, 'rect', {'x':str(rx),'y':str(ry),'width':str(rw),'height':str(rh)})
                attrs['clip-path'] = 'url(#' + ident + ')'
            ET.SubElement(root, 'image', attrs)
        elif element['kind'] == 'connector':
            points = element.get('points', [[x, y], [x + width, y + height]])
            group = ET.SubElement(root, 'g', common)
            ET.SubElement(group, 'polyline', {'points': ' '.join(f'{a},{b}' for a, b in points),
                'fill': 'none', 'stroke': element['color'], 'stroke-width': str(element.get('stroke_width', 1))})
            if element.get('arrow'):
                (ax, ay), (bx, by) = points[-2:]
                angle = math.atan2(by - ay, bx - ax)
                size = element.get('arrow_size', 6)
                back = (bx - math.cos(angle) * size, by - math.sin(angle) * size)
                corners = [(bx, by), (back[0] - math.sin(angle) * size * .45, back[1] + math.cos(angle) * size * .45),
                           (back[0] + math.sin(angle) * size * .45, back[1] - math.cos(angle) * size * .45)]
                ET.SubElement(group, 'polygon', {'points': ' '.join(f'{a},{b}' for a, b in corners), 'fill': element['color']})
        elif element['kind'] == 'shape':
            from .pictograms import PATHS, draw
            if element.get('motif'):
                from . import print_art
                group = ET.SubElement(root, 'g', common)
                print_art.draw(group, element, project['brand'])
            elif element.get('glyph') in PATHS:
                group = ET.SubElement(root, 'g', common)
                ET.SubElement(group, 'title').text = element.get('alt', 'Illustrative ' + element['glyph'] + ' symbol')
                draw(group, NS, element['glyph'], element['bounds'], element['color'])
            else:
                attrs = {**common, 'x': str(x), 'y': str(y), 'width': str(width), 'height': str(height),
                         'fill': element['color'], 'rx': str(element.get('radius', 0))}
                if element.get('outline'):
                    attrs.update(stroke=element['outline'], **{'stroke-width': '1'})
                ET.SubElement(root, 'rect', attrs)
    count = scene.get('page_count', 1)
    for page in range(1, count + 1):
        if not draft and count == 1:
            break
        footer = ('DRAFT — not approved' if draft else '')
        if count > 1:
            footer += (' · ' if draft else '') + f'Page {page} of {count}'
        ET.SubElement(root, 'text', {'x': '8', 'y': str(scene['height'] * page / count - 8),
                      'font-family': project['brand']['font'], 'font-size': '18' if scene['unit'] == 'px' else '9',
                      'fill': project['brand']['colors']['inkPrimary']}).text = footer
    return render.safe_svg(ET.tostring(root, encoding='unicode'))


def accessible_text(project: dict, *, draft=False) -> str:
    scene = project['scene']
    require(scene is not None, 'There is no scene to describe.')
    elements = {element['id']: element for element in scene['elements']}
    regions = {region['id']: region for region in scene.get('art_regions', [])}
    output = [project['brief']['title'], 'DRAFT — not approved' if draft else 'Approved infographic', '']
    if scene.get('art_mode') == 'editorial':
        output.extend([scene['transcript'], '', scene['source_line'], ''])
    arrow_labels = {e['verb_id'] for e in elements.values() if 'verb_id' in e}
    page = None
    for key in scene['reading_order']:
        if key in arrow_labels:
            continue
        item = elements.get(key)
        if item is None:
            if key in regions:
                output.append('Illustration: ' + regions[key]['role'])
            continue
        if item.get('page') != page:
            page = item['page']
            output.append(f"Page {page} of {scene['page_count']}")
        if item['kind'] == 'text':
            output.append(item['text'])
        elif item['kind'] == 'chart':
            output.append('Exact numeric callouts' if item['form'] == 'numbers' else 'Chart: zero baseline; ' + item['form'])
            output.extend(f'{label}: {value} {item["unit"]}' for label, value in zip(item['labels'], item.get('display_values', item['values'])))
        elif item['kind'] == 'artwork':
            output.append('Raster illustration: ' + item.get('alt', 'Artwork'))
        elif item['kind'] == 'connector':
            if 'endpoints' in item:
                left, right = (elements[k]['text'] for k in item['endpoints'])
                verb = elements[item['verb_id']]['text'] + ' → ' if 'verb_id' in item else ''
                output.append(left + ' → ' + verb + right)
            else:
                output.append('Relationship: ' + item.get('meaning', 'Conceptual connection, not a measured quantity.'))
        output.append('')
    output.extend(['Source identities (supplied, not independently corroborated):',
                   *[s.get('name', s['id']) + ' — SHA256 ' + s['sha256'] for s in project['sources']]])
    return '\n'.join(output) + '\n'
