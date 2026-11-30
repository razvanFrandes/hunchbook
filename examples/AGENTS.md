## Memory (hunchbook)

Lessons and research from earlier sessions live in hunchbook, used only through the `hunch` command.

- **Reading.** When a prompt arrives with "hunchbook:" pointers, or the task looks like something solved before, run `hunch find <words>`, then `hunch show <id>` for what fits. A lesson is a hypothesis: check it against what is in front of you. Afterwards run `hunch confirm <id>` if it held, or `hunch forget <id>` / `hunch learn --replace <id> …` if it is wrong now.
- **Learning.** Run `hunch learn` only when all three hold: it will help in another session or project, it will still be true in a month, and it is not visible from the code or git history. It needs evidence you observed in this session. At most one lesson per task. The cue describes the shape of the situation, not this task's details.
- **Research.** Before researching on the web, run `hunch find <words>` and say what is already known and from what date; research only what is missing or out of date. After a report built from several sources, store it with `hunch file <report.md> --notes <folder> --question … --summary … --keywords …`, then update the topic pages it touches (`hunch topic`, `hunch topic-put`) and write under "What changed" what the new research replaced. `hunch check` must come back clean.
