"""Editorial composition and the human copy check, with disposable artwork."""

import xml.etree.ElementTree as ET
from unittest.mock import Mock

from helpers import Isolated
from runner import api, editorial, image_brief, svg, visual_scene, stories
from runner.contracts import Invalid
from runner.images.base import result, save_asset
from test_authoring_contracts import direction
from test_desk_engine import fake_renderer
from test_visual_pages import project
from runner.engine import Engine
from runner.workspace import Store


class PosterTests(Isolated):
    def setUp(self):
        super().setUp()
        self.store = Store.setup(self.workspace, data=self.data)
        self.p = project(self.store, "concept", art=True)

    def test_full_page_prompt_preserves_all_copy_with_no_duplicate_text_layer(self):
        p = self.p
        story = p["stories"][0]
        story["qualifications"] = ["Applies only to this example."]
        story["blocks"][0]["visual"]["nodes"][0]["caption"] = "Read the supplied log."
        page = p["scene"] = visual_scene.plan(p, art_mode="editorial")
        self.assertEqual(
            page["art_regions"][0]["bounds"], [0, 0, page["width"], page["height"]]
        )
        brief = image_brief.make(p, direction(p))
        self.assertEqual(brief["compositor_text"], [])
        self.assertNotIn("Do not draw words", brief["prompt"])
        for value in [
            story["headline"],
            story["takeaway"],
            "Read the supplied log.",
            story["qualifications"][0],
            page["source_line"],
        ]:
            self.assertIn(value, brief["prompt"])
            self.assertIn(value, svg.accessible_text(p))
        self.assertFalse(
            ET.fromstring(svg.compose(self.store, p)).findall(".//{*}text")
        )

    def test_precision_and_relationships_are_never_rasterized(self):
        for kind in ("timeline", "process"):
            p = project(self.store, kind)
            self.assertFalse(editorial.eligible(p, p["stories"][0]))
        p = self.p
        block = p["stories"][0]["blocks"][0]
        block["kind"] = "numbers"
        with self.assertRaises(Invalid):
            visual_scene.plan(p, art_mode="editorial")
        block["kind"] = "concept"
        p["brief"]["locked_words"] = ["Collect events"]
        with self.assertRaises(Invalid):
            visual_scene.plan(p, art_mode="editorial")
        self.assertFalse(visual_scene.plan(p, art_mode="diagram")["art_regions"])

    def test_poster_default_requires_revision_bound_human_copy_confirmation(self):
        p = self.p
        ident = p["id"]
        saved = self.store.read(ident)
        saved = stories.adopt(
            self.store, ident, p["stories"], expected_revision=saved["revision"]
        )
        saved = stories.select(
            self.store, ident, "s1", expected_revision=saved["revision"]
        )
        assistant = Mock()
        assistant.art_direction.side_effect = direction

        class Adapter:
            def __init__(self, folder):
                self.folder = folder

            def generate(self, *, attempt_id, brief):
                output = self.folder / "poster"
                fake_renderer(
                    "<svg/>",
                    preset="digital",
                    fonts=[],
                    executable=None,
                    destination=output,
                )
                return result(
                    "codex",
                    "generate",
                    attempt_id,
                    state="complete",
                    assets=[
                        save_asset(
                            self.folder, (output / "page.png").read_bytes(), "image/png"
                        )
                    ],
                )

        engine = Engine(
            self.store,
            renderer=fake_renderer,
            adapters={"codex": Adapter},
            assistant=assistant,
        )
        engine.configuration = {"image_provider": "codex"}
        draft = engine.build(
            ident, expected_revision=saved["revision"], request_id="testposter"
        )
        p = self.store.read(ident)
        self.assertEqual(p["scene"]["art_mode"], "editorial")
        self.assertEqual(len(p["scene"]["elements"]), 1)
        self.assertEqual(p["scene"]["elements"][0]["kind"], "artwork")
        request = dict(
            action="review",
            id=ident,
            expected_revision=p["revision"],
            export_id=draft["id"],
            observations=["Checked the rendered page."],
            then_check=True,
        )
        with self.assertRaisesRegex(Invalid, "Compare the printed words"):
            api.action(engine, request)
        checked = api.action(engine, dict(request, copy_checked=True))
        self.assertTrue(
            all(c["status"] == "passed" for c in checked["checks"]), checked
        )
        self.assertTrue(engine.inspect(ident)["review_checked"])
        self.assertIsNone(self.store.read(ident)["approval"])
        assistant.art_direction.assert_called_once()
