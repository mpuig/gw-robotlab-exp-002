# Recovery policy

## Locate before moving

Observe the pickup area first. A detected block gives both a reason to retry and an absolute target. Repeat an obstructed view once, leaving at least two reads for the bin. A clear nondetection is not proof of delivery, but it gives no target. In that case, or after two obstructed views, check the bin without moving. I would rather miss a recoverable offset than make a blind second pass through a possibly successful scene.

Use the reported X directly, clipped to the action limits. For a stationary block, measurement and rounding allow about 2.5 mm of error in either direction. The reading minimizes worst-case error over that symmetric interval. The immediate probe suggests that even several millimeters of residual misalignment can be tolerated, not that any particular tolerance is guaranteed. I assume little further movement between observation and grasp. Averaging would cost another check and cannot remove persistent bias. There is no Y control or specified Y threshold for reachability.

A pick needs 4,000 ticks at admission. Require an available pick, two remaining checks, and 50 extra ticks of admission margin. This margin is not a bound on runner latency. The checks take place during retraction and need not be added to the full pick duration.

## Decide whether to claim success

Check the bin with the remaining reads. Ignore obstruction; a clear negative resets the positive run. Two positive captures separated by at least 500 ticks without an intervening clear negative justify stopping immediately. Use capture times, not reply times. Otherwise keep checking for corroboration or contradictory evidence while it can affect the decision.

With only a short span of evidence:

- **Original pick complete:** accept an unopposed positive, or two positives after the last negative. The full motion has finished, so I give more weight to the possibility that an isolated negative was noise.
- **Retry returning:** require at least two positives and no clear negative. An empty-to-occupied change during retraction could indicate a recent arrival. A single positive could be transient. This stricter rule can send a good retry to help when visibility is poor.

Request help otherwise. Help forfeits unassisted delivery, including a block that might settle later. No path treats absence from pickup alone as success.

## Limits

Three checks at nominal spacing cover only 0.2 seconds between the first and last captures. There is no wait action. Even captures a second apart cannot establish continuous containment of all eight corners. The short-span rules assume that consistent occupancy often started before the first check; the brief does not establish release time. In particular, a retry can produce an early claim even with three positive checks. A block caught on the rim could produce a false claim. Requiring a measured second in every case would instead send even apparently clean deliveries to help at nominal timing.

`python3 -B -S -E test_b.py` exercises hypothetical response sequences only. It checks action order, absolute targets, obstruction, contradictions, the capture-time threshold, and late admission. It does not estimate physical recovery or claim error rates.
