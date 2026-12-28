# How many patches survive the occupancy scan on a native ink retry?

The dense census used headers alone. Before fetching occupancy pixels,
take the three smallest level-3 arrays by voxel count from that inventory
among groups outside the unused directory refused at level 2. Break ties
by path. Require matching frozen metadata and two identical published
level-3 file listings around retrieval. Verify every listed chunk and
record any absent grid keys. Use Zarr fill only for unlisted keys.
Stop on incomplete retrieval or failed controls. No model runs.

* Check Villa 514d256b accepts level 2 and 0, and 56a19c62 refuses 2
  for depth but accepts 0. Verify the native reader's scan against Zarr.
  Use the pinned flat scheduler, no user mask, full extent, 128-pixel
  patches and stride 64. Compare level 0 with the base level-2 schedule
  using the same published level 3. Keep both dense counts.
* Predict at least 10% of dense native patches are skipped and the
  ratio of selected native to selected level-2 patches is below 16.
  Pool counts before division. Report each surface separately too.
* Simulate an incomplete local copy by withholding even-row, even-column
  scan chunks (zero based). Bound selected counts with every unknown
  scan cell empty or occupied. Require the intact selection to lie
  inside. Predict zero filling drops at least 10% of the selected
  native patches. Repeat with each other row and column parity.
* Repeat all comparisons at stride 128. Verify empty and full masks
  and independently count patch selections. Report nulls and reversals,
  leaving zero-denominator ratios undefined.

The sample is size-selected. Selected patches can still have empty
model inputs. Keep the results and filing language private for review.
