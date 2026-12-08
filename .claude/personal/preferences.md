# Personal preferences (repo owner)

> Owner only. Teammates and their AI tools ignore this file.

These are the repo owner's working preferences, copied from their local Claude Code memory so cloud sessions follow them too. They apply when working with this user. Teammates may have their own.

## Explain from zero context

When explaining something that comes from the hackathon PDFs, assume the user has not read them. Define the term, give a concrete example, then state the point.

- **Why:** Some PDFs came through a teammate and the user has not finished reading them, so shorthand like "the current check" or "Evidence Support" did not land.
- **How to apply:** Start from what the thing is and where it sits in the system before critiquing it. Say whether a number has a source. Do not refer to PDF content as if it is shared context.

Short is not the same as clear. On 2026-11-04 the user could not follow a short reply that used "no product code yet" and a question labelled "Q1" with no setup. Write as if the user cannot see what you just read or were thinking: no question numbers or stage names without saying what they mean, and say why the question comes up before asking it.

## Realistic validation only

Do not base plans on finding founders, founder interviews, or several people labelling a golden set. Keep replies short, with at most two options.

- **Why:** The user finds these unrealistic for a student hackathon team, and long replies were hard to use.
- **How to apply:** Use what the team can do alone: public pages, saved snapshots, one team member checking answers, and published estimates. Say plainly what this cannot prove.

## Change the output style only on request

Change `.claude/output-styles/eli5.md` only when the user raises a specific problem with a reply. Otherwise keep working and leave the file as it is.

- **Why:** On 2026-11-04 the user said they want shorter replies through the output style, and prefer to carry on and fix things one problem at a time as they notice them.
- **How to apply:** When the user says a reply misses, make a targeted edit for that problem.

## Check UI with real clicks

Before saying a page or prototype works, click through it with real mouse clicks and read a screenshot after each click, as the user would see it. Repeat this after every fix.

- **Why:** On 2026-11-05 the user was told the Founder Flow prototype was tested, using scripted clicks that only checked state. The user still hit a bug: after pressing 销售 agent, the next step 继续找 lit up, so it looked as if the wrong button had been pressed. The state was right but the screen misled. Real clicks then found a dead button and a jump past the top of the table.
- **How to apply:** State only what was checked and how. Give each action one button on screen, and use one highlight meaning. The `prototype` skill's `LOGIC.md` holds the same check.
