# Can observed preparation time guide which seam fits to keep?

December 30, 2026 Pacific. Secondary cost analysis of Villa #2711 at
8d0ee8ce. The [two recorded timings](2026-12-28_seam_repeat_cost.md)
leave a worst difference of −25.00 to +1.20 seconds with two slots
on Scroll 3. The [hindsight bound](2026-12-26_seam_discard_cost.md)
assumed the winners arrived first. An expensive fit can still lose.

1. Verify the same frozen addenda 9 and 10 and reproduce the rank
   bounds. Keep each ranking and selection fixed. Replay every arrival
   order with two pending slots plus the active fit. Settle decisions
   before eviction and never restore discarded fits before selection.
   Compare rank retention with evicting the shortest observed initial
   stage (fit, stitch and write) among available undecided jobs.
   On ties discard the worse rank. Use recorded precision. Never use
   a future score, trim time or refit charge to decide retention.
2. For both rules count orders by number of refits, including zero.
   For each order subtract trimming all once. As before, cancel selected
   line totals. Charge skipped jobs and discarded winners either main
   time per job and allow ±0.05 seconds per uncanceled timer.
   Report the worst interval (maximum of each endpoint over orders)
   and the number of orders saving time even at the upper endpoint.
   Compare the two rules within each order, canceling common jobs.
   Count definite improvements, identical refit sets, unresolved
   changes and definite losses. Give no credit for a tie.
3. Primary comparison is the top four of eight Scroll 3 jobs. Predict
   that time retention still fails to guarantee a saving, requires
   more than two refits in some order and costs definitively more than
   rank retention in more orders than it saves. Check decisions by
   counting better and worse jobs in each prefix and verify the bounds
   by enumerating both main times for each distinct comparison.
4. Repeat for the reversed ranking and both confirmation groups.
   Keep null results. This models recorded time before overhead.
   It cannot establish live speed, memory use or surface quality.
   Leave the runner and original controls unchanged.
