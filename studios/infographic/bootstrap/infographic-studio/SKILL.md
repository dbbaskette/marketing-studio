---
name: infographic-studio
description: Turn supplied documents, Google Docs, reviewed research or explicitly selected CSV into a branded infographic; suggest a story, compose editable labels and charts with explanatory artwork, inspect actual pixels, revise, approve and export PNG, PDF, SVG and accessible text.
---

# Infographic Studio

Use the native editing desk, from this conversation or its browser UI. Keep content
outside the application/skill directory. A pasted link is a reference until the user explicitly requests its read/import.
Preview supplied files or permissioned Google Docs/public pages before capture. Never
install software, conduct public research, deliver to Google or share team content implicitly.

Find `runner/studio.py` beside this installed SKILL.md; in a source checkout it is
`../../runner/studio.py`. Use Python 3.11+. `--help`, `status`, `inspect ID`,
`history ID`, `computer` and `csv-preview --file FILE` are read-only and start no
provider. `setup --workspace ABSOLUTE_EMPTY_FOLDER` or `serve --open` explicitly
sets up a missing local workspace. Existing workspaces are preserved. Google delivery, reviewed research and selected studio/team handoffs are explicit native
actions documented in the conversation reference. Keep source permissions and privacy.

Read `docs/conversation.md` beside an installed skill (or `../../docs/conversation.md`
in a checkout) for exact action schemas and a synthetic journey. Read only the
reference needed for the current stage. In a conversation, author located facts,
stories and art direction directly; do not launch the page's planning assistant again
for work you are already doing.

Desk operations are the checked way to save that work. `desk show ID` reads the desk
and lists the targets you may write (`facts`, `stories`, `story:<id>`,
`art-direction`) and what is out of date. `desk context ID --target TARGET` gives the exact
inputs, the native instructions and an `expected_basis`. Write the payload it names,
then `desk submit ID --file JSON` with {"kind", "target", "expected_basis",
"payload"}. A changed infographic refuses the save: read context again. Saving never
approves, chooses a story, builds, delivers or starts a provider, and never keeps
out-of-date work as it is: only the person does that, on the page. Long page actions
(finding the story, building, artwork, approval, review, export, delivery) run in the
background; the page shows their progress, with Stop where stopping leaves nothing
half-done.

1. Offer Paste, Upload files, Google Doc/public page, selected studio material, or
   documents the person chooses from the shared Document Library (`library-browse`,
   then `library`; never choose for them).
   Review readable coverage and acknowledge extraction gaps before importing. Capture audience, desired takeaway, must-show ideas, locked
   wording, exclusions and the page size: A4, Letter or digital portrait, or widescreen
   16:9 or social landscape. Preview CSV and ask
   for exact rows/columns/types/units before capture; never infer numeric types.
2. Choose direct (one user-directed story), suggest (one to three distinct stories)
   or hybrid (preserve every must-show idea). Extract only located supplied claims;
   record unknown period, units, denominator or conditions. Label supplied assertions
   as supplied, not independently corroborated. Block misleading comparisons.
3. Save facts/stories as native actions and select a story. Pin the explicitly chosen
   installed brand's non-slide contract; do not invent an organization or logo.
4. Prefer `--preset poster` for a continuous vertical explanation.
   Default to `--art-mode editorial` for eligible explainers. Direct one connected
   visual metaphor with expressive type, open space and useful captions. The image
   provider receives the entire copy and source names. Respect requests for no art.
   Encourage artistic freedom with color and medium within the brand palette.
   Use `--art-mode technical` for editable diagrams and `--art-mode data` for measured
   charts. Put precise verbs beside arrows. Use `--art-mode diagram` for plain local
   graphics or `--art-mode illustrated` for
   separate artwork and labels. Keep charts, timelines, explicit links and locked
   wording editable. Never generate a substitute for an exact chart.
   If the story is too long, start with the local `fit-story` action. Show any
   proposed cuts before building with `--art-mode shorten`. Offer `--art-mode multipage`
   to keep whole sections on separate PDF pages. Both preserve the original story
   and use local graphics. Review every page. Google Docs requires a single page.
5. Before an image action, run `computer` and disclose the image provider, any
   configured model and the account usage. Document graphics overrides the
   default (Codex draws for Codex, Gemini for Claude Code). Never guess a price,
   silently switch providers or retry uncertain work. Check recovery after interruption.
6. Render the actual page, inspect its PNG and original artwork at intended size,
   check the main idea and reading order at thumbnail size, then record located observations and specific corrections. Generation is not visual
   verification. Focused edits name one text element or preserve the original image
   as a reference. Never treat an older preview as the current revision.
   For editorial posters, have the creator compare the printed copy and sources
   with the transcript. Only their confirmation permits `review --copy-checked`.
7. Run checks and present the actual current page. Only the user can authorize the
   `approve` action; don't approve because a tool or assistant says it looks correct.
   Approval binds the exact revision, scene and input hashes. Edits/restores clear it;
   a title-only rename carries it to the renamed revision. Any other brief or source
   change keeps the facts, story, page and artwork, marks them out of date and clears
   the approval; say so and ask first. The person then updates each part or keeps it as
   it is; approval, export and delivery wait until nothing is out of date.
8. Export approved PNG/PDF/SVG/accessible text, or an explicitly labeled
   draft. Editorial SVG embeds one raster poster. Native labels and charts stay editable. State
   the font portability limitation. Offer PDF, a new Google Doc, or both after explicit
   delivery authorization. Google Docs contain the approved page raster plus editable text
   and source notes; inspect conversion in Docs. Never overwrite the supplied source.
   Reconcile uncertain delivery intents read-only; never resubmit blindly. Team sharing
   needs the exact selected inventory and separate private-source/art confirmation.
   Approved files are kept in the local Document Library automatically; report a
   `library` failure and offer `library-keep`, which never renders or delivers again.

Preserve all existing content on failures. Never replay running/unknown image intents.
Reopening is read-only; cancellation revokes adoption and does not promise remote
billing cancellation. Layout/image repairs share at most two automatic attempts;
manual revision and a smaller story remain available after that budget is exhausted.
Live provider and owner illustration acceptance are separate from offline tests.
