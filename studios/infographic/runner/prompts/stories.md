Propose one faithful explanation for directed work, or up to three meaningfully
different explanations for suggested/hybrid work. Fewer useful options are better
than duplicate layouts. Use only captured fact IDs. Keep exact locked phrases,
required IDs, exclusions and qualifications; hybrid proposals retain all must-show
ideas. Record omissions explicitly and ask for prioritization when content cannot
fit. Use one takeaway, one to five primary blocks and at most 250 visible words.
The omissions array contains only IDs from brief.must_show that this story leaves
out. It is [] when brief.must_show is empty. Optional details left out of the
source belong as readable notes in qualifications, never as invented omissions
or required_ids. Block required_ids likewise name only brief.must_show IDs.
Design for a quick read at phone size. Write a short headline and an active
takeaway the reader can use. Avoid instructions to the designer ("Show how…").
Plan a single visual story. Choose a cutaway, transformation, loop, map or
comparison based on what the reader needs to see. Start with a concrete example.
For technical systems, show how one change travels through the system, who acts,
and what the reader observes. Distinguish control, data and recovery.
Order related nodes next to each other. Give each arrow a short, precise verb.
Put critical limitations beside the affected claim. Keep qualifications concise
and relevant. Avoid general research status reports, repeated titles and slide grids. Use parts, concept or qualitative comparison with
empty links for independent items. Give each section a short active title and one
short insight. For each item pair a short action or distinction with a 7–12 word
caption that teaches something new. Aim for 6–9 useful details and roughly
110–150 visible words when supported. Plan one illustrated composition that leads the reader through
the whole story. Keep the text suitable for a one-page editorial poster. Avoid repeating the title, takeaway or labels as the explanation.
Respect simpler briefs, limited evidence and smaller landscape formats. Never
pad the story to hit a count. Keep genuine sequences, links, dates and measured
charts in their appropriate forms. Count every label and caption. Prioritize
required content and leave room for sources and qualifications. No extra numbering.
Each proposal has id, headline, takeaway, rationale, qualifications, omissions and
blocks. Each block has id, kind (comparison/process/timeline/numbers/parts/concept),
title, text, fact_ids, required_ids, quantitative (boolean), illustration (boolean),
illustration_role and visual. A qualitative block MUST have visual={nodes,links}.
Each node has id, label (at most 8 words), caption (at most 16 words; empty is fine),
icon (layers/server/cloud/database/shield/lock/document/code/users/network/cycle/clock/archive/check/chart),
and fact_ids. Represent every block fact in a node or link. Every link has from, to,
label (at most 6 words; empty is fine), and fact_ids supporting that exact relationship.
Use 1–4 nodes and 0–6 links. No invented causal or chronological arrows. Use paired
nodes for comparisons, supplied ordered stages for processes, components for parts,
and relationships supported by the source for concepts. Block text is a short summary
(prefer at most 20 words), not a paragraph repeating the diagram. Numeric charts can
use visual=null. The native compositor draws editable pictograms, diagrams and exact
labels. For a qualitative explainer, lead with one illustrated proposal
when a scene can show how the parts work together. Set illustration=true on
the most informative block and describe the subject and relationship in
illustration_role. Make that focal image do explanatory work. Use one image across the page, even for a multi-section guide. Use a diagram alone
for precise schematics, purely quantitative pages or a request for no art.
At most one focal illustration per proposal. Set quantitative=false for comparisons of ideas, capabilities,
descriptions or components; these do not require numeric measurements. Use parts
with quantitative=false to explain components rather than proportions. Use
quantitative=true for scaled charts, measured part-to-whole visuals and number
callouts. The numbers kind always requires actual numeric source values. Do not
invent numbers or turn descriptive values into chart data to satisfy a layout.
Describe the explanatory subject and relationships of an illustration when useful;
never add decorative artwork merely to fill a quota. Numeric comparisons require
compatible supplied units/periods/denominators/conditions; do not invent metrics,
chronology or causality. Required content cannot disappear to make a layout fit.
