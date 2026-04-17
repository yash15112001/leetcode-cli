# lc-cli

A small **command-line tool** for [LeetCode](https://leetcode.com): fetch a problem by number (or at random from a range), edit in your IDE, run **sample tests**, and **submit**—using LeetCode’s unofficial HTTP/GraphQL APIs (same idea as the website).

**Disclaimer:** This is not affiliated with or endorsed by LeetCode. APIs may change; use at your own risk.

---

## Requirements

- **Python 3.10+**
- A LeetCode account (browser cookies used for run/submit)
- **[Cursor](https://cursor.com)** or **[VS Code](https://code.visualstudio.com)** on your `PATH` as `cursor` or `code` (optional but recommended for `lc open`)

---

## Clone and install

```bash
git clone <your-repo-url>
cd leetcode

python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install -e .
```

Verify:

```bash
lc --help
```

---

## Secrets (`.env`)

Run and submit send requests **as your logged-in user**. You need your session cookie and CSRF token.

1. **Copy the example env file**

   ```bash
   cp .env.example .env
   ```

2. **Log in** to [leetcode.com](https://leetcode.com) in your browser.

3. **Open DevTools** → **Application** (Chrome) or **Storage** (Firefox) → **Cookies** → `https://leetcode.com`.

4. **Copy into `.env`:**

   | Variable            | Source |
   |---------------------|--------|
   | `LEETCODE_SESSION`  | Cookie named `LEETCODE_SESSION` |
   | `LEETCODE_CSRF`     | Cookie named `csrftoken` (or use `CSRFTOKEN` if you prefer) |

5. **Never commit `.env`** — it is listed in `.gitignore`.

Environment variables set in the shell **override** `.env` if you need a one-off override.

---

## Usage

Run commands from the **same directory** where you want `.lc/` (problem statement, solution, and state). Usually the repo root.

### Open a problem

```bash
lc open 1                 # “Two Sum” (frontend id 1)
lc open 42 --lang cpp     # language template (default: python3 or $LC_LANG)
lc open random 100 200    # random problem with frontend id between 100 and 200
```

- Writes `.lc/statement.md`, `.lc/solution.<ext>`, `.lc/state.json`.
- Opens `statement.md` and the solution file in **Cursor** or **VS Code** if `cursor`/`code` is on your `PATH`.
- **`lc open --editor`** opens only the solution in `$EDITOR` (e.g. Vim).

### Test and submit

After editing `.lc/solution.*`:

```bash
lc test      # run against official sample cases (needs `.env` cookies)
lc submit    # full judge on LeetCode
```

### Useful environment variables

| Variable        | Purpose |
|----------------|---------|
| `LC_LANG`       | Default language slug (e.g. `python3`, `cpp`). |
| `EDITOR` / `VISUAL` | Used with `lc open --editor`. |

---

## Project layout

```
leetcode/
├── .env.example      # template for secrets (copy to `.env`)
├── pyproject.toml    # package metadata & dependencies
├── README.md
├── main.py           # optional: `python main.py` → same CLI as `lc`
└── lc_cli/           # application code
    ├── main.py       # Typer CLI (`open`, `test`, `submit`, …)
    ├── client.py     # authenticated REST calls
    ├── config.py     # state paths, session loading, dotenv
    ├── graphql.py    # public GraphQL for problem text
    ├── problems.py   # problem list / random id
    └── ...
```

---

## Troubleshooting

- **`Missing LeetCode cookies`:** Create `.env` from `.env.example` or export `LEETCODE_SESSION` and `LEETCODE_CSRF`.
- **HTTP 403 on `lc test` / `lc submit`:** Usually expired cookies or bot protection. Update `LEETCODE_SESSION` and `LEETCODE_CSRF` in `.env` (copy again while logged in at leetcode.com). The CLI sends browser-like headers; if 403 persists, use the site in your browser on the same machine, then retry.
- **Random open fails after a few tries:** Narrow the range, try another `--lang`, or see `lc open --help` for `--include-premium`.

---

## License

Add a `LICENSE` file in the repo root when you publish (e.g. MIT, Apache-2.0).
