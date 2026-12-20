# Series result fields

This page says what each field of a `SeriesResult` and a `SeriesEntry` holds, and what it means when it is empty.

The entries are generated from `rietx.help.RESULT_FIELD_HELP`, the one place each is written.
`rietx.help.explain` returns one by its `Type.field` name, such as `explain("SeriesEntry.node_id")`, as [Result fields](result-fields.md#looking-one-up-in-code) shows.
[Sequential refinement](series.md#series-result) shows the same types in use, and [Result fields](result-fields.md) gives the fields of each pattern's own `RefinementResult`.

```{include} ../_generated/result-fields-series.md
```
