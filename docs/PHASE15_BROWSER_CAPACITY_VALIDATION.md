# Phase 15 — Browser capacity

The production defaults were not changed: `PLAYWRIGHT_MAX_BROWSERS=1` and `PLAYWRIGHT_MAX_CONTEXTS_PER_WORKER=1`. The measurement process set the context limit to 10 only in that process. No employer site was opened. Pages used a local HTTP server on `127.0.0.1:8765`.

Playwright 1.65.3, Chromium 159.0.8154.6, headless.

| Contexts | Additional step | Process-tree working set | Failures |
| --- | --- | --- | --- |
| Browser launch | 505 ms | 282,886,144 bytes | 0 |
| 1 | 99 ms | 368,136,192 bytes | 0 |
| 2 | 66 ms | 438,845,440 bytes | 0 |
| 5 | 207 ms | 656,240,640 bytes | 0 |
| 10 | 387 ms | 1,021,272,064 bytes | 0 |

The working set is the Windows process tree of the measurement process, including Chromium children. It is not the sum of every Chrome process on the machine. CPU utilization was not sampled, so no CPU figure is claimed.

Local storage, session storage, and the `owner` cookie were distinct across the 10 contexts. After `shutdown()`, the same measurement included the PowerShell command used to read memory, so the remaining figure is not reported as a browser leak.

Windows was not given a job-object memory cap. The application limit of one context per worker is configuration, not an operating-system enforcement. Ten contexts is a measurement, not a production capacity target. Stale leases and cleanup failures were 0 in this run because the contexts were closed by `shutdown()` and no execution queue was claimed. `PLAYWRIGHT_RUNTIME_ENABLED` stayed false in the application environment.
