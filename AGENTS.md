# Claudex Mcp versioning

`VERSION` stores the release version. The local Git pre-commit hook under
`.githooks` increments the patch version whenever a commit includes project
changes. For an explicitly requested major or minor release, stage the new
`VERSION` with the change. The hook accepts a version higher than HEAD and
does not increment it again.

Enable the hook in a new checkout with:

```powershell
git config --local core.hooksPath .githooks
```

Leave runtime databases, caches and local configuration out of commits.
