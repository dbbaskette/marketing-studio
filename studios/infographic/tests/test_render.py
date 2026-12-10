import os
import base64
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from helpers import NATIVE
from graphics_fixtures import scene
from runner import render


class RenderValidationTests(unittest.TestCase):
    def test_scripts_links_styles_external_images_and_entities_are_refused(self):
        for content in ['<script>alert(1)</script>', '<foreignObject/>',
                        '<image href="https://example.invalid/image.png"/>',
                        '<text onclick="anything()">x</text>', '<rect style="fill:red"/>',
                        '<image href="data:image/png;base64,AAAA"/>']:
            with self.subTest(content=content), self.assertRaises(ValueError):
                render.safe_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 750">' + content + '</svg>')
        with self.assertRaises(ValueError):
            render.safe_svg('<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"/>')

    def test_a_page_is_parsed_once_and_sanitised_exactly_as_before(self):
        """The fonts, unnamed text and image references `document` needs come from the one
        parse that sanitises; XML parses are counted, not timed."""
        from unittest import mock
        from graphics_fixtures import png
        from runner.contracts import PRESETS
        ns = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 750">'
        image = '<image href="data:image/png;base64,' + base64.b64encode(png()).decode() + '"'
        accepted = [scene(kind, preset) for kind in ('comparison', 'process', 'concept') for preset in PRESETS]
        accepted += [ns + content + '</svg>' for content in (
            image + '/>', image + ' data-id="a"/>' + image + '/>', '<text>no font</text>', '<text font-family="">x</text>',
            '<text font-family="Arial">a &amp; b\n<tspan font-family="Other One" x="1">c</tspan></text>',
            '<g font-family="Arial"><text>x</text></g>', '<title>t</title><desc>d \u00e9 \u2603</desc>',
            '<defs><clipPath id="c1"><rect/></clipPath></defs><g clip-path="url(#c1)"/>',
            '<rect x="1&#10;2" aria-label="tab&#9;here &lt;&quot;"/>')]
        parse, parses = ET.fromstring, []

        def counted(text):
            parses.append(len(text))
            return parse(text)
        for text in accepted:
            with self.subTest(svg=text[:120]):
                # What the earlier four-parse `document` read, from the sanitised text itself.
                ET.register_namespace('', render.SVG)
                expected = ET.tostring(parse(text), encoding='unicode')
                again = list(parse(expected).iter())
                fonts = {e.get('font-family') for e in again if e.get('font-family')}
                unnamed = any(e.tag.endswith('}text') and not e.get('font-family') for e in again)
                references = [e.get('href') for e in again if e.tag.endswith('}image')]
                with mock.patch.object(ET, 'fromstring', counted):
                    del parses[:]
                    self.assertEqual(render.safe_svg(text), expected)
                    self.assertEqual(len(parses), 1)
                    self.assertEqual(render._sanitised(text), (expected, fonts, unnamed, references))
                    del parses[:]
                    try:
                        page = render.document(text, 'a4', ['Arial', 'Other One'])
                    except ValueError as failure:
                        self.assertTrue(unnamed)
                        self.assertEqual(str(failure), 'Every text block must declare its actual local font.')
                    else:
                        self.assertFalse(unnamed)
                        self.assertIn('</div>' + expected + '<pre id="metrics">', page)
                        self.assertEqual(page.count('<img alt="" src="data:image/png;base64,'), len(references))
                    self.assertEqual(len(parses), 1)
                if fonts:
                    with self.assertRaisesRegex(ValueError, 'Every scene font must be listed'):
                        render.document(text, 'a4', ['Unlisted'])
        refused = {
            '<script>alert(1)</script>': 'The SVG contains an unsupported element.',
            '<foreignObject/>': 'The SVG contains an unsupported element.',
            '<rect xmlns="urn:other"/>': 'The SVG contains an unsupported element.',
            '<image/>': 'Every SVG image needs an embedded reference.',
            '<image href="https://example.invalid/image.png"/>': 'Images must be embedded PNG or JPEG data.',
            '<rect href="data:image/png;base64,AAAA"/>': 'Images must be embedded PNG or JPEG data.',
            '<image href="data:image/png;base64,AAAA"/>': 'The image bytes do not match their declared type.',
            image.replace('image/png', 'image/jpeg') + '/>': 'The image bytes do not match their declared type.',
            '<text onclick="anything()">x</text>': 'The SVG contains an unsafe attribute or resource.',
            '<rect style="fill:red"/>': 'The SVG contains an unsafe attribute or resource.',
            '<rect fill="url(#x)"/>': 'The SVG contains an unsafe attribute or resource.',
            '<g clip-path="url(#nope)"/>': 'An artwork clip must name an existing internal clipping path.'}
        whole = {'<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"/>': 'The SVG must not contain declarations or external entities.',
                 '<?xml version="1.0"?>' + ns + '</svg>': 'The SVG must not contain declarations or external entities.',
                 '<svg': 'The SVG cannot be read.', '<g xmlns="http://www.w3.org/2000/svg"/>': 'Give one SVG document.',
                 '<svg xmlns="http://www.w3.org/2000/svg"/>': 'The SVG needs a finite positive page viewBox starting at zero.',
                 '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 x 10"/>': 'The SVG needs a finite page viewBox.',
                 '<svg xmlns="http://www.w3.org/2000/svg" viewBox="1 0 5 5"/>': 'The SVG needs a finite positive page viewBox starting at zero.',
                 5: 'The SVG exceeds the rendering limit.'}
        for text, message in [*((ns + content + '</svg>', message) for content, message in refused.items()), *whole.items()]:
            for call in (render.safe_svg, lambda value: render.document(value, 'a4', ['Arial'])):
                with self.subTest(svg=str(text)[:120]), self.assertRaises(ValueError) as caught:
                    call(text)
                self.assertEqual(str(caught.exception), message)

    def test_scene_fonts_and_presets_must_be_explicit(self):
        svg = scene('comparison', 'a4')
        ET.fromstring(render.safe_svg(svg))
        with self.assertRaises(ValueError):
            render.document(svg, 'a4', ['Unknown Font'])
        with self.assertRaises(ValueError):
            render.dimensions('unknown')
        with self.assertRaises(ValueError):
            render.safe_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 NaN 10"/>')

    def test_pdf_inspection_handles_nested_resource_dictionaries(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'generated.pdf'
            path.write_bytes(b'%PDF-1.7\n1 0 obj\n<</Type /Page /Resources <</Font <</F1 2 0 R>>>> /MediaBox [0 0 612 792]>>\nendobj\n')
            self.assertEqual(render.pdf_pages(path), [(612.0, 792.0)])


@unittest.skipUnless(os.environ.get('INFOGRAPHIC_STUDIO_TEST_RENDERER'),
                     'Supply an installed headless renderer explicitly for graphics acceptance.')
class InstalledRendererTests(unittest.TestCase):
    def test_an_embedded_image_that_cannot_decode_blocks_output(self):
        executable = Path(os.environ['INFOGRAPHIC_STUDIO_TEST_RENDERER'])
        # Valid PNG signature/dimensions with no encoded pixels: metadata is not
        # evidence that the browser can actually render the asset.
        from graphics_fixtures import png
        invalid = base64.b64encode(png()[:24]).decode()
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 750"><image x="10" y="10" width="20" height="20" href="data:image/png;base64,' + invalid + '"/></svg>'
        with tempfile.TemporaryDirectory(prefix='infographic-decode-test-') as folder:
            destination = Path(folder) / 'invalid'
            with self.assertRaisesRegex(ValueError, 'embedded image'):
                render.render(svg, preset='digital', fonts=['Arial'], executable=executable, destination=destination)
            self.assertFalse(destination.exists())

    def test_wrapped_text_spans_are_measured_without_shrinking(self):
        executable = Path(os.environ['INFOGRAPHIC_STUDIO_TEST_RENDERER'])
        svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 750">
<text x="40" y="100" font-family="Arial" font-size="24" data-id="wrapped" data-box="40 60 500 100">
<tspan x="40" dy="0">Synthetic first line</tspan><tspan x="40" dy="32">Synthetic second line</tspan></text></svg>'''
        with tempfile.TemporaryDirectory(prefix='infographic-wrap-test-') as folder:
            output = Path(folder) / 'wrapped'
            render.render(svg, preset='digital', fonts=['Arial'], executable=executable, destination=output)
            import json
            box = json.loads((output / 'measurements.json').read_text())['boxes'][0]
            self.assertGreater(box['height'], 32)
            self.assertIn('font-size="24"', (output / 'page.svg').read_text())

    def test_three_visual_forms_and_presets_have_exact_outputs_and_editable_text(self):
        executable = Path(os.environ['INFOGRAPHIC_STUDIO_TEST_RENDERER'])
        with tempfile.TemporaryDirectory(prefix='infographic-graphics-test-') as folder:
            for kind, preset in [('comparison', 'a4'), ('process', 'letter'), ('concept', 'digital')]:
                output = Path(folder) / preset
                result = render.render(scene(kind, preset), preset=preset, fonts=['Arial'],
                                       executable=executable, destination=output)
                self.assertEqual(render.png_size(output / 'page.png'),
                                 (result['width_px'], result['height_px']))
                self.assertEqual(len(render.pdf_pages(output / 'page.pdf')), 1)
                self.assertIn(b'/ToUnicode', (output / 'page.pdf').read_bytes())
                svg = ET.parse(output / 'page.svg')
                self.assertGreater(len(svg.findall('.//{http://www.w3.org/2000/svg}text')), 3)
                self.assertEqual(len(svg.findall('.//{http://www.w3.org/2000/svg}image')), 1)

    def test_missing_fonts_and_overflow_leave_no_published_output(self):
        executable = Path(os.environ['INFOGRAPHIC_STUDIO_TEST_RENDERER'])
        with tempfile.TemporaryDirectory(prefix='infographic-graphics-failure-') as folder:
            cases = [('font', scene('concept', 'digital').replace('Arial', 'DefinitelyMissingInfographicFont'),
                      ['DefinitelyMissingInfographicFont']),
                     ('overflow', scene('concept', 'digital').replace('Shared idea', 'A' * 150), ['Arial'])]
            for name, svg, fonts in cases:
                output = Path(folder) / name
                with self.subTest(name=name), self.assertRaises(ValueError):
                    render.render(svg, preset='digital', fonts=fonts,
                                  executable=executable, destination=output)
                self.assertFalse(output.exists())


class SafeProcessFailures(unittest.TestCase):
    def test_process_failure_and_timeout_are_fixed_categories_without_stderr(self):
        from unittest import mock
        import subprocess
        for timeout in (False, True):
            with self.subTest(timeout=timeout), tempfile.TemporaryDirectory() as directory:
                process = mock.Mock(pid=12345, returncode=1)
                process.communicate.side_effect = [subprocess.TimeoutExpired(['private-command'], 1), (b'', b'private stderr')] if timeout else None
                if not timeout: process.communicate.return_value = (b'', b'private stderr /machine/path')
                with mock.patch.object(render.subprocess, 'Popen', return_value=process), mock.patch.object(render.os, 'killpg'):
                    with self.assertRaises(render.RenderError) as stopped:
                        render._run(Path('/synthetic/renderer'), Path(directory), [], 1)
                self.assertEqual(stopped.exception.category, 'timeout' if timeout else 'renderer-unusable')
                self.assertNotIn('private', str(stopped.exception))
