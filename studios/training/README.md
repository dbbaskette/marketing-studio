# Training Studio

**Start with one thing a learner should be able to do.** Build a guide around that task, try the exercises as a learner and decide whether you need slides, practice or a reference brief.

![Training Studio with a spiral workbook, practice cards, and a pencil.](docs/assets/training-studio-banner.jpg)

## Open Training Studio

From a Marketing Studio installation, this command opens the desk.

```sh
marketing-studio open training
```

For a first install, download the suite or Training Studio, unzip it, and run `bash install.sh` in the unpacked folder. Bring Git and a signed-in Codex or Claude Code assistant. For an independent installation, launch with `sh ~/.local/share/training-studio/studio`. Keep the terminal open and choose your work folder. Training uses Harness Research. If you request a deck, you’ll also need Harness Slides and your brand. [Downloads](https://github.com/dbbaskette/marketing-studio/releases) · [Install and check requirements](../../docs/installation.md)

## Your first training

Type a topic like **Postgres basics** and choose **New training**. The title follows your topic. Confirm the audience or change it from beginners. Open **Advanced · Title, time and purpose** to rename the training or change the 30-minute target. **Advanced · Research** lets you add questions or adjust depth. Review the level (101 by default) and materials before creating the outline. You can also describe a specific task.

> Teach new support engineers when to escalate a ticket. They know the ticketing system. Use the escalation policy and handoff template for a 25-minute workshop. Show one worked ticket, then give them a different ticket to try.

### 1. Shape the lesson

Choose **Guide first** and add the policy and template under **Sources and questions**. Turn on web search only if you want research beyond those documents. For a local worksheet without references, choose **Download an outline worksheet**.

Under **Review your plan**, the default is one introductory learner guide. Open **Learning level** to change the depth or **Materials, slides & Yoodli** to plan other formats. Choose **Create outline** for an editable lesson list. Detailed research waits for approval.

Check the outline against the goal. Does it teach the engineer how to decide, or just list ticket types? Expand a lesson to edit the outcome, minutes, practice task and success criterion. **Save outline** keeps those changes locally. Choose **Approve outline & research** when the scope is right.

### 2. Read early and check the evidence

**Auto** chooses Essential for an introduction, Standard for procedures and requirements, and Deep for comparisons or multiple levels. You can override depth for a single level. With web access enabled, the outline can draw on up to two public pages.

For Essential and Standard, each lesson appears with a worked example and a practice question. Choose **Edit lesson** while other lessons are being written. The independent reviewer checks the original text. Review your edits in the finished guide. Deep keeps separate research and writing stages. Expand **Lesson sources** to inspect the supporting material. If the independent check flags a passage, decide whether to include it, add a warning or exclude it. Save your choices, then continue.

For a change of state, use **Edit lesson → Add a before-and-after diagram** in the worked example. Enter the subject and both states, insert it and save. The guide editor also offers this local action. Edit the resulting table to correct labels or add up to six rows. Keep the Before and After headings. **Reveal outcome** shows the result, **Try again** hides it and **Download diagram** saves both states as SVG. The Markdown guide keeps the table. No drawing service is needed.

### 3. Test the guide as a learner

Use the **Lesson map** on a large screen or the section picker on a phone. Try the new ticket in **Learner view** before revealing its answer. Return to the same section to make corrections.

| If you notice… | Try this |
| --- | --- |
| The explanation assumes too much | Choose **Edit Guide**, select a passage and use **Simplify**, **Illustrate** or **Add an example**. These actions ask your assistant to rewrite the selection. |
| A lesson has no chance to practice | Open **Teaching review**. Check the objective, practice task and success criterion against the actual lesson. You judge whether the example teaches the right decision. |
| You want to stop partway through review | **Review & continue** marks the section in this tab for this revision. **Next** moves on without marking it. Neither approves the guide. |

### 4. Finish here or add slides

Choose **Approve guide** when the whole guide is ready. A guide-only training can finish here. Use **Export & share** for downloads and configured Google Doc actions.

To add a deck later, choose **Change settings**, select a target and brand, save and continue. Choose **Write slide text** to review the words and speaker notes. You can download the text, request changes or choose **Approve slide text**. Only **Design deck** starts drawing the slides.

Existing trainings retain their saved workflow. [Read the desk guide](docs/the-desk.md#review-a-guide) for details on revisions, approvals and optional materials.

## Choose your materials

| If the learner or instructor needs… | Select |
| --- | --- |
| A self-contained explanation with worked examples, questions and answers | **Learner guide** |
| A quick reference for a product or competitive comparison | **Reference brief** |
| Slides and speaker notes for a live session | **Slide deck** |
| A situation for rehearsing a conversation, pitch or decision | **Practice scenarios**. Describe your own situations or let the assistant propose them. |
| A roleplay to set up in Yoodli | **Yoodli**. The studio prepares the fields and reference material for you to enter. |

Use a single training for one audience. For a progression, choose **101** for an introduction, **201** for practical use, **301** for architecture and troubleshooting, or **401** for internals and advanced design. Selected levels share research and get their own materials.

For a repeatable task, the teaching plan can include a one-page job aid. If your workflow offers a separate plan for approval, approve it and select its **One-page job aid** in Infographic Studio’s **Import selected studio material** picker. The review shows the evidence, learner task and success criteria for each objective.

## Refine the training on the desk

Open a saved guide, brief or slide to edit it. If a source changes, **Update** shows which materials need another pass. To build a second training for a different audience, **Copy as new** reopens the starting form with the prior choices and documents.

<details>
<summary>See the outline, research, material review and export steps</summary>

![Review the learning objectives and approve the scope before research and teaching plans.](docs/assets/training-studio-workflow-plan.svg)

![Approve the guide and finish, or request slide text before choosing whether to design the deck.](docs/assets/training-studio-workflow-build.svg)

</details>

[Desk guide](docs/the-desk.md) · [Share training in a Team Hub](docs/team-hub.md) · [Practice and Yoodli](docs/scenarios-and-yoodli.md) · [Google Docs](docs/google-docs.md) · [Work in chat](skills/training-studio/references/conversation.md) · [All studios](../../README.md)
