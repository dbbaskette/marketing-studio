# Marketing Studio

![Marketing Studio with a printed article, a presentation slide, a spiral workbook and a folded infographic.](docs/assets/marketing-studio-banner.jpg)

**Turn the same source material into a post, a presentation, a lesson or a one-page visual.** Work in your browser with Codex or Claude Code. Your projects live in a folder you choose, and you decide what to accept, send or publish.

[Get started](#get-started) · [Choose a studio](#choose-a-studio) · [Try the new lesson workflow](#teach-a-decision-in-25-minutes) · [Release notes](docs/release-notes.md)

## Choose a studio

Suppose your team just changed how it handles support incidents. Put the new policy in the **Document Library** once. Here’s how four people could use it.

| Open | Give it a goal | Review the result |
| --- | --- | --- |
| [Blog Studio](studios/blog/README.md) | Explain what changes for customers on Monday. | Edit in your voice. Review suggestions and comments before sending them to a Google Doc. |
| [Presentation Studio](studios/presentation/README.md) | Brief the support team at the next staff meeting. | Check the story and slide text, then refine the branded slides in PowerPoint or Google Slides. |
| [Training Studio](studios/training/README.md) | Teach a new engineer when to escalate a ticket. | Try the lesson as a learner. Approve the guide, then add slides or practice if needed. |
| [Infographic Studio](studios/infographic/README.md) | Put the escalation decision beside the help desk. | Check the steps at their intended size, then export the approved page. |

Each project gets a copy of the [library revision you picked](docs/shared-setup.md#the-document-library). A later policy update won’t silently change a lesson you already approved.

Need the same illustration in a deck? In **Document Library → Infographics → Preview**,
compare approved versions side by side and download the PNG you want. Continuing in
another studio carries over the selected version’s text as source material.

## Get started

Have **Git** and a signed-in **Codex** or **Claude Code** assistant available. Choose the full suite or a single studio on the [downloads page](https://github.com/dbbaskette/marketing-studio/releases). Check the version on the download. For the latest changes on `main`, use the source instructions below.

**1. Install.** Unzip the download, open a terminal in the unpacked folder and run

```sh
bash install.sh
```

**2. Open Marketing Studio.** Keep the terminal open while you work. On first launch, choose your assistant and a folder for your projects.

```sh
marketing-studio
```

**3. Open a studio from Home.** Click or tap its card to launch it. Choose **⋯** for version and workspace details. To go directly to the lesson example below, run `marketing-studio open training`. Individual installations have their own launch commands in the studio READMEs above.

<details>
<summary><strong>Install the current source or choose a subset of studios</strong></summary>

Source setup uses Python 3.11+, Git, Node.js and npm. Use Node.js 22+ for the suite. Setup may download prerequisites. See [platforms and installer options](docs/installation.md#source-installers).

```sh
git clone https://github.com/dbbaskette/marketing-studio.git
cd marketing-studio
bash install.sh
```

For a smaller installation, replace the last command with, for example, `bash install.sh --studios blog training`. The other choices are `presentation` and `infographic`.

To update the shared tools from a source checkout, run `bash install.sh --companions install` with the same studio selection. Each run checks the `main` branch of the required tools, Harness Slides or Harness Research. It refreshes managed copies when the commit changes, even if the version number stays the same. If a check fails, the installer tells you and keeps compatible copies.

Use `--companions skip` to leave those tools untouched. [Companion installation and updates](docs/installation.md) covers independent copies and offline bundles.

</details>

## Teach a decision in 25 minutes

**New in 4.26.0** · Open **Training Studio → New training**. Start with what the learner needs to do. For example,

> A new support engineer can triage a ticket but struggles to decide when to escalate. In 25 minutes, teach them to make the call and write the handoff. Walk through one ticket, then give them a different one to try.

1. **Set the scope.** Add the policy and select **Learner guide**. Check the proposed lessons against the time available. Cut any detour that won’t help the engineer make the decision.
2. **See the work early.** Choose **Approve outline & research**. Open a saved lesson while others are still being written. Follow a finding back to its source or decide how to handle a flagged passage.
3. **Try it yourself.** Open **Learner view** and make the call before revealing the answer. If the reasoning feels thin, return to **Edit Guide**, select the passage and choose **Add an example**.
4. **Decide when you’re done.** Choose **Approve guide** to finish a guide-only project. Want slides? Request the words first. **Approve slide text** and **Design deck** are separate decisions.

[Walk through Training Studio](studios/training/README.md) · [Review a guide](studios/training/docs/the-desk.md#review-a-guide)

## Pick up where you left off

Home groups saved work by the decision it needs. Filter by studio or choose **Show more** to reach additional saved items. A saved timestamp shows when the studio recorded progress. Open the project to see live activity. On a desk, **Your move** shows the next decision and **Working now** shows what the assistant is doing.

![Brief, Plan, Make and Ship with the review steps for each studio.](docs/assets/marketing-studio-roadmap.svg)

| I need to… | What to do |
| --- | --- |
| Send local Blog Studio edits to a linked Google Doc | Choose **Review changes to send**, expand **What would be sent**, then confirm with **Send to Google Doc**. **Bring accepted changes** handles the other direction. |
| Reopen a studio directly | Run `marketing-studio open` followed by `blog`, `presentation`, `training` or `infographic`. |
| Change my assistant, brand or graphics provider | Open [Shared settings](docs/shared-setup.md). |
| Check a missing tool | Run `marketing-studio doctor` and see [installation and recovery](docs/installation.md). |
| Resume an older project or use my phone | See [saved work](docs/saved-work-compatibility.md) or [private phone access](docs/local-network.md). |

[Architecture](docs/architecture.md) · [Testing](docs/testing.md) · [Build an installer](docs/packaging.md) · [License](LICENSE)
