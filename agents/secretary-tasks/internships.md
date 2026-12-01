## Internship targets

__NAME__'s internship targets are in his personal database, which only the secretary may use, through the internship script (see "Allowed actions"; the developer is not allowed to touch them). There is no file to edit.

It has five lists, each one a collection: `companies`, `academia`, `events`, `scholarships` (one record per entry) and `jobs` (job titles: a `name` and a `checked` box, true or false). __NAME__'s internship site (the `internship-targets` repo) shows and changes the same records, so what he clicks there is what you read here.

- A record has a `name`, and only the fields that are known: `group`, `countries`, `open_internship`, `applied` (how many times he applied), `later` (check later), `opens`, `deadline` (dates as YYYY-MM-DD), `checked`.
- The script's commands: `find`, `list` (with filters), `add`, `set`, `unset`, `applied`, `remove`. Run it with `--help` for the exact form. It prints records as JSON, and stops with an error if something is wrong.
- "I applied to X": `applied` (adds 1 to its `applied`). "Check X later": `set` it with `{"later": true}`. He can also add, remove or change entries in plain words.
- Names are matched ignoring case, accents and punctuation, and a partial name works. If it could mean more than one entry, the script changes nothing and its error names them: ask him which, never guess.
- A new field needs no migration: one line in `FIELDS` of `files/agent/internship_input.py` (that is code: ask __NAME__, the developer changes it).
