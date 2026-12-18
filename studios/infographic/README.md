# Infographic Studio

Turn a process, comparison or set of measurements into an infographic. You choose the takeaway and the evidence, review an illustrated poster or edit a diagram, then download PNG, PDF, SVG or accessible text.

![Infographic Studio with a folded sheet showing a process diagram, a bar chart, and a ring chart.](docs/assets/infographic-studio-banner.jpg)

## Open Infographic Studio

From a Marketing Studio installation, this command opens the desk.

```sh
marketing-studio open infographic
```

For a first install, download the suite or Infographic Studio, unzip it, and run `bash install.sh` in the unpacked folder. Bring Git and a signed-in Codex or Claude Code assistant. For an independent installation, launch with `sh ~/.local/share/infographic-studio/studio`. Keep the terminal open and choose your work folder. A supported platform bundle includes the renderer used for the local preview. [Downloads](https://github.com/dbbaskette/marketing-studio/releases) · [Installation](../../docs/installation.md) · [Renderer guide](docs/rendering-decision.md)

## Your first infographic

Suppose you have an onboarding checklist and need a handout. Try *“Show new partners the steps from invitation to first login. Use the order and role names in this checklist. Make it fit on one printed page.”*

1. **Capture the information.** Choose **New infographic → Use my material**. Paste the checklist or upload it. You can also use CSV data, a public link, a Google Doc or Google Slides. Read the captured text before continuing.
2. **Pick the story.** Give the audience and takeaway. Open **Advanced · Story and wording** for required content, exact phrases or exclusions. New projects in the app start with a **Tall poster** (1200 × 2160). You can also choose A4, US Letter, digital portrait, widescreen 16:9 or a social size. **Find the story** proposes ways to use the evidence. Pick one with **Use this story**.
3. **Build the page.** Use **Edit story copy** to adjust wording locally alongside its supporting facts. For an assisted revision, choose a single block to keep its evidence and leave neighboring blocks intact, or **Whole story** to reconsider the evidence. Choose **Build page**, read the copy, confirm with **Create draft** and inspect the preview at its intended size. Choose **Revise poster** for a full-page illustration. A direct edit reuses the matching saved art direction when available. On an editable layout, use **Edit words** and **Update preview**. For a chart, check that its values, units and comparison period match your source.
4. **Approve what you see.** Open **Review page**, record your review and run the local checks. Resolve any findings, then choose **Approve revision N** to prepare files for that version. If preparation is interrupted, **Prepare approved files** retries it.
5. **Choose a file or destination.** Download a file for local use, or choose **Deliver approved page** for the available PDF and Google Doc delivery options.

### Starting with a topic

Enter a topic and choose **Start with a topic** to go straight to the audience and page. If you already have projects, choose **New infographic**, select **Research first** and continue. Choose **Save and set up research**. Add references or allow a web search. Only **Start research** launches the request.

Close the panel to return to the infographic. **View research** brings you back to the current stage, active agents and controls. **Pause** lets active work finish. **Resume research** and **Retry** use the original assistant. To switch assistants, choose **New research** after the run pauses or ends.

When the independent check finishes, choose **Review research**. **Preview** shows an excerpt without changing the infographic. **Use research** adds the checked material as a source and asks the assistant to suggest a story. You still choose which story to build.

For a Training Studio job aid, choose **Import selected studio material**, select the Training Studio materials folder, then select **One-page job aid** for the approved blueprint. The preview carries the approved steps, evidence and exceptions. Choose A4 or Letter and keep the accessible text alongside the print version.

## Choose what the image explains

Open **Build page**. Eligible explainers with short labels start with **Editable with illustration** when image generation is available. Check the provider and access status before creating a draft. To put the lettering inside the picture, choose **Editorial poster**. Long copy without a diagram can require this option. The image provider receives the copy and source names and draws the entire page. Review the account disclosure before choosing **Create draft**. Compare the printed words with **Original copy**, including any numbers or labels inside illustrations. Confirm the wording, sources and readability in **Review page** before approving. Assistant inspection can flag issues but cannot confirm the copy for you.

**Technical poster** draws editable illustrations and puts verbs beside the arrows they describe. Branching diagrams keep their full graph. **Data graphic** draws charts from your saved values. Both run on this computer without an image request.

Choose **Reading view** to read the saved export at normal text size. **Fit page** and **Actual pixels** bring the artwork back. Use **Edit words** to change a label and update the preview locally. Choose **Editable graphics** to build locally without image generation. Timelines, linked diagrams, measured charts and locked wording stay editable. Existing pages keep their saved layout.

For a saved multipage draft, choose **Make a tall poster** beside the page numbers. For other sizes, look under **Layout alternatives**. The new draft uses your saved story and needs fresh approval. Page-only edits and the previous artwork stay in History. If the full story cannot fit, the existing layout stays in place.

### If the story is too long

**Shorten the story** is the first choice. Infographic Studio tries tighter spacing at a readable size. If optional captions need to come out, you can review each cut before choosing **Create one-page draft**. The original story stays saved.

**Use multiple pages** keeps the full text and splits at section boundaries. You can also choose **Multiple pages** when building a story with two or more sections. Review each page before approval. Download the PDF for separate pages, or PNG or SVG for a continuous image. Google Docs delivery supports single pages.

Both options use local, editable graphics. Neither starts another assistant or image request.

For a short process, try a portrait page with two to four steps. Give each step a verb and one useful detail. At phone size, check that you can tell what the page teaches and where to look next. For a measured comparison, use the exact chart and verify the units and time period. [How Infographic Studio designs a page](docs/visual-design.md)

## Pick the right file

| Format | Use it for |
| --- | --- |
| **PNG** | A finished image for a website, post or slide |
| **PDF** | Printing or sharing with page breaks |
| **SVG** | Native labels and chart marks are editable. An editorial poster is one embedded image with a text description. |
| **Accessible text** | Reading or reusing the page’s information as text |

Optional artwork uses the provider in **Shared settings → Document graphics**. Codex drawing depends on your account and installed runtime. Gemini drawing uses the configured picture model and bills to your Gemini API key. [Provider setup](docs/provider-capabilities.md) · [Live acceptance and release status](../../docs/infographic-first-release-readiness.md)

<details>
<summary>See how a story becomes a preview and approved files</summary>

![Capture information, select a source-backed story and build a local preview.](docs/assets/infographic-studio-workflow-story.svg)

![Edit and preview a revision, record its review, run checks and prepare approved files.](docs/assets/infographic-studio-workflow-approve.svg)

</details>

[Work in chat](docs/conversation.md) · [Shared Document Library](../../docs/shared-setup.md#the-document-library) · [Preview and setup help](../../docs/installation.md) · [All studios](../../README.md)
