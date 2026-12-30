# Coding standards

These hold for every change. `tests/standards/test_code_standards.py` checks the first five on
every test run, and the other tests in `tests/standards/` prove the check itself works.

1. **Every file stays under 600 lines.** When a file would pass that, split it by business use
   case (not "part 1 / part 2"). Aim for under 300.
2. **Classes only.** No function at module level. Each class has one business use case, written
   in its docstring. `main.py` only binds the Cloud Run entry names to static methods of
   `HttpEntrypoints`.
3. **No string literal outside the constants packages.** Single, double or triple quotes, bytes
   and f-strings all count. Strings live in `agent/constants/` (and `tests/constants/` for the
   tests), one file per area, in read-only `ConstantNamespace` classes or `StrEnum`s. Only
   docstrings and `#` comments may hold text elsewhere. The Gemini prompt is a markdown file in
   `agent/prompts/`, loaded by `PromptTemplate`. Log lines use `%s` templates from `LogMessage`;
   replies use `.format` on `ReplyText` templates.
4. **Every module and every class has a docstring.** No file is saved with a byte order mark.
5. **Nothing unused.** Every class, method and constant in `agent/` and `tools/` is used by the
   agent itself. Code only the tests need lives in `tests/`; code nobody needs is removed.
6. **Layers.** `domain` has no I/O; `application` depends on `ports` only; outside services sit
   behind `adapters`; `ServiceContainer` is the only place that wires them.
7. **Patterns on purpose**: registries with a class decorator, factories, class-based
   decorators, a metaclass for constants, frozen slotted dataclasses, enums, type hints throughout.
8. **Errors**: raise from the `AgentError` tree; catch only at the HTTP boundary and in the
   pipeline; no bare `except`.
9. **Tests for everything** with `unittest` (standard library): one test class per business
   class, fakes for every port (`tests/support/fakes.py`), stand-ins for client libraries
   (`tests/support/doubles.py`), webhook payloads as JSON fixtures (fake numbers only).
10. **No personal data** in code, fixtures or docs; secrets only in Secret Manager and the
   git-ignored `secrets/` folder.

## Commits

- One change per commit, written as [Conventional Commits](https://www.conventionalcommits.org):
  `type(area): what changed`, in the imperative, lower case, no full stop, 72 characters at most.
  Types: `feat`, `fix`, `docs`, `test`, `refactor`, `build`, `ci`, `chore`.
- A body only when the reason is not obvious: why, not how. No attribution lines.
- Branches: `feat/<name>`, `fix/<name>`, `docs/<name>`, `ci/<name>`.

Run before every commit:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -t .
.\.venv\Scripts\python -m compileall -q agent tools tests main.py
```
