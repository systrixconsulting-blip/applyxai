# Phase 15.1 — Browser capacity closure

Defaults remain `PLAYWRIGHT_MAX_BROWSERS=1` and `PLAYWRIGHT_MAX_CONTEXTS_PER_WORKER=1`. This process raised the context limit to 10. Pages used `http://127.0.0.1:8765/` only. Playwright 1.65.3, Chromium 159.0.8154.6.

| Contexts | Step | Working set | Failures |
| --- | --- | --- | --- |
| Launch | 678 ms | 264,970,240 bytes | 0 |
| 1 | 537 ms | 351,039,488 bytes | 0 |
| 2 | 488 ms | 424,562,688 bytes | 0 |
| 5 | 635 ms | 636,416,000 bytes | 0 |
| 10 | 815 ms | 994,803,712 bytes | 0 |

Cleanup after `shutdown()` took 180 ms. Local storage, session storage, and the `owner` cookie matched the context that wrote them.

CPU: at the post-launch sample the process tree had accumulated 6,875,000 hundred-nanosecond units of kernel plus user time, which is 687 ms of CPU time. A utilization percentage is not reported. The sampler's own PowerShell processes made the end delta unusable, and Windows was not given a job-object memory limit. Ten contexts is a measurement, not a capacity target.
