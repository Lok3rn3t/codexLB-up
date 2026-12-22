# Bridge cancellation tests

An upstream interruption can cancel the task that is releasing a bridge
lease. Repeatedly shielding a pending release used to accumulate cleanup
callbacks in some versions of asyncio. A successful reservation settlement
alone cannot detect that growth.

The test harness measures the active event loop with a new pending future.
It counts callbacks after cancelling a single outer shield and allowing the
cancellation callback to run. This probe uses the raw count independently
of the scheduler's classification. For example, CPython 3.14.10 removes
both shield callbacks. Expecting a leak on every 3.14 release would make
a correct cancellation look like a missed defect.

The real release test exercises repeated cancellation. A second release
always plants the historical surplus callback on a pending task. The checker
must reject that release through the abandoned callback invariant even on
interpreters that clean up all real cancelled shields. An unfamiliar callback
layout fails calibration and needs review. The production proxy does not
inspect private asyncio callback lists.

The separate strict expected failure tracks redundant reservation release
calls. A database compare-and-set permits one effective settlement. Fixing
the cancellation probe does not remove that extra write.
