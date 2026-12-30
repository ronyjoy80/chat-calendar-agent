# Contributing

Thank you for helping. Small, focused changes are the easiest to review.

## Before you start

- **A bug or an idea?** Open an issue first, so we agree on it before you write code.
- **A security problem?** Do not open an issue: see [SECURITY.md](SECURITY.md).

## Set up

You need Python 3.11. No keys or accounts are needed to run the tests.

On Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m unittest discover -s tests -t .
```

On Mac or Linux:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -t .
```

To try the agent without a chat app, use the local chat:
[docs/SETUP.md](docs/SETUP.md#try-it-on-your-computer-first-no-whatsapp).

## Make a change

1. Branch from `main`: `feat/<name>`, `fix/<name>`, `docs/<name>` or `ci/<name>`.
2. Follow [docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md). The tests check most of it:
   every function in a class, strings only in the constants packages, files under 600 lines,
   docstrings, and nothing unused.
3. Add tests, and update `docs/` and [docs/CHANGELOG.md](docs/CHANGELOG.md). A choice others may
   question gets an entry in [docs/DECISION_LOG.md](docs/DECISION_LOG.md).
4. Commit as `type(area): what changed` ([Conventional Commits](https://www.conventionalcommits.org)),
   without attribution lines.
5. Open a pull request. `main` changes only through pull requests, and the tests must pass on
   Windows and Linux.

## Add an AI provider

The agent talks to its model through one port,
[`ActionItemExtractor`](agent/ports/extractor.py). A new provider is one new class:

1. Add its name to `ExtractorName` in [`agent/constants/app.py`](agent/constants/app.py).
2. Write the class in its own package under `agent/adapters/`, decorated with
   `@ExtractorRegistry.register(...)`. [`agent/adapters/gemini/`](agent/adapters/gemini/) is the
   example to follow: ask for JSON in the known shape, hand the answer to `ExtractionAnswerReader`,
   and turn the provider's errors into `TransientIntegrationError` (try again) or
   `PermanentIntegrationError` (give up).
3. Import it in [`agent/core/container.py`](agent/core/container.py), so that it registers.
4. Test it with a stand-in client, as `tests/unit/adapters/test_gemini.py` does. Tests never call
   a real provider.

## Never commit

Keys, tokens, phone numbers, email addresses, project IDs, or messages from real people. Your own
values belong in the git-ignored `secrets/` folder.
