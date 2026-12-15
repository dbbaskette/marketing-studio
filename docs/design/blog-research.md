# Blog Studio research and drafting

The first deliverable for a new post is editable writing. An existing manuscript
opens intact. Research is optional. It never grants permission to publish, rewrite
a draft or send changes to Google Docs.

## Paths

| Author's choice | Before the desk opens | On the desk |
| --- | --- | --- |
| Research off | Outline and draft from the brief and supplied material | Edit immediately |
| Draft, then check | Same writing steps, with gaps for unsupported details | Check claims against selected material and permitted pages. Review passages and decide each proposed change. |
| Research first | Plan, collect evidence in parallel, combine and independently check, then write | Use the reviewed bundle for the outline and draft |
| Existing draft | Import once | Proofread, check facts against sources, or leave as written |

A supplied outline can skip outlining. Outline-only jobs and solution briefs keep
their existing sequence. The browser chooses draft-first for new researched posts.
Existing saved runs and callers that omit the workflow keep their original order.
A stopped research-first post may explicitly switch to drafting and checking
without deleting the pending evidence or treating it as approved.

## Implementation and checks

1. Preserve the execution settings and input snapshot across the queue. Exercise
   the actual desk route with a synthetic assistant and the installed helper.
2. Finish the writing start before queuing a separate, suggestion-only claim check.
   Keep one writer per blog, allow the person to edit during the check, and reject
   stale replacements. Keep the initial draft available through errors and Stop.
3. Use a short discovery request only when the author allows external search.
   Fetch independent pages concurrently within the saved scope, bound the excerpts,
   and require exact passages for new source-backed verdicts. Never promote these
   checks to a fully reviewed research bundle.
4. Exercise topic, supplied outline, existing draft, restricted search, retries,
   duplicate submissions, ownership, failure and Google Doc regression paths.
   Measure calls before the draft separately from checks after it opens.

A full report is useful for an evidence-led article. Making it a prerequisite for
every draft makes report wording and formatting failures block all writing. Running
two independent writers at once would also risk overwriting edits. The separate
check uses the existing finishing queue and never rewrites the manuscript itself.
