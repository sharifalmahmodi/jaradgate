# Examples

`yemen-red-sea-2020-02-15.json` — **real observations**: 2,603 FAO
desert-locust records (CC BY 4.0) from Yemen, Saudi Arabia, Eritrea,
Somalia and Djibouti, 2020-01-04 to 2020-02-15, as reported. Only
`teams` (4), `pesticide_litres` (6,000) and `horizon_days` (14) are
**illustrative** planning inputs, labelled as such in the file's
`_note` field. No crop/people weights are supplied, so QAFZA weights
every cell equally.

Run:

```bash
jaradgate assess examples/yemen-red-sea-2020-02-15.json
jaradgate assess examples/yemen-red-sea-2020-02-15.json --json
```

Expect TREAT_NOW cells on the Eritrean/Saudi Red Sea coast, an equity
reservation, partial treatment of huge cells, and a large uncovered
risk — 4 teams cannot cover an upsurge coastline, and the sheet says
so with revisit-by dates instead of hiding it.
