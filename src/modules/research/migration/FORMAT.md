# urb-research snapshot archive (`.urbk`), format 1

A full, consistent, lossless copy of every row of the urb-research `research_*` and `web_search_*`
tables, built on the page «О приложении → Миграция в urb-workbench». The same text travels inside
every archive as `FORMAT.md` and lives in the source repository at
`src/modules/research/migration/FORMAT.md`.

## Guarantees

- Every row of the nine tables listed under «Tables»: nothing filtered, joined or reshaped.
- One moment: all rows come from a single read transaction — one SQLite WAL snapshot, or
  `REPEATABLE READ` on PostgreSQL. A row written while the archive was being built is absent.
- Source names: table names, column names and codes are exactly the source database's.
- Not included: connector credentials (`core_connectors_access`), runtime and interface settings,
  scheduler tables, module state.

## Container

- Zip with deflate; the file name is `urb-research-YYYY-MM-DD-HHMM.urbk` (source local time), with
  `-2`, `-3`, … when two archives were built within one minute.
- First entry `mimetype`, stored without compression, holds exactly
  `application/vnd.uroboros.research-snapshot+zip` (ASCII, no newline) — identify the file by this
  entry, not by its extension.
- Entry `manifest.json` holds the inventory; it is written last, so read it by name.
- Treat the order of all other entries as meaningless.

## Layout

| Entry | Content |
|---|---|
| `mimetype` | the media type above |
| `FORMAT.md` | this document |
| `manifest.json` | format, origin, tables with their columns and chunks, sha256 of every entry, dangling references |
| `tables/<table>/<NNNNN>.jsonl` | rows of one table; chunks numbered from `00001` without gaps |
| `bodies/<table>/<code>.md` | the `body` column of `research_index`, `research_area`, `research_note` |
| `pages/<code>.md` | the `body` column of `web_search_page` (page material) |

- A jsonl chunk stays at or below 16 MiB; one row alone above the limit gets a chunk of its own.
- A table without rows has no chunks.
- A text file has no size limit (largest page material on the production install: 3.7 MB).

## Expected volume

The production install on 2026-11-30, rehearsed on a copy of its database:

| Measure | Value |
|---|---|
| rows, all tables | 228 064 (pages 58 352, results 73 943, sources 72 977) |
| entries | 54 364 (51 156 page files, 3 188 body files) |
| archive | 269 MB, 812.6 MB uncompressed |
| chunks | 2 for `web_search_page`, 4 for `web_search_query_result`, 5 for `research_source_document`, 1 for the rest |
| build time on the source | 47 s |

## manifest.json

```json
{
  "format": "uroboros.research.snapshot",
  "format_version": 1,
  "archive_id": "01JDZ6K3W7Y4R2M5N8P0Q1S3T5",
  "file_name": "urb-research-2026-12-01-1530.urbk",
  "created_at": "2026-12-01 10:30:00",
  "source": {
    "install_id": "01M2QQD2K9AABQ4FMZVHW6CF8H",
    "app_version": "1.1.0",
    "alembic_heads": ["ccm_003_rename_web_scraper", "cim_001_settings", "com_005_modules_state",
                      "rem_012_title_desc_length", "wsm_006_page_fetch_access"],
    "db_provider": "sqlite"
  },
  "tables": [
    {
      "name": "web_search_page",
      "rows": 58352,
      "columns": [
        {"name": "code", "type": "VARCHAR(25)", "nullable": false, "primary_key": true, "foreign_key": null}
      ],
      "text_column": "body",
      "text_directory": "pages",
      "text_files": 51156,
      "chunks": ["tables/web_search_page/00001.jsonl", "tables/web_search_page/00002.jsonl"]
    }
  ],
  "files": [{"path": "tables/web_search_page/00001.jsonl", "bytes": 15990342, "sha256": "…"}],
  "dangling_refs": ["NOTE@0f3a9c1b2d"]
}
```

| Field | Meaning |
|---|---|
| `format`, `format_version` | refuse another `format`; refuse a `format_version` above the one you implement |
| `archive_id` | ULID of this archive; equal ids mean the same build |
| `file_name` | the name the archive was given at build time |
| `created_at` | build start, UTC, `YYYY-MM-DD HH:MM:SS` |
| `source.install_id` | ULID of the source installation, the same for every archive it builds |
| `source.app_version`, `source.alembic_heads` | the release and migration heads of the source database — the schema the rows follow |
| `source.db_provider` | SQLAlchemy dialect of the source: `sqlite` or `postgresql` |
| `tables` | the nine tables in dependency order — insert in this order |
| `tables[].rows` | row count inside the snapshot; the chunks hold exactly this many rows |
| `tables[].columns` | name, generic SQL type, nullability, primary key, foreign key target (`table.column`) |
| `tables[].text_column`, `text_directory`, `text_files` | the column moved into files, their directory, how many files exist; all `null`/`0` for tables without one |
| `tables[].chunks` | jsonl entries of the table in row order |
| `files` | every entry except `mimetype` and `manifest.json`: path, uncompressed size, sha256 |
| `dangling_refs` | references in agent texts (see «References in texts») to codes absent from the snapshot — deleted entities and example codes typed into a text |

## Rows

- Write one JSON object per line, UTF-8, every line ends with `\n`.
- Name keys exactly after the columns of `tables[].columns`.
- Expect every column as a key except the table's `text_column`.
- Read datetimes as `YYYY-MM-DD HH:MM:SS`, naive UTC — the source stores whole seconds, nothing is
  lost.
- Read JSON columns (`params`, `meta`) as JSON values, not strings.
- Read `null` as SQL NULL.
- Split chunks on `\n` only — material and summaries contain raw U+2028, U+2029 and U+0085, which
  `str.splitlines()` and similar line readers treat as line ends and cut a row in half.
- Expect rows in insertion order on a SQLite source (rowid) and in `(created_at, primary key)` order
  on PostgreSQL.

### Text columns moved into files

| Table | Column | File | No file means |
|---|---|---|---|
| `research_index` | `body` (NOT NULL) | `bodies/research_index/<code>.md` | `""` |
| `research_area` | `body` (NOT NULL) | `bodies/research_area/<code>.md` | `""` |
| `research_note` | `body` (NOT NULL) | `bodies/research_note/<code>.md` | `""` |
| `web_search_page` | `body` (NULL) | `pages/<code>.md` | `NULL`; an empty file is `""` |

- Read a file as the verbatim value: UTF-8, no BOM, no added newline.
- Derive the «no file» value from `nullable` of the column in `tables[].columns`.

## Tables

Dependency order — the order of `tables` in the manifest.

### `web_search_page` — a web page, deduplicated by URL

| Column | Type | Null | Meaning |
|---|---|---|---|
| `code` | VARCHAR(25) | no | PK; `text_hash(normalize_url(url))` — see «Codes» |
| `status` | VARCHAR(16) | no | `pending` / `processing` / `done` / `error` |
| `fetch_engine` | VARCHAR(64) | yes | engine of the last fetch attempt: `tavily`, `firecrawl`, `simple_web_scraper`; NULL on rows older than 2026-11-20 |
| `fetch_access_id` | INTEGER | yes | connector connection id in the source install — meaningless elsewhere |
| `domain` | VARCHAR(255) | yes | host of `url` |
| `url` | TEXT | no | the address as found |
| `title` | VARCHAR(512) | yes | document title from the first search that found the page |
| `body_hash` | VARCHAR(22) | yes | `text_hash(body)` |
| `body` | TEXT | yes | markdown material → `pages/<code>.md` |
| `error` | VARCHAR(64) | yes | reason of the last failed fetch: a scraper outcome (`access_denied`, `not_found`, `timeout`, …), `empty`, `fetch_engine_disabled`, or an exception class name |
| `fetched_at` | DATETIME | yes | when the material arrived |
| `created_at`, `updated_at` | DATETIME | no | |

### `web_search_query` — one search run: the engine call plus the fetch of its pages

| Column | Type | Null | Meaning |
|---|---|---|---|
| `code` | VARCHAR(25) | no | PK, 22 hex, random |
| `search_engine` | VARCHAR(64) | no | `tavily`, `firecrawl`, `xai` |
| `fetch_engine` | VARCHAR(64) | no | route used for the fetch: `<engine>` or `<engine>:<connection id>` |
| `status` | VARCHAR(16) | no | `pending` / `processing` / `done` / `error` |
| `query` | TEXT | no | the query text |
| `params` | JSON | yes | request parameters: `max_results`, optional `include_domains`, `exclude_domains`, `time_range` |
| `error` | VARCHAR(64) | yes | `search_engine_disabled`, `stale`, or an exception class name |
| `finished_at` | DATETIME | yes | |
| `created_at`, `updated_at` | DATETIME | no | |

### `web_search_query_result` — one link a run returned

| Column | Type | Null | Meaning |
|---|---|---|---|
| `id` | INTEGER | no | PK, surrogate; nothing references it |
| `query_code` | VARCHAR(25) | no | FK `web_search_query.code` |
| `page_code` | VARCHAR(25) | no | FK `web_search_page.code` |
| `rank` | INTEGER | yes | position in the engine's answer |
| `score` | FLOAT | yes | engine relevance |
| `summary` | TEXT | yes | the engine's description of the page in the context of the query |
| `meta` | JSON | yes | engine leftovers, e.g. `reason` from xAI |
| `created_at` | DATETIME | no | |

Unique: `(query_code, page_code)`.

### `research_group` — a folder for researches, layout only

| Column | Type | Null | Meaning |
|---|---|---|---|
| `code` | VARCHAR(25) | no | PK, 10 hex |
| `title` | VARCHAR(96) | no | |
| `description` | VARCHAR(512) | no | may cite codes |
| `icon` | VARCHAR(64) | no | Tabler icon name, or `""` |
| `color` | VARCHAR(32) | no | palette token, or `""` |
| `sort` | INTEGER | no | manual order, lower first |
| `created_at`, `updated_at` | DATETIME | no | |

### `research_index` — a research, the root of the tree

| Column | Type | Null | Meaning |
|---|---|---|---|
| `code` | VARCHAR(25) | no | PK, 10 hex |
| `group_code` | VARCHAR(25) | yes | FK `research_group.code` |
| `title` | VARCHAR(96) | no | |
| `description` | VARCHAR(512) | no | may cite codes |
| `body` | TEXT | no | the final synthesis → `bodies/research_index/<code>.md` |
| `created_at`, `updated_at` | DATETIME | no | |

### `research_area` — a section of a research with its brief

| Column | Type | Null | Meaning |
|---|---|---|---|
| `code` | VARCHAR(25) | no | PK, 10 hex |
| `research_code` | VARCHAR(25) | no | FK `research_index.code` |
| `title` | VARCHAR(96) | no | |
| `description`, `objective`, `scope`, `expectations` | VARCHAR(512/1024) | no | the brief; may cite codes |
| `body` | TEXT | no | the area synthesis → `bodies/research_area/<code>.md` |
| `created_at`, `updated_at` | DATETIME | no | |

### `research_note` — a note of a research

| Column | Type | Null | Meaning |
|---|---|---|---|
| `code` | VARCHAR(25) | no | PK, 10 hex |
| `research_code` | VARCHAR(25) | no | FK `research_index.code` |
| `kind` | VARCHAR(16) | no | `result` / `idea` / `question` / `memory` / `decision` / `clarification` |
| `title` | VARCHAR(96) | no | |
| `description` | VARCHAR(512) | no | may cite codes |
| `body` | TEXT | no | → `bodies/research_note/<code>.md` |
| `created_at`, `updated_at` | DATETIME | no | |

### `research_source_query` — a search run for an area

| Column | Type | Null | Meaning |
|---|---|---|---|
| `code` | VARCHAR(25) | no | PK, 10 hex |
| `research_code` | VARCHAR(25) | no | FK `research_index.code` |
| `area_code` | VARCHAR(25) | no | FK `research_area.code` |
| `search_code` | VARCHAR(25) | no | soft reference to `web_search_query.code` — not enforced by the source |
| `query` | TEXT | no | the query text the agent sent |
| `created_at` | DATETIME | no | |

Unique: `(area_code, search_code)`.

### `research_source_document` — a source: a page a search found, reviewed by the agent

| Column | Type | Null | Meaning |
|---|---|---|---|
| `code` | VARCHAR(25) | no | PK, 10 hex |
| `research_code` | VARCHAR(25) | no | FK `research_index.code` |
| `area_code` | VARCHAR(25) | no | FK `research_area.code` |
| `query_code` | VARCHAR(25) | no | FK `research_source_query.code` |
| `page_code` | VARCHAR(25) | no | soft reference to `web_search_page.code` — not enforced by the source |
| `status` | VARCHAR(16) | no | `pending` (not reviewed) / `kept` / `filtered` / `error` (material missing) |
| `relevance` | INTEGER | yes | 1–10 when reviewed |
| `summary` | TEXT | no | the engine's description, copied from the result; may cite codes |
| `note` | TEXT | no | the agent's review note; may cite codes |
| `created_at`, `updated_at` | DATETIME | no | |

Unique: `(query_code, page_code)`.

## Codes

- Expect lowercase hex, stored bare — the `TYPE@` word is presentation, never stored.
- Expect 10 hex, random, in every `research_*` code.
- Expect 22 hex, random, in `web_search_query.code`.
- Expect `web_search_page.code = text_hash(normalize_url(url))`:
  - `normalize_url`: strip surrounding whitespace, force scheme `https`, lowercase the host, drop the
    `#fragment`, keep path and query as they are.
  - `text_hash(s)`: first 22 hex characters of `sha256(s.encode("utf-8"))`.
- Treat a page code as the page's URL identity: the same code from two sources is the same page.

## References in texts

- Recognise `TYPE@<hex>` — `\b(RESEARCH|AREA|NOTE|QUERY|SOURCE|GROUP)@([0-9a-f]{10})(?![0-9a-f])`
  and `\b(SEARCH|PAGE)@([0-9a-f]{22})(?![0-9a-f])`.
- Map the word to its table: `RESEARCH` → `research_index`, `AREA` → `research_area`, `NOTE` →
  `research_note`, `QUERY` → `research_source_query`, `SOURCE` → `research_source_document`,
  `GROUP` → `research_group`, `SEARCH` → `web_search_query`, `PAGE` → `web_search_page`.
- Treat as references only agent-written texts: `body` and `description` of research, area and
  note; `objective`, `scope`, `expectations` of an area; `description` of a group; `query` of a
  source query; `summary` and `note` of a source.
- Never treat page material or `web_search_query_result` texts as references — a `SOURCE@` with ten
  hex there is a coincidence in foreign text.
- Expect a reference rendered by the source UI as a link labelled with the target's title — the code
  itself is not shown to the reader.
- Expect `manifest.dangling_refs` to list every reference whose target is not in the snapshot —
  deleted entities, and example codes an agent typed into a text; keep such text unchanged.

## Reading an archive

1. Refuse a file whose first entry is not a stored `mimetype` with the media type above.
2. Parse `manifest.json`; refuse another `format` or a newer `format_version`.
3. Compare the entry list with `files` — no missing, no extra entries besides `mimetype` and
   `manifest.json`.
4. Verify `bytes` and `sha256` of every entry while reading it; count bytes as they are read, not
   from zip headers.
5. Take the tables in manifest order; for each, read its chunks in order and attach the text file of
   every row.
6. Check the row count of every table against `tables[].rows`.
7. Check soft references (`search_code`, `page_code`) — report orphans instead of assuming them away.
8. Treat rows in `pending` or `processing` as work in flight at the snapshot moment — the source would
   have finished or failed them later.

- Stream: hold one chunk and one text file in memory at a time — the production archive carries
  more than half a gigabyte of material.
- Key idempotent re-imports on `source.install_id` + `archive_id`.

### Sample reader (Python standard library)

```python
import hashlib
import json
import zipfile

MEDIA_TYPE = "application/vnd.uroboros.research-snapshot+zip"
FORMAT_VERSION = 1


def open_snapshot(path):
    archive = zipfile.ZipFile(path)
    first = archive.infolist()[0]
    if first.filename != "mimetype" or first.compress_type != zipfile.ZIP_STORED:
        raise ValueError("not a urb-research snapshot")
    if archive.read("mimetype").decode("ascii") != MEDIA_TYPE:
        raise ValueError("not a urb-research snapshot")
    manifest = json.loads(archive.read("manifest.json"))
    if manifest["format"] != "uroboros.research.snapshot" or manifest["format_version"] > FORMAT_VERSION:
        raise ValueError("unsupported snapshot format")
    promised = {item["path"] for item in manifest["files"]}
    present = set(archive.namelist()) - {"mimetype", "manifest.json"}
    if promised != present:
        raise ValueError(f"inventory mismatch: {sorted(promised ^ present)[:5]}")
    return archive, manifest


def verify_entries(archive, manifest):
    for item in manifest["files"]:
        digest, size = hashlib.sha256(), 0
        with archive.open(item["path"]) as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
                size += len(block)
        if size != item["bytes"] or digest.hexdigest() != item["sha256"]:
            raise ValueError(f"damaged entry {item['path']}")


def table_rows(archive, table):
    text_column = table["text_column"]
    nullable = next((c["nullable"] for c in table["columns"] if c["name"] == text_column), False)
    names = set(archive.namelist())
    for chunk in table["chunks"]:
        for line in archive.read(chunk).decode("utf-8").split("\n"):
            if not line:
                continue
            row = json.loads(line)
            if text_column:
                entry = f"{table['text_directory']}/{row['code']}.md"
                if entry in names:
                    row[text_column] = archive.read(entry).decode("utf-8")
                else:
                    row[text_column] = None if nullable else ""
            yield row


if __name__ == "__main__":
    import sys

    archive, manifest = open_snapshot(sys.argv[1])
    verify_entries(archive, manifest)
    for table in manifest["tables"]:
        counted = sum(1 for _ in table_rows(archive, table))
        if counted != table["rows"]:
            raise ValueError(f"{table['name']}: {counted} rows, manifest says {table['rows']}")
        print(f"{table['name']}: {counted}")
```

## Mapping notes for urb-workbench (informative)

Checked against urb-workbench `develop` b588899 (2026-11-30). Verify against the workbench code
before relying on any line here.

- Load `research_*` rows into the same-named tables with `deleted_at = NULL`; keep their codes.
- Rewrite `NOTE@` to `RESEARCHNOTE@` in agent texts — in workbench `NOTE@` names a `notes` document.
- Rewrite `GROUP@` to `RESEARCHGROUP@` — in workbench `GROUP@` is a retired task-group word.
- Re-issue every `web_search_query` and `web_search_page` code as 10 hex; rewrite `SEARCH@` /
  `PAGE@` references with the new code (as `WEB_SEARCH@` / `WEB_PAGE@` or the legacy words workbench
  reads).
- Remap `research_source_query.search_code` and `research_source_document.page_code` through the same
  code map.
- Rewrite references in one pass — one pattern, one map `(word, old code) → new code`; pair-by-pair
  replacement chains (`a → b`, then `b → c`) and silently moves a reference to the wrong target.
- Map `web_search_query` → `web_search`: `fetch_engine` → `fetch_route`, `error` →
  `error_status` / `error_text`, `finished_at` → `status_at`.
- Map `web_search_query_result` → `web_search_result`: `query_code` → `search_code`.
- Map `web_search_page` → `web_search_page` + `web_search_page_body` + `web_search_page_fetch`:
  - Recompute `url_hash` with workbench's own URL rule — never reuse the 22-hex page code.
  - Move `domain` → `host`, `body` → `web_search_page_body.body`.
  - Turn `fetch_engine`, `error`, `fetched_at` into one fetch row; drop `fetch_access_id` — it names a
    connection of the source install.
- Count texts to rewrite on the production install (2026-11-30): `NOTE@` 857, `SEARCH@` 482, `GROUP@`
  21, `PAGE@` 5.

## Format versioning

- Expect `format_version` to grow only when a reader of the previous version would misread the
  archive.
- Ignore unknown keys in rows and in the manifest — a new column does not change the version.
- Never require a column absent from `tables[].columns`.
