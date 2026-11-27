# Git workflow for beginners (GitHub Desktop)

You do not need the command line. Install **GitHub Desktop**, sign in, and use these five actions.

## One-time setup
1. In GitHub Desktop: File, Clone repository, pick `urbansynq`, choose a folder.
2. Open the cloned folder in VS Code (or any editor).

## Every time you work
1. **Fetch / Pull origin** (top bar). Do this before you touch anything.
2. Edit **only the files you own** (see the file list for your task on the task board).
3. In GitHub Desktop you will see your changed files. Tick them, then write a short message starting with your task ID, for example `R3: add nmbe and cv_rmse`. Press **Commit to main**.
4. Press **Pull origin** again, then **Push origin**.
5. Open the repository page on GitHub and check the green tick (the automatic checks). If it is red, click it, read the error, and fix it the same day.

A task is submitted when its file is pushed to `main` on or before the date on the task board.

## Why this is safe
Each file has one owner, so two people almost never edit the same file. Shared files (`docs/contracts_v1.md`, `requirements.txt`) are edited only by the group leader.

## If something goes wrong
- **"Push rejected" or "newer commits on remote":** press Pull origin, then Push again.
- **Merge conflict:** stop. Do not guess. Message the group leader.
- **You edited someone else's file by mistake:** discard the change (right-click the file, Discard changes) before committing.
- **You committed college data or a password:** tell the group leader immediately. Deleting it in a later commit does not remove it from the history.
- **Never** use force push, and never delete the repository.

## No Git at all (last resort, for one task only)
On the repository page: Add file, Upload files, drag your file in, write a message with your task ID, and choose Commit directly to main.
