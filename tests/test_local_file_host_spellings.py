"""Every file-URI reader agrees on which hosts name this machine.

volume_location treats file://LOCALHOST/... and file://localhost./... as
local (host names are case-insensitive; a trailing dot is the same host),
so the split check cannot be slipped past with those spellings. The other
file-URI readers each kept their own exact {"", "localhost"} check and
refused the same spellings the shared identity accepts. They now share
is_local_file_host; a genuinely remote host is still refused by name.
"""

from pathlib import Path

import pytest

from scripts.inference.run_ranked_inference import resolve_candidate_paths
from scripts.validate_prize_artifact import _local_file_path
from vesuvius_autoresearch.core.volume_paths import (
    is_local_file_host,
    volume_location,
)

_LOCAL_HOSTS = ["", "localhost", "LOCALHOST", "LocalHost", "localhost."]


@pytest.mark.parametrize("host", _LOCAL_HOSTS)
def test_localhost_spellings_are_local_everywhere(tmp_path, host):
    uri = f"file://{host}/tmp/vol.zarr"
    assert is_local_file_host(host)
    local, remote = volume_location(uri, tmp_path)
    assert remote is None
    assert local == Path("/tmp/vol.zarr")
    assert _local_file_path(uri) == Path("/tmp/vol.zarr")
    row = resolve_candidate_paths({"local_uri": uri}, tmp_path)
    assert row["local_uri"] == "/tmp/vol.zarr"


@pytest.mark.parametrize("host", ["example.com", "LOCALHOST.example.com"])
def test_a_remote_file_host_is_still_refused(tmp_path, host):
    uri = f"file://{host}/tmp/vol.zarr"
    assert not is_local_file_host(host)
    local, remote = volume_location(uri, tmp_path)
    assert local is None
    assert remote is not None
    with pytest.raises(ValueError, match="local host"):
        _local_file_path(uri)
    with pytest.raises(ValueError, match="local host"):
        resolve_candidate_paths({"local_uri": uri}, tmp_path)
