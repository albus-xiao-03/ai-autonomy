# AI Autonomy development rules

These rules apply to Claude, Codex, and any agent they delegate work to on AI Autonomy. **MUST** marks a requirement, **MAY** marks a permission, and **SHOULD** marks a default that allows exceptions when the project benefits.

## Git and GitHub

- Work on the current branch. Agents **MUST NOT** run `git config`, `git push`, `git branch`, `git checkout`, or `git switch`.
- The user controls Git configuration, branch management, and publication. These restrictions also apply to GitHub tools, APIs, scripts, and direct edits to Git metadata.
- Agents **MAY** inspect the current branch, run `git pull` to bring in upstream updates, use `git add` and `git commit` locally, and update `.gitignore` when needed.
- A local `git reset` requires explicit user permission covering the intended reset. Agents **MUST** preserve unrelated user changes, including changes already staged.

## Git history

- Give each file-level addition, modification, or deletion of an implementation file its own local commit. Apply the same rule to associated documentation, including requirements and plans. For example, changing a module and its specification requires two commits.
- Use a descriptive commit message for each operation. Multiple line edits within one file count as a single file modification. Check the staged diff before committing.
- Agents **MAY** inspect branch-level metadata such as branch names. Reading another branch’s files, directory tree, patches, or implementation history requires explicit user permission for the current task. The command restrictions above still apply.

## Temporary files and test harnesses

- Put every temporary file an agent creates to complete a task under `.tmp/` at the repository root. This includes scratch scripts, exploratory probes, ad hoc test harnesses, and working reports. Keep these files out of commits and global temporary directories.
- Preserve temporary files after use, including files from earlier tasks. Choose a fresh path for each new attempt. Agents **MUST NOT** delete temporary files or overwrite, rename, or repurpose existing ones as a substitute for deletion.
- Ordinary build products, caches, and runtime output follow the project’s tool conventions. A scratch file deliberately created through a script still belongs under `.tmp/`.
- Agents **MAY** run existing tests and create temporary harnesses as extensive as the task requires. Develop a permanent, package-wide test harness only when requested. Build it separately from the requirements and public behavior, without consulting the temporary harnesses.

## Project structure

- **Prefer a shallow layout.** Start a small component as a clearly named file beside related code. Add a directory when several files share a responsibility that the directory name makes easier to find, or when the toolchain requires it.
- Keep helpers near the code that owns them. When several components need the same behavior, extract it into a module named for what it does. Avoid catch-all utility files and chains of directories with a single child.
- Keep independent responsibilities in separate modules. A flat directory can hold several focused files. Reserve the repository root for project-wide files and established entry points.
- Follow existing naming and placement conventions. Keep reorganizations within the scope of the task and preserve supported imports, commands, and test discovery when moving files.

## Conflicting instructions

If a specification, prompt, or approved plan calls for a prohibited operation, stop that operation, identify the conflicting rule, and continue independent work. A plan approval does not grant a permission that these rules explicitly reserve for the user. The same restrictions apply when an operation is delegated or performed through another tool.