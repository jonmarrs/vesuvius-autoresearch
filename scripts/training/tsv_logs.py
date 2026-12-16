"""File checks shared by the trainer and candidate promotion TSV writers."""

import os

from vesuvius_autoresearch.core.prediction_artifacts import validate_output_file


def log_opener(name, flags):
    """Open an existing log for append or require exclusive creation with 'x'."""
    if flags & os.O_EXCL:
        # Never overwrite data added between exclusive creation and the first write.
        flags |= os.O_APPEND
    elif flags & os.O_APPEND:
        flags &= ~os.O_CREAT
    return os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY, 0o666)


def validate_log(path, stream):
    """Reject links, special files and partial lines on the descriptor in use."""
    info = os.fstat(stream.fileno())
    validate_output_file(path, info, label="training log")
    if info.st_size and os.pread(stream.fileno(), 1, info.st_size - 1) not in (
        b"\n",
        b"\r",
    ):
        raise ValueError(f"{path} must end with a line break before appending")
    return info


def format_row(values):
    return "\t".join(str(v) for v in values) + "\n"


def write_row(stream, values):
    stream.seek(0, os.SEEK_END)
    stream.write(format_row(values))
    stream.flush()
    os.fsync(stream.fileno())
