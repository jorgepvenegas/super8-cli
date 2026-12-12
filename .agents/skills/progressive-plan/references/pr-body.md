# PR body

Write the final PR body in this shape. `pr-body <plan-dir> --door <...> --blast-radius <word>` generates the first draft from the plan and git history. Edit it only for facts the plan files do not hold, such as screenshots or a manual check.

Credits: adapted from the `pr` skill in [mattpocock/skills](https://github.com/mattpocock/skills/tree/main/skills/engineering/pr), which credits Dex Horthy and Humanlayer's `show-me`.

```markdown
## Summary

<diagram, diff-sketch, or tree>

## Evidence

- **Before:** <screenshot/output/failing test run>
  **After:** <screenshot/output/passing test run>

## Merge Danger

**Door:** <one-way or two-way>

<optional: description>

**Blast Radius:** <one-word description>

<optional: potential ramifications of merge>
```

## Sections

Skip preambles and keep prose brief. Use the project's terms from its `GLOSSARY.md` or `AGENTS.md`.

### Summary

Pick the smallest view that makes the key point clear. The generated draft uses the master goal flow and a diff sketch of the changed files. The sketch diffs from the merge-base with the default branch and leaves out the plan directory; pass `--base <ref>` when the default branch cannot be detected. Replace or add a view only when it explains the change better:

- pseudocode for logic or an algorithm
- a call tree for runtime control flow
- a component tree for UI structure
- a shallow file tree for file responsibility or a broad refactor
- a Mermaid sequence or flow diagram for interaction or data flow
- a diff when the point is what changes

```text
on(save)
  if content is unchanged
    return cached result
  write new content
  return fresh result
```

Place each visual next to the short text it supports. Keep only the calls, files, props, states, and boundaries needed to answer the review question. Use one or several, not all.

The draft adds a short `### Decisions` list under Summary when the master records cross-phase decisions.

### Evidence

Show concrete evidence that the change works, as a before and after.

Screenshots are strongest when the change is visual. Execution output is next: the exact test or command that failed before and passes now.

The generated draft fills Before from the master baseline and After from the final phase closeout. Add the failing run when the plan recorded only the passing side.

### Merge Danger

Decide whether the change is a one-way or two-way door. You can walk back through a two-way door; you cannot walk back through a one-way door. Destructive actions, migrations, published contracts, and data changes are usually one-way.

Blast radius is the scope of a broken merge, in one word: `contained`, `local`, `wide`, or the closest term for this project. Add a short note when a reviewer must know the ramification.

A cheap-to-roll-back, contained change is lower risk. Say so plainly.
