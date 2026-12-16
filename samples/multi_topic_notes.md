These notes were taken during onboarding. They mix three topics. A study guide should cover only the topic that was requested.

# Python functions

A function packages a block of work under a name. Define one with `def`, list parameters in parentheses, and send a value back with `return`.

```python
def greet(name):
    return "Hello, " + name
```

Calling `greet("Ada")` returns the string `Hello, Ada`. If a function reaches the end without `return`, the result is `None`.

Parameters are the names in the definition. Arguments are the values you pass at the call. Keep each function focused on one job so a reader can test it on its own.

# Git branching

A branch is a movable pointer to a commit. Create one and switch to it with `git switch -c topic-notes`. The new commits land on that branch until you switch again.

See local branches with `git branch`. The current branch is marked with an asterisk. Switch back to an existing branch with `git switch main`.

Merge the work into main from the main branch:

```bash
git switch main
git merge topic-notes
```

If the same lines changed on both branches, Git stops and asks you to edit the conflict markers before you commit the merge.

# HTTP status codes

A status code is the server's short answer about the result of a request.

- `200 OK` means the request succeeded and a body usually follows.
- `404 Not Found` means the server has no resource at that path.
- `500 Internal Server Error` means the server failed while handling a valid request.

When you call an API, read the status code before you trust the body. A `404` is a missing resource. A `500` is a problem on the server side.
