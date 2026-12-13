# Project Atlas (`atlas-integration`) — Performance Baseline, Deltas & Benchmark Protocol

- **Generated UTC:** `2026-12-13T19:23:36Z`
- **Tested `atlas-integration` HEAD:** `3ce95de7653d95a4ddb1e53427807cf1d82bdb3d` (Foundation Base `atlas-foundation-v1.0` / `d8a28250f5`)
- **Hardware & Target:** AMD EPYC 7543P (`8` vCPU), `28 GB` RAM, NVIDIA RTX A4500 (`19.2 GB` VRAM), FiveM `b3258` OneSync Infinity

## 1. Empirical Baseline vs Current Combined Staging Delta
| Metric | V3.1 Playtest #4 (Historical) | V3.2 190-Tile Baseline (Measured) | Phase 0 Pilot Isolated (`BIN 5108861`) | Current Combined Staging (`+10` Resources / `+8` Worktrees) | Threshold |
|---|---:|---:|---:|---:|---|
| **Stream Payload** | `3,833.67 MB` | **`2508.54 MB`** | `0.811 MB` (`830.04 KB` w/ TXD) | **`+21.87 MB`** | `<= +180 MB` target / `+400 MB` cap |
| **Max Single Stream File** | `10.842 MB` | **`9.421 MB`** | `0.779 MB` | **`9.421 MB`** | `<= 16.0 MB` hard (`<= 8.0 MB` target) |
| **`MapDataStore` YMAPs** | `11,637 / 12,000` | **`11634 / 12,000`** (`366` free) | `+2` (isolated only) | **`11670 / 12,000`** (`330` free) | `<= 11,850` budget / `12,000` crash |
| **`pgRawStreamer` Non-YTD** | `29,058 / 65,535` | **`27209 / 65,535`** | `+10` | **`27650 / 65,535`** | `< 65,535` hard |
| **Avg FPS / 1% Low / p99** | `120-261 FPS` / N/A | `206.75 avg (128.49 1%low, p99 7.78ms, 160626) / 127.77 avg (90.15 1%low, p99 11.09ms, 142622)` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `>= 60` (`>= 90` target) / `>= 45` / `<= 16.6 ms` |
| **Collision / VRAM / Stalls** | `1.6 / 19.2 GB` VRAM | `col=162/162 (160626), col=517/517 (142622)` (`VRAM PENDING`) | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | Zero stalls `> 50 ms`, zero missing collisions |
| **Custom Script (`resmon`)** | Vanilla baseline | `0.00 ms` idle target | No scripts | Static gated `0.00 ms` idle (`atlas_staging_enabled`) | `0.00 ms` idle (`<= 0.05 ms` hard) |

## 2. Locked 7-Stop Benchmark Route (Cold vs Warm Capture Matrix)
| Stop | Worktree Focus | FiveM `(X, Y, Z)` | Cold Run | Warm Run | 1% Low / p95 / p99 | Stalls / Col / Profiler |
|---|---|---|---|---|---|---|
| `stop_01_st_george_ferry_plaza` | `atlas-stgeorge` | `(6852.0, 7825.0, 3.3)` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` |
| `stop_02_st_george_civic_core` | `atlas-stgeorge` | `(6550.0, 7632.0, 19.5)` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` |
| `stop_03_curtis_high_school` | `atlas-curtis` | `(6045.0, 7990.0, 41.0)` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` |
| `stop_04_richmond_cassidy` | `atlas-richmond` | `(5620.0, 7920.0, 12.5)` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` |
| `stop_05_stapleton_houses` | `atlas-stapleton` | `(6076.2, 5409.5, 11.2)` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` |
| `stop_06_todt_hill_houses` | `atlas-todthill` | `(2880.0, 3780.0, 79.0)` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` |
| `stop_07_berry_south_beach` | `atlas-southbeach` | `(6320.0, 2400.0, 10.5)` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` |

## 3. Live Client Profiling & Regression Isolation Protocol
> [!NOTE]
> Under the single-PC concurrent-client rule, `FiveM.exe` was NOT launched concurrently during automated offline integration. Therefore **zero client FPS, 1%-low, VRAM, or live profiler numbers are fabricated** above.

To record the locked client cold + warm passes in a dedicated solo FiveM session:
1. Start isolated staging server (`127.0.0.1:30132`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132
   ```
2. Connect single local FiveM client to `127.0.0.1:30132`, enable `cl_drawPerf 1` + `resmon 1`, then run in F8 console:
   - `/atlas_bench cold` -> captures cold-cache Day + Night samples, load latency (`NewLoadSceneStartSphere`), ground/collision checks across all 7 stops -> writes `staging_bench_cold_*.json`.
   - `/atlas_bench warm` -> captures warm-cache repeat drive across identical route -> writes `staging_bench_warm_*.json`.
   - `/atlas_tp 5108861` (in `-Mode pilot_isolated`) then `/atlas_interior_test 5` -> tests 5 repeated MLO portal entry/exit cycles (`GetInteriorFromEntity` / `GetRoomKeyFromEntity`).
   - `/atlas_bucket 1` vs `/atlas_bucket 2` -> verifies simultaneous players in separate OneSync routing buckets.
   - Server console: `atlas_profile_capture 500` followed by `profiler save atlas_bench_profile.json`.
3. **Isolate Regression by Disabling Latest Batch:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132 -DisableWorktree <latest_worktree>
   ```
   Re-run `/atlas_bench warm` to compare frame percentiles, `strlist` VRAM, and collision delta against this `atlas-foundation-v1.0` baseline.
