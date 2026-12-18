# Blog Studio

Write a post from notes, polish a draft, or review a published article. You can work in your own voice, see proposed edits in the manuscript, and choose which ones to keep.

![Blog Studio with a marked-up draft, a fountain pen, and the finished article.](docs/assets/blog-studio-banner.jpg)

## Open Blog Studio

From a Marketing Studio installation, this command opens the desk.

```sh
marketing-studio open blog
```

For a first install, download the suite or Blog Studio, unzip it, and run `bash install.sh` in the unpacked folder. Bring Git and a signed-in Codex or Claude Code assistant. For an independent installation, launch with `sh ~/.local/share/blog-studio/studio`. Keep the terminal open and choose your work folder on first launch. [Downloads](https://github.com/dbbaskette/marketing-studio/releases) · [Install from source](../../docs/installation.md#source-installers)

## Start your first blog

Suppose you have release notes and want to explain one change to customers. In **New blog**, a useful starting point is *“Write for people upgrading from the previous version. Use these release notes to explain what they’ll do differently the first day.”*

1. **Give the post a point.** Under **Idea and sources**, add your notes and name the reader. **Suggest three angles** can help if you’re still deciding which story to tell.
2. **Review the plan.** Check what gets written first and which sources are allowed. Open **Advanced · Writing preferences** to change the post type, length, tone or AI search review. A short or standard topic takes one writing pass. The headings become your editable outline. Rephrasing, shortening and grammar fixes use the selected text and nearby sentences. Expanding a passage can also use your sources. In-depth posts and **Research first** keep a separate planning step. If you turned on research, **Draft, then check** opens the writing for edits while claims are checked. Pick **Research first** when the argument needs a fully reviewed report before writing. A voice guide can supply examples of how you write.
3. **Read the draft on the desk.** Edit the text yourself, select a passage to rephrase, or leave a note asking for a section rewrite. **History** lets you compare versions. In **Read**, expand **Illustrate this passage** to sketch a sequence, decision or opening. Check the labels and add a caption and alt text. **Keep in this tab** survives reloads in that tab. **Download SVG** saves the image and alt text separately from the manuscript. No image request or Google Doc edit is made.
4. **Finish and share.** In **Finishing**, choose **Finish this post** for copy edits, wording suggestions and a claim check when sources are available. Accept or reject changes in context. Open **Share** to copy or download the result, or review the changes to send to a Google Doc. **Mark as published** records where you published it.

For a topic or outline, **Research first** runs one review at a time. If the reviewer asks for changes, open the notes and choose **Revise research once** or **Write draft now**. Writing now uses your brief and supplied material, then checks claims separately. The unfinished report stays private and unapproved.

If research stops before writing, **Draft, then check** uses the saved brief and source settings. The unfinished report stays on this computer. **Retry** resumes the research-first path. If the source check stops partway through, choose **Write draft now** to draft and check claims afterward or **Retry source check** to finish checking first. Expand **Saved research and check details** to see what was kept.

## Already have a draft or a live post?

| What you have | What to choose |
| --- | --- |
| A draft that needs polish | **Edit or polish a draft** accepts pasted text, an upload or a Google Doc. Choose **Check spelling and grammar** to proofread, or **Check facts** to compare claims with supplied sources. **Find public sources** allows a search using the topic and headings. You decide which edits to accept. |
| A published article | **Get a GEO report for a published post** reviews how easily readers and AI search tools can extract and attribute its answers. Preview the captured text, run the report, then download it or take the post to the desk. |
| A saved Blog Studio project | Open **Blogs → Continue editing**, or ask your assistant to use Blog Studio and continue the post by title. |

<details>
<summary>See the writing, finishing and published-post workflows</summary>

![Starting a new blog and polishing a draft both lead to the editing desk.](docs/assets/blog-studio-workflow-write.svg)

![Review proposed edits, check claims and choose how to send the finished post.](docs/assets/blog-studio-workflow-finish.svg)

![Capture a published post, run a GEO report and choose how to use the findings.](docs/assets/blog-studio-workflow-geo-report.svg)

</details>

[Voice and writing walkthrough](docs/new-user-guide.md) · [Google Docs](docs/google-docs.md) · [Work in chat](skills/blog-studio/references/conversation-desk.md) · [Troubleshooting](docs/troubleshooting.md) · [All studios](../../README.md)
