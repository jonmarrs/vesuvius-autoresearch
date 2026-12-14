"""Bounded immutable inputs and provenance for descriptive experiment reports."""

from __future__ import annotations

import codecs
import csv
import datetime as dt
import io
import math
import re
from collections import deque
from dataclasses import dataclass

from scripts.text_snapshot import Snapshot as Snapshot

MAX_RESULTS_BYTES = 16 * 1024**2
MAX_NOTEBOOK_BYTES = 2 * 1024**2
MAX_ROWS = 10_000
MAX_EXCERPT_CHARS = 2_000
# Allow four UTF-8 bytes per character, including the word-boundary lookahead.
_NOTEBOOK_DATE_PREFIX_BYTES = 4 * len("## [0000-00-00]")
_NOTEBOOK_DECODE_BLOCK_BYTES = 64 * 1024
_NOTEBOOK_SCAN_BLOCK_BYTES = 64 * 1024
_NOTEBOOK_NON_LF_BREAKS = tuple(
    char.encode("utf-8") for char in "\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"
)
_NOTEBOOK_LF = re.compile(rb"\n")
_NOTEBOOK_LINE_BREAK = re.compile(
    b"|".join(re.escape(part) for part in (b"\r\n", b"\n", *_NOTEBOOK_NON_LF_BREAKS))
)
_NON_WHITESPACE = re.compile(r"\S")
REQUIRED_COLUMNS = ("timestamp", "val_bpb", "throughput_Mvps", "num_params_M")
SCOPE = (
    "Descriptive recorded diagnostics. val_bpb is auxiliary validation 1-Dice, "
    "not the promotion objective. Promotion uses threshold-swept F1 gated by "
    "AP-prevalence-lift; those metrics are absent from the frozen results.tsv "
    "schema. Throughput is the recorded training-rate proxy. Rows may use "
    "different configurations and validation regimes, "
    "so these plots establish neither an optimization frontier nor a Pareto ranking."
)


@dataclass(frozen=True)
class Record:
    source_line: int
    timestamp: dt.datetime
    val_bpb: float
    throughput_Mvps: float
    num_params_M: float
    recorded_timestamp: str

    def as_dict(self):
        return {
            "source_line": self.source_line,
            "timestamp": self.timestamp.isoformat(sep=" "),
            "recorded_timestamp": self.recorded_timestamp,
            "val_bpb": self.val_bpb,
            "throughput_Mvps": self.throughput_Mvps,
            "num_params_M": self.num_params_M,
        }


@dataclass(frozen=True)
class Results:
    source: Snapshot
    columns: tuple[str, ...]
    records: tuple[Record, ...]
    time_basis: str
    source_row_count: int
    last_rows: int | None = None

    @property
    def selection_label(self):
        if self.last_rows is None:
            return f"All {self.source_row_count} source rows"
        return f"Last {len(self.records)} of {self.source_row_count} source rows"

    def manifest(self):
        return {
            "schema_version": 2,
            "scope": SCOPE,
            "results": self.source.provenance(),
            "columns": list(self.columns),
            "row_count": len(self.records),
            "source_row_count": self.source_row_count,
            "selection": {
                "kind": "all_rows" if self.last_rows is None else "last_source_rows",
                "requested_last_rows": self.last_rows,
                "source_line_numbers": sorted(row.source_line for row in self.records),
            },
            "time_basis": self.time_basis,
            "row_order": "timestamp ascending, stable source order for ties",
            "records": [row.as_dict() for row in self.records],
            "promotion_metrics": "not read; absent from the frozen results.tsv schema",
        }


def read_results(path, *, last_rows=None):
    if last_rows is not None and (type(last_rows) is not int or last_rows <= 0):
        raise ValueError("--last-rows must be a positive integer")
    source = Snapshot.read(path, MAX_RESULTS_BYTES)
    # Match StringIO's LF line boundaries and leave quoted CR characters intact.
    with io.TextIOWrapper(
        io.BytesIO(source.data), encoding="utf-8-sig", newline="\n"
    ) as stream:
        return _parse_results(source, stream, last_rows)


def _parse_results(source, stream, last_rows):
    reader = csv.reader(stream, delimiter="\t", strict=True)
    try:
        columns = next(reader)
    except StopIteration as exc:
        raise ValueError("results TSV is empty") from exc
    if len(set(columns)) != len(columns) or any(not name for name in columns):
        raise ValueError("results TSV has duplicate or empty column names")
    missing = set(REQUIRED_COLUMNS).difference(columns)
    if missing:
        raise ValueError(f"results TSV missing columns: {sorted(missing)}")
    records = [] if last_rows is None else deque(maxlen=min(last_rows, MAX_ROWS))
    source_row_count = 0
    aware = set()
    for source_row_count, cells in enumerate(reader, start=1):
        line = reader.line_num
        if source_row_count > MAX_ROWS:
            raise ValueError(f"results TSV exceeds {MAX_ROWS} rows")
        if len(cells) != len(columns):
            raise ValueError(f"results TSV line {line} has wrong column count")
        fields = dict(zip(columns, cells, strict=True))
        timestamp = fields["timestamp"]
        if not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:[0-5][0-9])?",
            timestamp,
        ):
            raise ValueError(f"invalid timestamp on line {line}: {timestamp!r}")
        try:
            parsed = dt.datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone(dt.UTC)
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"invalid timestamp on line {line}") from exc
        aware.add(parsed.tzinfo is not None)
        values = []
        for name in REQUIRED_COLUMNS[1:]:
            try:
                value = float(fields[name])
            except ValueError as exc:
                raise ValueError(f"invalid {name} on line {line}") from exc
            if not math.isfinite(value) or value < 0:
                raise ValueError(
                    f"{name} must be finite and nonnegative on line {line}"
                )
            if name == "val_bpb" and value > 1:
                raise ValueError(f"val_bpb must be in [0, 1] on line {line}")
            if name == "num_params_M" and value == 0:
                raise ValueError(f"num_params_M must be positive on line {line}")
            values.append(value)
        loss, throughput, parameters = values
        records.append(Record(line, parsed, loss, throughput, parameters, timestamp))
    if not records:
        raise ValueError("results TSV has no data rows")
    if len(aware) > 1:
        raise ValueError("results TSV mixes timezone-aware and unqualified timestamps")
    if last_rows is not None:
        records = list(records)
    records.sort(key=lambda row: row.timestamp)
    time_basis = (
        "UTC (normalized from recorded offsets)"
        if True in aware
        else "recorded local wall time (timezone not recorded)"
    )
    return Results(
        source, tuple(columns), tuple(records), time_basis, source_row_count, last_rows
    )


def read_notebook(path):
    source = Snapshot.read(path, MAX_NOTEBOOK_BYTES)
    date, heading, excerpt, truncated = _latest_notebook_entry(source.data)
    if truncated:
        excerpt += "\n[Excerpt truncated]"
    else:
        excerpt = excerpt.rstrip()
    return source, {
        **source.provenance(),
        "entry_date": date.isoformat(),
        "entry_heading": heading,
        "excerpt": excerpt,
        "truncated": truncated,
        "scope": "Notebook intent and commentary, not measured experiment results",
    }


def _notebook_line_ranges(data):
    # The capture is valid UTF-8. Match the encoded str.splitlines() delimiters.
    start = len(codecs.BOM_UTF8) if data.startswith(codecs.BOM_UTF8) else 0
    size = len(data)
    scan_start = start
    while scan_start < size:
        scan_stop = min(scan_start + _NOTEBOOK_SCAN_BLOCK_BYTES, size)
        # A separator can extend up to two bytes beyond the block.
        lookahead = min(scan_stop + 2, size)
        line_break = (
            _NOTEBOOK_LINE_BREAK
            if any(
                data.find(delimiter, scan_start, lookahead) != -1
                for delimiter in _NOTEBOOK_NON_LF_BREAKS
            )
            else _NOTEBOOK_LF
        )
        for delimiter in line_break.finditer(data, scan_start, lookahead):
            end = delimiter.start()
            if end >= scan_stop:
                break
            yield start, end
            start = delimiter.end()
        scan_start = max(scan_stop, start)
    if start < size:
        yield start, size


def _notebook_line_excerpt(data, start, end, limit):
    if end - start <= _NOTEBOOK_DECODE_BLOCK_BYTES:
        line = data[start:end].decode("utf-8")
        return line[:limit], _NON_WHITESPACE.search(line, limit) is not None

    decoder = codecs.getincrementaldecoder("utf-8")()
    prefix = ""
    for offset in range(start, end, _NOTEBOOK_DECODE_BLOCK_BYTES):
        stop = min(end, offset + _NOTEBOOK_DECODE_BLOCK_BYTES)
        block = decoder.decode(data[offset:stop], final=stop == end)
        remaining = limit - len(prefix)
        prefix += block[:remaining]
        if _NON_WHITESPACE.search(block, remaining) is not None:
            return prefix, True
    return prefix, False


def _latest_notebook_entry(data):
    date = None
    heading_start = heading_end = 0
    excerpt = ""
    truncated = False
    collecting = False
    for start, end in _notebook_line_ranges(data):
        if data.startswith(b"## ", start, end):
            collecting = False
            prefix_end = min(end, start + _NOTEBOOK_DATE_PREFIX_BYTES)
            # The snapshot is valid UTF-8. A partial last character can be dropped.
            prefix = data[start:prefix_end].decode("utf-8", errors="ignore")
            match = re.match(r"^## \[?(\d{4}-\d{2}-\d{2})(?:\]|\b)", prefix)
            if match is None:
                continue
            try:
                entry_date = dt.date.fromisoformat(match[1])
            except ValueError as exc:
                line = str(memoryview(data)[start:end], "utf-8")
                raise ValueError(f"invalid notebook entry date: {line}") from exc
            if date is not None and entry_date < date:
                continue
            date = entry_date
            heading_start, heading_end = start, end
            excerpt, truncated = _notebook_line_excerpt(
                data, start, end, MAX_EXCERPT_CHARS
            )
            collecting = True
        elif collecting and not truncated:
            remaining = MAX_EXCERPT_CHARS - len(excerpt)
            prefix, truncated = _notebook_line_excerpt(
                data, start, end, max(0, remaining - 1)
            )
            if remaining:
                excerpt += "\n" + prefix
    if date is None:
        raise ValueError("notebook has no dated level-two entries")
    heading = str(memoryview(data)[heading_start:heading_end], "utf-8")
    return date, heading, excerpt, truncated
