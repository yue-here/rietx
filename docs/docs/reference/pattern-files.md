# Pattern files

This page gives the pattern formats `read_pattern` opens, how it recognises each one, where each format's esds come from, and what a reader repairs, reports or refuses.

`read_pattern` returns a `PatternData`, whose fields are on [Patterns and structures](data.md#pattern).
[Reader options](settings.md#reader-options) gives the meaning of each keyword a reader takes.
[Diagnostics: reading files](diagnostics-files.md) gives every code this page names.

## Reading a pattern

`read_pattern` identifies the format from the file's contents and passes the file to that format's reader.
Pass a list as `diagnostics=` and every repair or assumption the reader made comes back in it.
The same notes are kept on `PatternData.diagnostics` whether or not a list was passed, and every fit on the pattern repeats in its own `diagnostics` each note that still bears on that fit. A lossless repair (a reversed scan, a dropped repeat) and a note whose advice was taken before the fit are not repeated.

```python
import rietx as rx
from rietx.examples import examples_dir

notes = []
data = rx.read_pattern(examples_dir() / "FAP.XRA", diagnostics=notes)
print(data.axis, len(data.intensity), data.sigma is None)
print(data.metadata)
print([note.code for note in notes])
```

```text
two_theta 5753 True
{'source_file': 'FAP.XRA', 'format': 'gsas-std'}
[]
```

`FAP.XRA` is a GSAS file, recognised by its `BANK` record whatever its suffix.
Its records carry counts only, so `PatternData.sigma` is `None` and the fit uses the Poisson fallback.

Without the list, the read is silent and returns the same pattern.
Two checks still run on every call: a reader that cannot read the file raises `ValueError` or `OSError` naming the file, and a 2θ axis past 180° is refused.

`rietx.io.readers.identify_format` returns the format that claims a file without reading it.
`rietx.io.readers.list_scans` returns one `ScanInfo` per measurement in a file that holds several, with its label, point count, stepped range and, where the file records one, its temperature.
It refuses a format that holds one measurement per file.

## Formats

The readers are tried in a fixed order, and the first whose test matches reads the file.
Magic bytes and archive manifests come first, then a required first line or XML root, then a suffix, then a looser text test.
The two peak-list refusals and the total-scattering refusal come next, then the ASCII reader, and the refusal of an unrecognised `.raw` comes last, so it can shadow no reader.
`ReaderCapability.sniff` gives each format's test in words, `ReaderCapability.sigma` says where its esds come from, and `ReaderCapability.refuses` says why a refused format is declined.
`ReaderCapability.available` is `False` for a format whose optional dependency, named by `ReaderCapability.requires`, does not import in this install. Such a format is still recognised, and a file in it is refused with the install line.

| Format | `name` | Suffixes | Option | Esds |
|---|---|---|---|---|
| Bruker/Siemens DIFFRAC binary, versions 2, 3 and 4 | `bruker_raw` | `.raw` | `scan` | measured per file: whole numbers are counts, a rate whose product with the step time is whole gets √(y·t)/t, anything else withholds σ |
| Philips PC-APD binary scan | `philips_rd` | `.rd`, `.sd` | none | Poisson on the decoded counts |
| NeXus/HDF5 reel, one pattern per row of a block (needs the `hdf5` extra) | `hdf5` | `.nxs`, `.h5`, `.hdf5`, `.hdf` | `scan`, `nonpositive_sigma` | the `NXdata` group's errors dataset where it has a positive entry; on a flight-time scan whose signal states a count over µs alone and holds no negative value, √max(y·W, 1)/W with W the channel width ([`PATTERN_SIGMA_FROM_DENSITY`](diagnostics-files.md#pattern_sigma_from_density)), and withheld for any other density; Poisson for whole numbers; for a rate, √(y·t)/t where an `NXmonitor` or `NXdetector` `count_time` states the time t and every y·t is whole; withheld otherwise |
| GSAS-II project, one powder histogram | `gsas2_gpx` | `.gpx` | `scan` | σ = 1/√w from the histogram's stored least-squares weight |
| Rigaku SmartLab Studio II measurement | `rasx` | `.rasx` | `scan` | measured per file, as for `.ras` |
| Bruker DIFFRAC.MEASUREMENT experiment | `brml` | `.brml` | `scan` | through the automatic absorber factor a, σ = √(y/a)·a |
| Zip archive of pattern files | `zip_collection` | `.zip` | `axis`, `bank`, `block`, `nonpositive_sigma`, `scan` | the member's own reader's, unchanged |
| Rigaku SmartLab or MiniFlex scan | `ras` | `.ras` | `scan` | measured per file: Poisson for whole counts, √(y·t)/t for a rate, withheld otherwise |
| Bruker/Siemens DIFFRAC-AT export | `uxd` | `.uxd` | `scan` | Poisson for a `_COUNTS` block, √(y·t)/t from `_STEPTIME` for a `_CPS` block |
| PANalytical/Malvern XRDML | `xrdml` | `.xrdml` | `scan` | through the attenuation factor and counting time the file names |
| PANalytical scan | `udf` | `.udf` | none | Poisson |
| Powder CIF | `pdcif` | `.cif`, `.rtv` | `block`, `nonpositive_sigma` | an `_su` or `_esd` loop, then an uncertainty in parentheses on every intensity, then `_pd_proc_ls_weight` read as 1/σ² ([`PATTERN_WEIGHT_SCALES_AS_ESD`](diagnostics-files.md#pattern_weight_scales_as_esd) warns when it looks like esds), else Poisson; a point the weight column marks as unused is excluded ([`PATTERN_ZERO_WEIGHT_EXCLUDED`](diagnostics-files.md#pattern_zero_weight_excluded)) |
| GSAS raw powder data | `gsas` | `.fxye`, `.gsas`, `.gda`, `.xra`, `.raw` | `bank`, `nonpositive_sigma` | the third column of an `FXYE` record or the second of an `ESD` record; Poisson for `STD` |
| FIT2D or pyFAI integrated pattern | `chi` | `.chi` | `nonpositive_sigma` | the third column where written, else Poisson |
| PSI HRPT or DMC counts and σ, FullProf `Ins = 8` | `fullprof_ins8` | `.dat` | `nonpositive_sigma` | the file's σ block |
| FullProf `Ins = 0` counts, as WinPLOTR's INSTRM_0 | `fullprof_ins0` | `.dat` | none | Poisson, as FullProf weights it; a count of zero or below has no weight and becomes an excluded region |
| Two- or three-column ASCII | `xy` | `.xy`, `.xye`, `.dat`, `.prn`, `.txt` | `axis`, `nonpositive_sigma` | the third column where present, else Poisson |

| Refused format | `name` | Suffix | Why |
|---|---|---|---|
| Peak list from DIFFRAC-AT or RRUFF | `dif_peaklist` | `.dif` | a table of reflections, recognised by its hkl columns |
| Peak list from Stoe or PANalytical | `peak_list` | `.pks`, `.udi` | a table of reflections, recognised by the suffix alone because no sample file was available |
| Total-scattering function, G(r), S(Q) or F(Q), from PDFgetX2, PDFgetX3 or a bare export | `total_scattering` | `.gr`, `.sq`, `.fq` | not a powder pattern: an r or Q axis, recognised by an `#L` line labelling r and G or Q and S/F, or a PDFgetX2 or PDFgetX3 header, whatever the suffix; with neither, by the suffix alone. Refused with [`PATTERN_TOTAL_SCATTERING`](diagnostics-files.md#pattern_total_scattering) until rietx reads total scattering (#192) |
| Unrecognised binary `.raw` | `raw_unclaimed` | `.raw` | six vendors write `.raw`, and this file matched none of the readers |

A file misnamed `.dif`, `.pks` or `.udi` that reads as a plain profile still reaches the ASCII reader.
A `.pks` or `.udi` read that way whose positions are not evenly spaced is reported as a possible peak list, [`PATTERN_MAY_BE_PEAK_LIST`](diagnostics-files.md#pattern_may_be_peak_list).
A 2θ scan that only carries a `.gr`, `.sq` or `.fq` suffix opens under any other name.
`capabilities()` lists the formats in the order they are tried:

```python
from rietx import capabilities

caps = capabilities()
assert [fmt.name for fmt in caps.reader_formats] == [
    "bruker_raw", "philips_rd", "hdf5", "gsas2_gpx", "rasx", "brml", "zip_collection", "ras",
    "uxd", "xrdml", "udf", "pdcif", "gsas", "chi", "dif_peaklist", "peak_list",
    "total_scattering", "fullprof_ins8", "fullprof_ins0", "xy", "raw_unclaimed"]
assert [opt.name for opt in caps.reader_options] == [
    "axis", "bank", "block", "nonpositive_sigma", "scan"]
```

### Format notes

Every reader drops a point whose 2θ, count or σ is NaN or infinite, and reports it with [`PATTERN_ROWS_DROPPED`](diagnostics-files.md#pattern_rows_dropped), naming the dropped points by their 2θ, or by their flight time on a time-of-flight pattern. A file with no finite point is refused. Two readers differ. `bruker_raw` refuses a non-finite count or 2θ, because in that binary format it means the file was read wrongly. `pdcif` keeps σ = ∞, which it writes for a point of zero weight and then excludes.

- `bruker_raw` reads versions 2 (`RAW2`), 3 (`RAW1.01`) and 4 (`RAW4.00`). Version 1 is refused by name, because no description of it exists. A version 2 file is read when it holds one range and its header and counts account for its size exactly; a version 2 file with more than one range is refused by name. A version 3 file whose declared ranges leave non-zero bytes over is refused, naming the offset. A trailing run of zeros is accepted.
- `philips_rd` stores each intensity √-compressed, and the reader decodes it as counts = v²//100. The header states the file's length twice and its maximum intensity once, and a disagreement is refused.
- `hdf5` is recognised by the HDF5 signature at offset 0, and reading it needs h5py, which `pip install 'rietx[hdf5]'` installs; without it the file is refused with that line. The patterns are the signal an `NXdata` group declares, read against the axis its `@axes` names, one scan per row or column as the declaration says; `@default` picks the group when there are several. An older file that marks each axis dataset with `@axis=N` instead is read too: the length of each marked axis says which dimension it labels, because the NeXus manual counts N from the fastest-varying dimension and some writers count from the first. A square block marked this way is refused, since the two counts disagree there. A file with no `NXdata` group is searched for the one 2-D block whose dimension matches a monotonic 1-D axis spanning what a 2θ scan can, and reads with [`PATTERN_X_AXIS_ASSUMED`](diagnostics-files.md#pattern_x_axis_assumed), since nothing in the file declared it. An axis whose name or units say it is Q, a d-spacing, ω, φ, or an angle in radians is refused, and so is a found axis too narrow for a 2θ scan whose span fits Q in Å⁻¹; an unnamed found axis that spans what 2θ can is read as 2θ, with the warning. A raw run from a spallation source (an `NXevent_data` group, or counts by detector pixel and flight time) is refused with what to do: focus it with Mantid, save each bank with `SaveGSS`, and read that file. A block no axis fits, such as a file of square weight matrices, is refused, and so is an `NXdata` group whose only declared axis is a temperature. A declared axis of the other dimension labels each scan in `list_scans`, and a temperature in kelvin becomes `temperature_k`.
- `gsas2_gpx` reads the observed data of one powder histogram in a GSAS-II project; `scan` counts the project's histograms from 0 in file order, and `list_scans` names them. The file is opened through the same allow-list of names as `rx.read_gsas2_gpx`, which refuses any other name the pickle stream carries. σ is 1/√w from the histogram's stored weight, a scale checked against the project's own stored Rwp; a zero weight excludes its point, as `pdcif`'s does. The project's limits and excluded regions are its protocol and stay on the `read_gsas2_gpx` model. Only constant-wavelength histograms are read; a time-of-flight one is refused by name.
- `rasx` and `ras` read an attenuator column and never apply it. [`RAS_ATTENUATOR_PRESENT`](diagnostics-files.md#ras_attenuator_present) names the 2θ range it covers where the factor changes along the scan. One factor over the whole scan is read without a word, since it scales every point alike; the scales of two scans taken with different factors then do not compare.
- `brml` locates every column from the file's own data views. A detector frame (a recorded view longer than one point) is refused.
- `zip_collection` reads a plain `.zip` whose members are patterns, without extracting it. A member is a pattern when another reader claims it, and `scan=k` reads the k-th pattern in sorted member-name order. Directory entries, files whose name starts with a dot (lock files among them), a zip inside the zip, a member no reader claims and a member only a refusal claims are skipped and not counted. The member is read by the reader that claims it, which decides its σ and axis, and the other reader options are passed to that reader. `list_scans` labels each pattern with its member name, and `PatternData.metadata["source_file"]` is that name. A member that only the ASCII catch-all or a `.cif` suffix claims is a pattern only when it holds a row of two numbers or a `_pd_meas`, `_pd_proc` or `_pd_calc` tag, so a log, a parameter file or a structure CIF is skipped and not counted.
- `xrdml` applies the beam attenuation factor and reports [`XRDML_ATTENUATOR_APPLIED`](diagnostics-files.md#xrdml_attenuator_applied). It divides counts by a counting time that differs from point to point, as in a pre-set counts scan, and reports [`PATTERN_COUNTS_DIVIDED_BY_TIME`](diagnostics-files.md#pattern_counts_divided_by_time).
- `udf` states no scanned axis, so 2θ is assumed without a diagnostic. Its 2θ values are rebuilt from the stated range and step, and a point count that disagrees with them is refused.
- `gsas` reads `STD`, `ESD` and `FXYE` records and refuses `ALT` and `FXY` by name. A file whose only bank record is behind a `#` is read from that record, with [`GSAS_BANK_COMMENTED`](diagnostics-files.md#gsas_bank_commented). An `ESD` record and a `TIME_MAP` step table are read by column, eight characters to a field. A value that fills its field and touches its neighbour reads as its own number. In those two, a value written across a field boundary is refused, naming the file, the record and the characters, because read by column and read by whitespace it gives different numbers. `fullprof_ins8` refuses the same shape. An `STD` record is read by column too, as a counter number of two characters and a value of six, and a value too wide for its six is not refused. Its first digits read as the counter number, so `1234567` in one field reads as 234567. A digit above 1 landing in a counter number is reported by [`PATTERN_INTENSITY_SCALED`](diagnostics-files.md#pattern_intensity_scaled).
- `pdcif` claims every `.cif`, and a file under any other suffix whose text opens with a `data_` block and has one loop of a 2θ item and an intensity item within its first 64 kB, or an intensity loop and a constant-step range. IUCr journals deposit Rietveld profiles as pdCIF under `.rtv`.
- `chi` requires the point count in its four-line header to match the rows.
- `fullprof_ins0` reads FullProf's `Ins = 0` layout: header lines, a line of 2θ start, step and end, then the counts in free format, any number to a line. Any line above the count line is header, as in FullProf, NUL bytes included. The number of counts must be the one the count line gives (`INT((end − start)/step + 1.5)`, the FullProf manual's rule), and a file holding another number is refused, since another of FullProf's layouts or a wrong step gives the same disagreement. The file carries no σ, so the pattern has none and each point is weighted by the Poisson σ = √max(y, 1), as FullProf weights it. A count of zero or below has no weight in FullProf or GSAS-II, so each run of them becomes an excluded region, reported by [`PATTERN_ZERO_WEIGHT_EXCLUDED`](diagnostics-files.md#pattern_zero_weight_excluded). A header line in which WinPLOTR writes `Sigmas will not be rigourously right` is reported by [`PATTERN_INTENSITY_SCALED`](diagnostics-files.md#pattern_intensity_scaled). The file states no axis, so 2θ is assumed without a diagnostic. Of FullProf's other `Ins` layouts, `Ins = 8` is read by `fullprof_ins8` and `Ins = 10` (`XYDATA`) by `xy`. A file with a line 2 opening `lambda=` is claimed by `fullprof_ins8`, which refuses one holding a single block of counts.
- `fullprof_ins8` reads the file PSI's HRPT diffractometer writes, FullProf's `Ins = 8`: a title, a line opening `lambda=`, a line of 2θ start, step and end, then the counts and then their σ, ten to a line in fields of 8 characters. The file must hold exactly twice the count line's number of points (`INT((end − start)/step + 1.005)`, the FullProf manual's rule), and each block starts a new line. Any other layout is refused naming the line or both counts. σ is the file's. `lambda` and `T` are recorded as `wavelength` and `temperature_k`, and never used.
- `xy` keeps the rows at the file's most common column count and drops the rest with [`PATTERN_ROWS_DROPPED`](diagnostics-files.md#pattern_rows_dropped). The same code reports the lines between the first and the last data row that do not read as a row of numbers, naming the first three by line and counting the rest. Columns may be separated by spaces, tabs, commas or semicolons, and a `#` or `!` after a row's numbers starts a comment. A file that writes a comma inside a number, as a decimal comma (`10,02`) or a thousands separator (`1,234`), is refused by name, and so is a file with quoted fields. A file whose usual row holds more than three numbers is read by its first three columns, as x, y and σ. Where the first column then passes 180°, so it cannot be 2θ, and the read fails, the refusal names the row width and the first such line. A file with NUL bytes in its first 4 kB is refused unless a byte-order mark says it is UTF-16. The refusal names the first NUL's offset and line, and a file that is text apart from its NUL bytes is not called binary. A file with a NUL in every other byte is named as UTF-16 text written without a byte-order mark.
- `xy` reads a FullProf `XYDATA` heading, the keyword on line 1 and five heading lines (the FullProf manual, 2001, PDF p. 74, `Ins = 10`). `TEMP` becomes `temperature_k`: its first value, the one the manual names. ILL's D1B writes three, and the others are not read, since no document defines them. The `INTER` multipliers are applied as the manual defines them: x times `fac_x`, the intensities and σ times `fac_y`, reported by [`XYDATA_INTER_APPLIED`](diagnostics-files.md#xydata_inter_applied). A file with no σ column gets the Poisson σ of the multiplied intensity, √(fac_y·y), as FullProf 8.20 computes it. `Interpol = 1`, which asks for an interpolation to a constant step, is refused.

## Reader options

`read_pattern` takes five keyword options, and the Option column under [Formats](#formats) says which format honours which.

`axis`
: What the x column of a plain two- or three-column file is, `"two_theta"` (2θ in degrees) or `"tof"` (a flight time in µs), the spellings of `PatternData.axis`. A file that states no unit is read as 2θ unless you declare it, because its numbers cannot say which. The declaration is recorded as `PatternData.metadata["declared_axis"]`. A file whose own unit line contradicts it is refused, and the message quotes both.

`scan`
: Which measurement to read, counting from 0, in a vendor file that holds several, or which pattern in a zip of patterns. The ranges are selected and never concatenated, because two ranges are usually two counting regimes. A file holding several, read without `scan`, is refused, and the refusal lists each scan's range and step. `list_scans(path)` returns the same listing.

`block`
: The pdCIF data block to read, matched against any part of the block's name. Without it, the first block holding a 2θ and an intensity loop is read, and where no block has a 2θ column, the first with a constant-step range. A file with a `_meas` and a `_calc` block is a different pattern depending on which one you ask for. `read_pdcif` reads a pdCIF directly with the same option.

`bank`
: The GSAS bank to read, by the number its `BANK` record declares. A file holding more than one bank is refused until `bank` names one, because each bank is a different detector. `rietx.io.formats.gsas.gsas_banks` lists each bank's bintype, record layout, channel count and range, or the reason it cannot be read.

`nonpositive_sigma`
: What a point whose esd in the file is zero or negative becomes. `"exclude"`, the default, leaves the point out of the fit and reports it with [`PATTERN_SIGMA_NONPOSITIVE`](diagnostics-files.md#pattern_sigma_nonpositive). `"poisson"` weights it by σ = √max(y, 1), one count at a zero count, for a file that wrote σ = √0 for a channel that counted nothing. The value is stored as `PatternData.nonpositive_sigma`, and the file's numbers stay in `PatternData.sigma` either way. Taken by the formats whose σ is a column of the file.

An option no format takes is a typo and raises, naming the option it is close to.
An option this file's format does not take is dropped, and reported as [`READER_OPTION_IGNORED`](diagnostics-files.md#reader_option_ignored).
`None` means not given.

## Repairs and reports

A reader repairs a file only where it can say that it did.
A deviation that is the same measurement stored differently is repaired and reported.
A deviation that makes the measurement ambiguous is refused.

| What the file holds | What the reader does |
|---|---|
| a 2θ column stored high to low | reverses it, [`PATTERN_SCAN_REVERSED`](diagnostics-files.md#pattern_scan_reversed) |
| a repeated 2θ with the same intensity | drops the repeat, [`PATTERN_DUPLICATE_POINTS`](diagnostics-files.md#pattern_duplicate_points) |
| a repeated 2θ with a different intensity | refuses, naming the 2θ |
| a 2θ column that is not monotonic | refuses, and names `scan=` where the format has it |
| a step that changes along the scan | reads it unchanged; in a `.pks` or `.udi` file, reports [`PATTERN_MAY_BE_PEAK_LIST`](diagnostics-files.md#pattern_may_be_peak_list) |
| an axis at or below 0° | reads it, [`PATTERN_X_AXIS_IMPLAUSIBLE`](diagnostics-files.md#pattern_x_axis_implausible) |
| an axis past 180° | refuses, naming the file, the reader and the range |
| fewer points than its header declares (GSAS, `.uxd`, `.chi`, pdCIF) | reads the points that are there, [`PATTERN_FEWER_POINTS_THAN_DECLARED`](diagnostics-files.md#pattern_fewer_points_than_declared) |
| the same, where the count also fixes every 2θ (`.udf`, `.rd`, FullProf, a fixed-step pdCIF) | refuses, giving both counts |
| the same σ on every point | keeps it, [`PATTERN_SIGMA_CONSTANT`](diagnostics-files.md#pattern_sigma_constant) |
| a σ of zero or below on some points | keeps the values and leaves the points out of the fit, [`PATTERN_SIGMA_NONPOSITIVE`](diagnostics-files.md#pattern_sigma_nonpositive) |
| a σ column with no positive entry | does not read the column, so the Poisson σ applies, [`PATTERN_SIGMA_NONPOSITIVE`](diagnostics-files.md#pattern_sigma_nonpositive) |
| no usable σ, and an intensity between 0 and 1 or below 0 | weights it at the Poisson floor σ = 1, [`PATTERN_INTENSITY_NOT_COUNTS`](diagnostics-files.md#pattern_intensity_not_counts) |
| whole numbers with far less point-to-point noise than counts carry (NeXus/HDF5) | keeps them and the Poisson σ, [`PATTERN_SUB_POISSON`](diagnostics-files.md#pattern_sub_poisson) |
| dead detector channels | keeps them, [`PATTERN_DEAD_CHANNELS`](diagnostics-files.md#pattern_dead_channels) |

A constant σ makes the fit unweighted.
If the column is a placeholder, set `PatternData.sigma` to `None` to use the Poisson weights.

## Intensities and esds

The fit weights each point by the file's esd where the file has one, and by Poisson σ = √max(y, 1) otherwise.
An esd of zero or below gives no weight, so by default such a point leaves the fit, as an excluded region's points do (`PatternData.in_range_mask`).
`PatternData.nonpositive_sigma = "poisson"` weights such points by √max(y, 1) instead, and `PatternData.nonpositive_sigma_mask` says which points they are.
GSAS-II's `fxye` reader gives such a point zero weight too; FullProf 8.20 and GSAS-II's `xye` reader replace its esd and report nothing (`docs/practice.md`).
`PatternData.sigma_rule` counts the points each rule weights, and a fit stores that count as `RefinementResult.sigma_rule`, a `SigmaRule`: `n_file_sigma` points weighted by the file's esd, `n_poisson_sigma` by the Poisson σ, and `n_nonpositive_excluded` left out.
The Poisson fallback is right for raw counts and wrong by a factor √t for a rate already divided by a counting time t.
So a reader decides which of the two a file holds:

- A unit the format states structurally is trusted. `.uxd` names it in the token that opens the data block, and `.xrdml` in an attribute of the data element.
- A unit stated as free text is checked by arithmetic. Counts are whole numbers, and so is a rate multiplied by its counting time. A real `.ras` file declares counts and stores 84.3047. The counting time is tried first, because a rate over 0.2 s is five times a count and so a whole number too. Whole numbers stated as counts per second over more than 1 s contradict the unit, since a rate over 2 s holds halves, and σ is then withheld.
- Where neither settles it, σ is withheld and the reader reports [`PATTERN_INTENSITY_SCALED`](diagnostics-files.md#pattern_intensity_scaled).

A counting time that differs from point to point puts the counts of two regions on different scales.
The `.xrdml` schema and the pdCIF item `_pd_meas_counts_total` define their numbers as raw counts, so the reader divides each point and its σ by its own time, as TOPAS does, and reports [`PATTERN_COUNTS_DIVIDED_BY_TIME`](diagnostics-files.md#pattern_counts_divided_by_time).
No public document says whether a `.brml` or an HDF5 file has done so already.
Those two readers keep the values and report the times, unless the times differ by so little that no point is off by its own √counts.
The pdCIF reader does the same for `_pd_meas_intensity_total`, and for counts beside a column that gives σ.

A beam monitor that changes from point to point does the same.
A scan with a position-sensitive detector has fewer counts at both ends, where fewer detector positions reach each angle, and its monitor column falls with them.
The pdCIF reader divides `_pd_meas_counts_total` and its σ by the point's `_pd_meas_counts_monitor` or `_pd_meas_intensity_monitor`, multiplies all of them by the median monitor count, and reports [`PATTERN_COUNTS_DIVIDED_BY_MONITOR`](diagnostics-files.md#pattern_counts_divided_by_monitor).
A monitor that moves no point by its own √counts is left alone.
The monitor's own counting noise is not added to σ, so a monitor that counts less than the detector gives esds that are too small.
Four cases keep their values and are reported with `PATTERN_INTENSITY_SCALED`: `_pd_meas_intensity_total`, counts beside a column that gives σ, a scan with a point that states no monitor count, and a `_pd_meas_intensity_monitor`, which may be a rate, beside a counting time that also varies.
There, divide each intensity and its σ by the point's monitor count before the fit.

The fallback's floor is where a scaled column goes wrong.
An intensity between 0 and 1, or below 0, is no count, and √max(y, 1) gives it σ = 1.
A pattern normalised below one count is then fitted unweighted.
So `read_pattern` counts such points and gives their 2θ, [`PATTERN_INTENSITY_NOT_COUNTS`](diagnostics-files.md#pattern_intensity_not_counts).
A column proportional to counts and never below 1 is weighted right up to one factor, which moves χ² and no parameter or esd, so it is not reported.

The intensities need not be the file's numbers.
Vendors disagree about whether an attenuator factor is already applied: four formats have one, and they give three answers.
`.xrdml` applies the factor, `.brml` leaves the values alone and carries the factor into σ alone ([`BRML_ABSORBER_ENGAGED`](diagnostics-files.md#brml_absorber_engaged)), and `.ras` and `.rasx` report the attenuator without applying it.
The `.xrdml` and `.brml` answers were measured on files where the factor varies, by asking which series runs continuously through the change.
No obtainable `.ras` or `.rasx` file has a varying attenuator, so those two readers report it and leave the choice to you.
Whichever way it goes, σ goes through the same factor.

### An automatic divergence slit

An automatic divergence slit opens with angle to keep the same length of specimen in the beam.
Its intensities are a fixed slit's times sin θ, and a structure model assumes a fixed slit.
A Rietveld fit of the uncorrected scan gives Biso too low and wrong phase fractions.
A reader reports the slit where the file states one, with [`PATTERN_MEASURED_WITH_AUTOMATIC_SLIT`](diagnostics-files.md#pattern_measured_with_automatic_slit), and changes no value.
`PatternData.metadata` then holds `divergence_slit` and, where stated, `irradiated_length_mm`.

| format | what states an automatic slit |
|---|---|
| `xrdml` | `<divergenceSlit>` of the type `automaticDivergenceSlitType` |
| `brml` | a primary-side motorised slit in the mode `FixedSampleIllumination` |
| `uxd` | `_VARDIVERGENCE='V6'`, a slit held on 6 mm of the specimen |
| `udf` | `DivergenceSlit,Automatic`, inferred from the `DivergenceSlit,Fixed` of real files |
| `pdcif` | `_pd_instr_cons_illum_flag yes` |

The other formats are silent on the point as rietx reads them.
A Bruker `.raw` has slit fields whose meaning no public document gives, and no Rigaku file measured with an automatic slit has been found.
A program that converts a scan to a fixed slit can leave the statement in the file.
Where nothing has converted it, set [`Geometry.divergence_slit`](instrument.md#divergence-slit) to `"automatic"` for a Rietveld fit.

### A scan of 2θ alone

A capillary is measured with the detector moving and nothing else.
A flat plate measured that way, as in a grazing-incidence scan, keeps the incident beam at one angle α.
A thick plate's intensities are then the symmetric scan's times 2 sin β/(sin α + sin β), with β = 2θ − α.
rietx models the symmetric scan alone, so Biso comes out low, by 0.05 Å² at α = 1° and 0.45 Å² at 10° in a simulated corundum.
A reader that finds the statement in the file reports it with [`PATTERN_SCAN_AT_FIXED_INCIDENCE`](diagnostics-files.md#pattern_scan_at_fixed_incidence) and changes no value.
`incident_angle_deg` holds α where the file gives it.
A fit with a `debye_scherrer` instrument drops the note.

The package never subtracts an estimated background from the intensities.
Hold a measured background additively with `BackgroundFixedPlusChebyshev`, or refine it under a smoothness penalty with `BackgroundPSpline` ([Background models](background.md)).

## The scanned axis

Most vendor files are not powder scans: four of the five real `.uxd` files obtained were pole figures or rocking curves.
A non-2θ scan parses cleanly and refines to a wrong cell, so a format that states its axis is read by that statement:

- a 2θ axis is read;
- a neutron flight time in microseconds is read as a time-of-flight pattern;
- any other recognisable axis, such as a q or d axis, a rocking curve or a pole-figure ring, is refused, naming what the file holds;
- an axis the reader cannot identify is read as 2θ, with [`PATTERN_X_AXIS_ASSUMED`](diagnostics-files.md#pattern_x_axis_assumed) quoting what the file says.

A plain two- or three-column file states its axis in a unit comment or in the column heading above its data.
pyFAI and Dioptas write the heading: `q_nm^-1`, `q_A^-1`, `2th_rad` and `r_mm` are refused, and `2th_deg` is read.
Q is pyFAI's default, so integrate with `unit="2th_deg"`, or convert the column with the wavelength.
A format that states no axis at all, `.udf` and an `.xy` file with no unit comment or heading, is read as 2θ without a diagnostic, unless `axis="tof"` declares an `.xy` file's x column a flight time.
A flight-time axis is taken only from a statement of the unit, never from the size of the numbers.
A range of 1000 to 10000 µs passes every check a 10-100° scan passes.

The file's own wavelength goes into `PatternData.metadata` and sets nothing.
The instrument sets the wavelength.
A fit warns where the two name different X-ray tubes ([`WAVELENGTH_DIFFERS_FROM_FILE`](diagnostics-refinement.md#wavelength_differs_from_file)).

## Time-of-flight patterns

Three readers produce a time-of-flight pattern, with `PatternData.tof` in microseconds in place of `PatternData.two_theta`.
Each does it because the file states the unit, or, for a plain ASCII file, because the caller declares it.

| File | What makes it a flight time |
|---|---|
| GSAS bank, `TIME_MAP` bintype | the bintype. The steps are tabulated in a separate `TIME_MAP` record as (first channel, flight time, step) triples in clock ticks, so the axis is exact and all three record layouts (`STD`, `ESD`, `FXYE`) are read. |
| GSAS bank, `RALF` or `SLOG` bintype | the bintype and an `FXYE` record layout, which writes its own x column. Mantid's `SaveGSS` writes this, `RALF` by default. Under `ESD` or `STD` the axis would have to be rebuilt from the bank's four coefficients, and the bank is refused by name. |
| `.xy` or `.xye` with a Mantid header | the line `' The X-axis unit is: Time-of-flight`. |
| `.xy`, `.xye` or `.dat` with no unit line | the caller's `axis="tof"`, recorded as `metadata["declared_axis"]`. |
| NeXus/HDF5 `NXdata` group | an `@axes` dataset named `tof` or `time_of_flight` whose `@units` state microseconds (`us`, `µs`, `usec`, `microsecond`), or one whose unit is Mantid's word `TOF`. An axis in any of these units under any other name (`delay`, `time`, `x`) is refused, since the unit does not say what was timed: if it is the flight time, rename the dataset to `tof`, with its `@axes` entry and any `@<axis>_indices`. A flight-time name with no unit or another unit is refused, and so is a flight time the reader found by search. On a 2-D signal a declared 2θ axis is the abscissa whatever the other axis is, so a 2θ reel against a delay in µs reads one pattern per delay. |

The GSAS manual says a `RALF` step varies irregularly about a constant Δt/t.
Rebuilding a real ISIS GEM bank's axis from its own coefficients reproduces the file's explicit column only to about 9 × 10⁻³ µs.
Nothing downstream could see an error that small, so the reader refuses rather than rebuild it.

An `.xy` file whose comments mention a flight time without stating the unit is read as 2θ, with `PATTERN_X_AXIS_ASSUMED`.
The word `tof` also turns up in file names and provenance comments.
A stated unit of d-spacing, momentum transfer Q, Q², wavelength, energy or neutron momentum is refused by name.

GSAS bintypes other than `CONS`, `TIME_MAP`, `RALF` and `SLOG` are refused, each naming what its axis holds: `COND` a d-spacing, `CONQ` a Q, `LPSD` a detector position, `EDS` a photon energy, and `LOG6` a flight time on a clock whose step table is not in the data file.
A GSAS file holding banks on both a 2θ and a flight-time axis is refused, naming both, and `bank=` does not lift that refusal.

The calibration that converts a flight time to a d-spacing is not in the data file.
[Instrument files](instrument-files.md#time-of-flight-instrument-files) gives the readers for it, and [Time-of-flight bank](instrument.md#time-of-flight-bank) gives the fields they fill.
`Refinement.fit` refines one bank ([Time-of-flight patterns](data.md#time-of-flight-patterns)).

### What a channel holds

The ordinate follows the same rule as the axis.
GSAS writes the intensity relation as $I_o = I'_o/(W\cdot I_i)$, where $I'_o$ is the number of counts observed in a channel of width $W$.
A calculated Bragg sum is therefore an intensity *density*: a histogram whose channels hold counts owes it a factor of $W$, and one already divided by $W$ does not.
The equation and how $W$ is measured are in [The channel width](../theory/corrections.md#the-channel-width).
On a flight-time bank $W$ is not a constant.
An ISIS GEM `RALF` bank is Δt/t = 0.004 throughout, so $W$ rises in proportion to the flight time across the whole window.
The difference is a slope in flight time, not a scale, and a fit that gets it wrong pays for it in the displacement parameters rather than in the phase scale.
`PatternData.intensity_basis` is `"counts"`, `"density"` or `None`, and a reader sets it only where the file declares it.

| File | What it declares |
|---|---|
| GSAS bank whose header says `with Y multiplied by the bin widths` | `"counts"`. Mantid's `SaveGSS` writes that line when, and only when, its `MultiplyByBinWidth` option was on, and that option defaults to on. |
| GSAS bank of `STD` records | `"counts"`. The layout cannot express a density: an `STD` record is a repeat count and a six-character integer. |
| GSAS bank of `TIME_MAP` bintype | `"counts"`. A tabulated acquisition-clock map, which is not a form Mantid writes. |
| `.xy` or `.xye` stating a y-axis unit per unit of flight time | `"density"` |
| `.xy` or `.xye` stating a y-axis unit that is a count and nothing more (`Counts`, `Counts per channel`) | `"counts"` |
| NeXus/HDF5 signal whose `@units` state a count per unit of flight time | `"density"`. The `.xy` reading, one function for both readers. |
| NeXus/HDF5 signal whose `@units` state a count and nothing more | `"counts"` |
| NeXus/HDF5 signal whose unit disagrees with the flight-time axis's `@distribution` flag (`counts` with 1, a count per µs with 0) | `None`, and a `PATTERN_INTENSITY_BASIS_UNKNOWN` names both statements. The flag, which Mantid's processed files carry, says whether the signal was divided by the channel width. It is read only to check the unit. |
| anything else, a GSAS bank of `ESD` records included, a count divided by anything but the channel width (`Counts per microAmp.hour`, `Counts per second`), and a unit with a time word the reading does not understand (`counts us`, `counts/ms`, `Counts per TOF`) | `None`. On a GSAS or NeXus flight-time pattern a `PATTERN_INTENSITY_BASIS_UNKNOWN` names both answers; a `.xy` flight-time file that states such a unit gets the same code, naming the unit, and one that states none says nothing until a fit refuses. An `ESD` record's (intensity, esd) pairs can hold a density as well as a count, so the layout declares nothing (#1980). |

A Mantid header is not by itself evidence of a density.
A POWGEN `.xye` states `Counts per microAmp.hour`: a count divided by an integrated proton charge.
That division does not say whether the channel was also divided by its width, so the unit settles neither basis. On the four such files we hold, a fit as a density gave a physical displacement parameter and a fit as counts did not.
Only a per-µs unit is a division by the channel's own width, and only a unit that is a count and nothing more is a count per channel.
A reader leaves `None` as `None`, and a fit of a flight-time pattern at `None` is refused with a `ValueError` naming `intensity_basis` and its two values, before any work. Set it by hand from how the bank was reduced.

## Metadata

`PatternData.metadata` holds what a reader found in the file, under a fixed set of keys.
A reader refuses to write any other key, because the GUI's import wizard and a preview's scan count match on these names.

| Key | Meaning |
|---|---|
| `source_file` | the file's own name, as opened |
| `format` | the record layout or format that claimed the file |
| `block` | the pdCIF data block read, when the file held more than one |
| `title` | the file's own title line, verbatim |
| `sample` | the sample name the file records |
| `x_label` | the x-axis label the file states, verbatim |
| `scan_axis` | the goniometer axis scanned, as the file names it |
| `declared_axis` | the abscissa the caller declared with the `axis` reader option; a declaration, not a finding |
| `scan` | which scan was read, counting from 0 |
| `scan_count` | how many scans the file holds |
| `probe` | the radiation the file states, `xray` or `neutron`; the GUI's import wizard pre-fills no X-ray instrument for a neutron pattern |
| `anode` | the X-ray target element the file names |
| `wavelength` | the primary wavelength in Å the file states, such as a NeXus file's `NXmonochromator` `wavelength` in Å; it sets nothing |
| `wavelength_alpha2` | the Kα2 wavelength in Å the file states; a stated zero says no doublet was used |
| `intensity_item` | the pdCIF intensity item read, where its definition says more than a count (`_pd_proc_intensity_net`, defined as background-subtracted); a label, not a measurement |
| `intensity_unit` | the intensity unit the file declares, a claim the reader checks before trusting |
| `count_time_s` | seconds per step, where the file gives enough to derive it |
| `temperature_k` | the specimen temperature in kelvin that the file states: a Bruker `.raw` version 3 range header, the `TEMP` line of a FullProf `XYDATA` file, `T` in an `Ins = 8` file, an HDF5 file's temperature, or the `# Temp (K) =` line of an APS 11-BM `.fxye` or `.xye` file. It is the series coordinate of an in-situ run. A value of zero or below is dropped |
| `goniometer_radius_mm` | the goniometer radius the file records, in mm |
| `beam_optics` | the optic elements the file lists in its beam paths, named only |
| `sample_mode` | `reflection`, `transmission` or `capillary`, how an `.xrdml` says the specimen was mounted; the GUI's import wizard reads it |
| `incident_angle_deg` | the angle between the beam and the specimen surface, where the scan moved 2θ alone |
| `diffracted_beam_optics` | the part of `beam_optics` after the sample, which sets `Source.kbeta` in the GUI's import wizard |
| `monochromator_two_theta_deg` | the 2θ in degrees of a monochromator after the sample: the file's own, or for the graphite reflection an `.xrdml` names, its Bragg angle at the file's Kα1 |
| `total_flight_path_m` | a time-of-flight bank's total flight path in metres, from the comment line Mantid writes before the bank; recorded and never used |
| `two_theta_bank_deg` | that bank's scattering angle in degrees, from the same line; recorded and never used |
| `difc_geometric` | the DIFC that line states, computed from the flight path and angle; recorded and never used as the calibration, which an instrument file's `ICONS` DIFC is |

```python
from rietx.io.formats.base import METADATA_KEYS

assert list(METADATA_KEYS) == [
    "source_file", "format", "block", "title", "sample", "x_label",
    "scan_axis", "declared_axis", "scan", "scan_count", "probe",
    "sample_mode", "incident_angle_deg", "anode", "wavelength",
    "wavelength_alpha2", "intensity_item", "intensity_unit",
    "count_time_s", "temperature_k", "goniometer_radius_mm",
    "divergence_slit", "irradiated_length_mm", "beam_optics",
    "diffracted_beam_optics", "monochromator_two_theta_deg",
    "total_flight_path_m", "two_theta_bank_deg", "difc_geometric"]
```
