# workday-scraper-api

![CI](https://github.com/jharemza/workday-scraper-api/actions/workflows/ci.yml/badge.svg?branch=main)
[![codecov](https://codecov.io/gh/jharemza/workday-scraper-api/graph/badge.svg?token=2LVILJXLMF)](https://codecov.io/gh/jharemza/workday-scraper-api)

Flask API service for automated job scraping with database backend

## 📖 API Documentation

The OpenAPI Swagger UI for this API is available at:

👉 [View the API Docs](https://jharemza.github.io/workday-scraper-api/)

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Clone & Install](#clone--install)
  - [Configuration](#configuration)
  - [Initialize the Database](#initialize-the-database)
- [Usage](#usage)
  - [CLI Commands](#cli-commands)
  - [API Endpoints](#api-endpoints)
- [Directory Structure](#directory-structure)
- [Logging](#logging)
- [Testing](#testing)
- [CI/CD](#cicd)
- [Release Versioning](#release-versioning)
- [License](#license)
- [Example Requests](#example-requests)
  - [Using Curl](#using-curl)
  - [Using Postman](#using-postman)

## Features

- Headless scraping of Workday‐powered job postings
- Persist scraped data in a SQLite database
- Expose a RESTful Flask API to query and trigger scrapes
- Configurable via environment variables and `.env`
- Structured logging to console and rotating log files
- Automated changelog releases via GitHub Actions

## Architecture

- **Core**: Python 3.12, Flask
- **Scraper**: Vendored Workday-scraper logic under `app/scraper_pkg`
- **Storage**: SQLite via `JOBS_DB_PATH`
- **CLI**: `run.py` powered by Click—supports `scrape` & `serve` commands
- **API**: Blueprint `jobs_bp` exposes `/jobs/...` routes
- **Config**: `python-dotenv` + `app/config.py` environment-driven

## Getting Started

### Prerequisites

- Python 3.12
- Git
- (Optional) Conda or virtualenv

### Clone & Install

```bash
git clone https://github.com/jharemza/workday-scraper-api.git
cd workday-scraper-api

# Using virtualenv
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Configuration

Configuration defaults live in `app/config.py`. For local development or deployment-specific overrides, copy `.env.example` to a project-root `.env` file and adjust the values there. The application loads `.env` via `python-dotenv`, while `.env` itself remains gitignored.

`JOBS_DB_PATH` is the environment variable that controls which SQLite database file the scraper/API uses at runtime.

```bash
cp .env.example .env
```

Example override:

```dotenv
# Path to the SQLite database file used at runtime
JOBS_DB_PATH=./jobs.db

# Scrape settings
SCRAPE_LIMIT=20
SCRAPER_CONNECT_TIMEOUT_SECONDS=5
SCRAPER_READ_TIMEOUT_SECONDS=30
SCRAPER_MAX_RETRIES=2
SCRAPER_REQUEST_BUDGET=100
FACET_LIMIT=1

# API server settings
API_HOST=127.0.0.1
API_PORT=5000

# Logging
LOG_LEVEL=INFO
```

See `.env.example` for the full list of supported environment variables and public-safe sample values.

### Initialize the Database

On first run the table is auto-created at the path configured by `JOBS_DB_PATH`. To reset or customize the schema against your configured database path:

```bash
sqlite3 "$JOBS_DB_PATH" << 'EOF'
DROP TABLE IF EXISTS job_postings;
# paste the CREATE TABLE DDL from app/db.py here
EOF
```
`JOBS_DB_PATH` should be exported in your shell or loaded from your project-root `.env` before running the command.

## Usage

### CLI Commands

- Scrape all companies

```bash
python run.py scrape
```

- Scrape specific companies

```bash
python run.py scrape -c "M&T Bank" -c "Acme Corp"
```

- Start the API server

```bash
python run.py serve
```

### API Endpoints

> All responses are JSON.

| Method | Path                          | Description                                           |
| ------ | ----------------------------- | ----------------------------------------------------- |
| GET    | `/jobs/all`                   | List all current job postings                         |
| GET    | `/jobs/today`                 | Jobs scraped on the current date                      |
| GET    | `/jobs/company/{company}`     | All current jobs for a given company                  |
| GET    | `/jobs/company/{company}/new` | Jobs added today for a given company                  |
| POST   | `/jobs/scrape`                | Trigger a fresh scrape (body: `{"companies": [...]}`) |

## Directory Structure

```bash
.
├── .github/
│   └── workflows/     # CI/CD (CI and release automation)
├── app/
│   ├── main.py        # Flask app & logging setup
│   ├── routes.py      # API endpoints
│   ├── db.py          # SQLite schema & CRUD
│   ├── config.py      # env-driven settings
│   ├── scraper.py     # orchestrates vendored scraper + DB upserts
│   └── scraper_pkg/   # vendored workday_scraper modules
├── docs/
│   └── openapi.yaml   # (optional) OpenAPI spec
├── logs/
│   └── app.log        # auto-rotated logs
├── tests/             # pytest suite
├── .env.example       # public-safe environment template
├── .env               # local environment overrides (gitignored)
├── README.md
├── requirements.txt
└── run.py             # CLI commands (scrape & serve)
```

## Logging

- Console: Verbose, timestamped output
- File: `logs/app.log` (rotates at 10 MB, keeps 5 backups)
- Level: Controlled by `LOG_LEVEL` (DEBUG, INFO, etc.)

## Testing

```bash
pytest --cov=app --cov-report=xml tests/
```

## CI/CD

- `.github/workflows/ci.yml`: Run test and quality checks for the project.
- `.github/workflows/release.yml`: Build releases from pushed `vMAJOR.MINOR.PATCH` tags.

## Release Versioning

`pyproject.toml` is the authoritative project-version field. A reviewed version
preparation PR keeps it aligned with the Git tag, generated changelog section, and
GitHub Release.

Run **Prepare Release Version** manually from GitHub Actions with an approved
`MAJOR.MINOR.PATCH` value. It validates the requested version, creates or updates
one `release/version-X.Y.Z` PR, and never tags, merges, or releases. After that PR
is reviewed and merged, create and push its matching `vMAJOR.MINOR.PATCH` tag.

The `Release Changelog` workflow runs when that tag is pushed (or manually for an
existing tag during recovery). It rejects a tag whose tagged `pyproject.toml`
version differs, then generates or reuses the matching `CHANGELOG.md` section and
creates the GitHub Release if one does not already exist.

To cut a release:

1. Confirm `main` contains the intended changes and CI is green.
2. Run **Prepare Release Version** for the approved version, such as `0.7.0`.
3. Review and merge its version-bump PR.
4. Verify merged metadata, create and push the matching semantic version tag.
5. Confirm the release workflow generated/reused the matching changelog section
   and published the GitHub Release.

If release state is partial or inconsistent, first identify the intended tag and make
sure that tag exists on GitHub. Then rerun the release workflow manually with that
tag. The workflow reuses an existing changelog section for that tag instead of
inventing a new version, skips GitHub Release creation when the release already
exists, and can fill in whichever artifact is missing. See the operator-facing
[Release Playbook](docs/release-playbook.md) for normal flow details, expected
artifacts, and step-by-step recovery procedures.

## License

This project is licensed under the [MIT License](LICENSE).

## Example Requests

You can interact with the API directly via `curl` or import these into Postman.

---

### Using `curl`

> Replace `{{API_HOST}}` and `{{API_PORT}}` with your configured values (defaults: `127.0.0.1:5000`).

1. **List all jobs**

```bash
curl -X GET http://{{API_HOST}}:{{API_PORT}}/jobs/all
```

2. **Jobs scraped today**

```bash
curl -X GET http://{{API_HOST}}:{{API_PORT}}/jobs/today
```

3. **All current jobs for a company**

```bash
curl -X GET http://{{API_HOST}}:{{API_PORT}}/jobs/company/"M&T%20Bank"
```

4. **New jobs for a company (added today)**

```bash
curl -X GET http://{{API_HOST}}:{{API_PORT}}/jobs/company/"M&T%20Bank"/new
```

5. **Trigger a scrape for one or more companies**

```bash
curl -X POST http://{{API_HOST}}:{{API_PORT}}/jobs/scrape \
  -H "Content-Type: application/json" \
  -d '{"companies": ["M&T Bank", "Acme Corp"]}'
```

---

### Using Postman

1. Create a new Collection called “Workday Scraper API”.
2. Add a Request for each endpoint:

   - Method: GET or POST
   - URL: `http://127.0.0.1:5000/jobs/all` (or other endpoints)
   - Headers: for POST, set `Content-Type: application/json`
   - Body (raw JSON) for `/jobs/scrape`:

     ```json
     {
       "companies": ["M&T Bank", "Acme Corp"]
     }
     ```

3. Save and Send—you’ll see the JSON response in Postman’s response pane.
