"""Native infographic art and routing without a provider or personal workspace."""

from copy import deepcopy

from helpers import Isolated
from runner import editorial, page_fit, print_art, scene, svg, technical, validation
from runner.contracts import Invalid
from runner.workspace import Store
from test_visual_pages import project


class TechnicalTests(Isolated):
    def setUp(self):
        super().setUp()
        self.store = Store.setup(self.workspace, data=self.data)
        self.p = project(self.store, "process", "poster")
        self.story = self.p["stories"][0]
        self.block = self.story["blocks"][0]
        self.nodes = self.block["visual"]["nodes"]
        self.nodes[1]["icon"] = "database"
        self.block["visual"]["links"][0]["label"] = "Watch"

    def test_local_art_has_native_arrows_and_editable_anchored_labels(self):
        self.assertFalse(editorial.eligible(self.p, self.story))
        self.assertEqual(technical.mode(self.p, self.story), "technical")
        before = deepcopy(self.story)
        for layout in (technical.plan(self.p), page_fit.shorter(self.p)):
            items = {e["id"]: e for e in layout["elements"]}
            self.assertEqual(items["frontispiece"]["motif"], "cluster")
            self.assertNotIn("b1_panel", items)
            link, label = items["b1_link_0"], items["b1_relationship_0"]
            self.assertEqual(link["fact_ids"], label["fact_ids"])
            self.assertEqual(label["text"], "Watch")
            x, y, w, h = label["bounds"]
            self.assertAlmostEqual(x + w / 2, sum(p[0] for p in link["points"]) / 2)
            self.assertLess(y + h, link["points"][0][1])
            self.assertFalse(layout["art_regions"])
            self.assertIn("Watch", svg.compose(self.store, {**self.p, "scene": layout}))
        self.assertEqual(self.story, before)

    def test_multipage_uses_section_headings_and_preserves_order(self):
        b = deepcopy(self.block)
        b.update(id="followup", title="Investigate changes")
        self.story["blocks"].append(b)
        self.p["scene"] = page_fit.multiple(self.p)
        text = svg.accessible_text(self.p)
        self.assertEqual(text.count("Watch"), 2)
        self.assertEqual(text.count("Collect events → Watch → Correlate events"), 2)
        self.assertEqual(text.count("Investigate changes"), 1)
        self.assertLess(text.index("Page 2 of 2"), text.index("Investigate changes"))
        self.assertTrue(
            all(any(e.get("motif") and e["page"] == i for e in self.p["scene"]["elements"]) for i in (1, 2))
        )
        self.assertEqual(text.count(self.story["takeaway"]), 1)

    def test_unrecognized_drawing_commands_are_refused(self):
        self.p["scene"] = technical.plan(self.p)
        next(e for e in self.p["scene"]["elements"] if e.get("motif"))["motif"] = "arbitrary"
        with self.assertRaises(Invalid):
            validation.validate_project(self.p)

    def test_brand_restrictions_and_fallback_for_non_adjacent_links(self):
        brand = self.p["brand"]
        brand["color_policy"] = {"strict": True}
        self.assertLessEqual(set(print_art.palette(brand)), set(brand["colors"].values()))
        self.block["visual"]["links"][0]["to"] = self.nodes[-1]["id"]
        self.p["scene"] = technical.plan(self.p)
        self.assertIn("Watch", svg.accessible_text(self.p))
        self.assertEqual(self.p["scene"]["visual_version"], 2)

    def test_explicit_color_roles_survive_key_sorting(self):
        brand = self.p["brand"]
        brand["colors"].update(accentGold="#FFC53F", accentCoral="#FF7051", accentAqua="#28D6B4")
        before = print_art.palette(brand)
        brand["colors"] = dict(sorted(brand["colors"].items()))
        self.assertEqual(before, print_art.palette(brand))
        self.assertEqual(before[2:5], ["#28D6B4", "#FF7051", "#FFC53F"])

    def test_measurements_select_native_data_route(self):
        self.block.update(kind="numbers", quantitative=True)
        self.assertEqual(technical.mode(self.p, self.story), "data")

    def test_recompose_saved_pages_atomically_from_story(self):
        from test_page_fit import crowded

        original = crowded(self.store, count=2)
        existing = scene.adopt_best(
            self.store, original["id"], expected_revision=original["revision"], art_mode="multipage"
        )
        result = scene.tall_poster(self.store, existing["id"], expected_revision=existing["revision"])
        self.assertEqual(result["stories"], existing["stories"])
        self.assertEqual(result["brief"], {**existing["brief"], "preset": "poster"})
        self.assertEqual(result["scene"]["height"], 2160)
        self.assertEqual(result["scene"]["art_mode"], "technical")
        self.assertFalse(result.get("stale"))
        self.assertFalse(result["approval"])
        with self.assertRaises(Invalid):
            scene.tall_poster(self.store, existing["id"], expected_revision=existing["revision"])
        self.assertEqual(result, self.store.read(existing["id"]))

    def test_stale_story_cannot_be_made_current_by_resizing(self):
        from test_page_fit import crowded

        p = crowded(self.store, count=2)
        p = scene.adopt_best(self.store, p["id"], expected_revision=p["revision"], art_mode="multipage")
        p = self.store.update(
            p["id"], {"brief": {**p["brief"], "purpose": "A different goal"}}, expected_revision=p["revision"]
        )
        with self.assertRaises(Invalid):
            scene.tall_poster(self.store, p["id"], expected_revision=p["revision"])
        self.assertEqual(p, self.store.read(p["id"]))
