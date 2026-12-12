# Appeal rules (dataset 1 of the archive brief)

One JSON file per state: `<ST>.json` holds a list of records, one for the state and one per county or city
assessor that publishes its own rules. Every fact is `{"value": ..., "source": "<official URL>", "checked": "YYYY-MM-DD"}`.
A fact the office does not publish is `{"value": "not published", "checked": ...}`. Official government pages only.

Record fields: `jurisdiction`, `level` (state / county / city), `steps` (in order: `name`, `deadline`, `how_to_file`,
`form`, `fee`), `representation`, `notice_mailing`, `contact` (office address/phone/email/web), `notes`.
The archive's "appeal rules" group turns these files into a table in R2 each run, keeping every earlier copy.
