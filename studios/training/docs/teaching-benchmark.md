# Compare two Training Studio versions

## Guide and lesson review

Compare the same subject for two audiences. For example, ask an operator to diagnose
a failed rollout, then ask a customer advisor to decide when to recommend one.
Keep the brief, time limit, sources, model, effort and audience identical within
each baseline and candidate pair. First score the proposed outlines before edits.
Then repeat with the same approved lessons on each version to isolate writing quality.
Stop at the approved guide unless comparing slide text. Request text separately
and stop before design for that comparison.

Blind the reviewer to version. Score each lesson from 0 to 2 using the scale below.
Check whether the lesson serves the audience's task, respects exclusions and time,
models a realistic example, explains a likely mistake, gives the learner a different
case to try and provides an observable success criterion with a reasoned answer.
Record the exact off-topic passage or missing step. Trace claims to the saved sources.
Report any unsupported action or advice separately, even if the total improves.

For each pair record elapsed time from Start to editable outline, first readable
lesson, completed guide and editable slide text. Log time waiting for the creator
separately. A list of findings alone does not count as a lesson. Track failed and
unfinished cases, retries, input and output tokens, and cost per approved lesson.
Report sample size, median and p90 for each milestone, with missing provider data
marked unknown. The target is to halve median time to the first lesson without
losing evidence coverage or teaching quality. Scripted fixtures measure workflow
behavior only.

## Full deck comparison

Use the first complete deck from each version. Keep all run data outside this repository. This exercise has a 20-minute canary decision workshop and a hands-on Git procedure. The canary benchmark uses the original two saved text snapshots of the [deployment guide](https://docs.cloudfoundry.org/devguide/deploy-apps/rolling-deploy.html) and [health checks guide](https://docs.cloudfoundry.org/devguide/deploy-apps/healthchecks.html). Reuse identical snapshots across both versions. The Git case creates its own sources and verifies its predicted commit in a disposable repository.

From Training Studio, prepare the inputs once per case. Supply the model, reasoning effort and brand actually selected for the paired runs.

```sh
python3 scripts/evaluation/teaching.py prepare canary /tmp/canary-input --model MODEL --effort EFFORT --brand BRAND --source deployments.txt --source health.txt
python3 scripts/evaluation/teaching.py prepare git /tmp/git-input --model MODEL --effort EFFORT --brand BRAND
```

For each pair, give both versions the same intake, source files, approved outline and settings. Record studio and companion revisions, actual model, optional seed if available, elapsed time, and any interruptions separately. Keep evaluation questions and answer keys outside the generator's inputs. Save the two first exports as BASE/deck.pptx and NEXT/deck.pptx in separate copies of the prepared input directory. Save the approved outline object (sections and objectives, without run IDs or approval timestamps) as approved-outline.json in each. The comparison checks the actual source snapshots, intake, controls and approved outlines. Record any deviations and start a separate comparison if inputs differ. Generating real decks is an operator-run evaluation. Ordinary CI uses disposable fixtures and starts no providers.

```sh
python3 scripts/evaluation/teaching.py blind BASE NEXT /tmp/teaching-pair
python3 scripts/evaluation/teaching.py compare /tmp/teaching-pair
```

Between those commands give a reviewer only the review directory and the source snapshots. Ask them to view each deck with its embedded speaker notes, trace each observation to its owner, and rehearse every demo and exercise with the supplied materials. Record elapsed teaching, practice and debrief time, missing props, answer leaks and consequential errors. In scores.json score each dimension 0 (missing or misleading), 1 (requires instructor repair), or 2 (usable as supplied). Cite slides, notes or a specific omission in every row. A wrong operational action is a release concern even with a high total. The comparison reveals identities after scoring and reports each dimension.

For a learner pilot, have an instructor deliver the class with the supplied materials. Give learners the held-out transfer question before showing its answer. Score one point each for a defensible action or command, an observation from the case, and a condition that changes the action. Record counts, time, unexpected help and sample size separately from the deck review. Use the same conditions for both versions. Record “not observed” until an instructor or learner actually participates.

## Course workflow benchmark

With the disposable research helper described in the [suite test guide](../../../docs/testing.md), run `python3 scripts/evaluation/course_flow.py` from Training Studio. It plays the previous and Auto routes on the same scripted three-lesson input for Postgres basics, Continuous Security, SLSA Level 3 and a Tanzu Postgres comparison. Each pair uses the same synthetic evidence. It exercises routing, job counts and local processing. Prompt characters exclude tool calls and responses. These numbers cannot predict provider latency, billing or subject accuracy.

For an authorized live comparison, use matching model, effort, allowed sources and outline. Time from submission to outline and from approval to first readable lesson and guide separately. Record time to slide text from that request. Record actual tokens when reported. Check for a working example with an observable result, a different exercise with a reasoned answer, source support for commands and qualifications, and zero unrequested advanced topics. The targets for introductory courses are an outline in a minute, a readable lesson within 90 seconds of approval, a guide within five minutes, and slide text within three minutes of requesting it. Report missing measurements as unknown.
