---
classification: public
project: proj-lessons
doc_type: deployment
---

# Watch Out for Windows File Permissions Causing Ruff `EXE002` Errors in Docker

## What happened
When we ran `ruff check` inside our Linux Docker container, it failed with 9 `EXE002` errors on normal Python files. The error complained that the files were marked as executable without a `#!` line at the top. In the same container, `git status` also broke when a git worktree pointed to a Windows folder path that did not exist in Linux.

## What was learned
Sharing a project folder from Windows into a Linux container often marks every file as executable (`777`). That makes linters think ordinary Python modules are standalone scripts, creating fake lint failures even when the code itself is fine.

## How to apply this
If `ruff check` reports `EXE002` on normal `.py` files inside Docker, do not add `#!` lines or disable the lint rule. Instead, fix the file permissions with `chmod 644`. If git commands fail inside a Linux container, check whether `.git` points to a Windows host path before assuming the repo is broken.
