# Replay from a complete local cache

The replay can start in cache-only mode without an F1 TV sign-in. It uses
FastF1's offline cache and will not download missing session data.

## Command line

Select a session directly with `--viewer`:

```shell
python main.py --viewer --year 2026 --round 5 --offline-cache
```

Add the existing session selector flags when needed:

```shell
python main.py --viewer --year 2026 --round 5 --qualifying --offline-cache
python main.py --viewer --year 2026 --round 5 --sprint --offline-cache
```

## Desktop app

Start the application with `python main.py --offline-cache`, or select
**Use cached data only** in the session picker. Enter the year and round,
choose a session, then choose **Play cached session**. This picker uses manual
round selection so it does not need a schedule request.

## Cache requirements

The local cache must include the schedule needed to identify the session,
timing and lap data, driver results, car
telemetry, positions, weather and track status. Incomplete cache entries are
reported before the replay starts. Race and Sprint also require a fastest
lap with mergeable position and car telemetry. Other caches can still fail on a
session-specific FastF1 data problem. Check that case with a normal signed-in
load when access is available.

Offline mode also applies to the replay's child processes. It skips fetching
qualifying data as a race-layout fallback and omits championship standings,
which use a separate online source.
