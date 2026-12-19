# Benchmark v13 guard confirmation holdout preregistration

Prepared 2026-12-19 after v12. V12 tested deterministic signal only,
yielded 21 rows and failed its decision rule. V13 tests the actual
unconfirmed change: the 2026-12-19 question intent guard and docs
plurality guard, which were diagnosed on existing labelled sets and
have no fresh holdout confirmation.

## Arms on identical rows

- A: current v10 classifier with intent guard on and repo profile.
- B: legacy v10 classifier with intent guard off and same profile.
- C: signal v5 plus secondary proposal plus v7 promotion with docs guard.
- D: keyword baseline.

All arms deterministic. No model call. No threshold tuning on v13 rows.

## Repositories fixed before fetch

Primary: godotengine/godot, scipy/scipy, yt-dlp/yt-dlp,
nextcloud/server, mastodon/mastodon, duckdb/duckdb, boto/boto3,
opencv/opencv, helm/helm, discourse/discourse, immich-app/immich,
cilium/cilium, istio/istio, syncthing/syncthing, zulip/zulip,
caddyserver/caddy.

Reserve, fetched only if support gates fail after primary fetch:
rclone/rclone, pola-rs/polars, ray-project/ray, mlflow/mlflow,
tauri-apps/tauri, bitcoin/bitcoin, ethereum/go-ethereum,
meilisearch/meilisearch.

Selection disclosure: repositories were screened absent from prior
benchmark artifacts and without organisation overlap with prior scored
or profile repositories. They were not probed for label yield before
preregistration. This is not a random sample.

## Sampling

Closed issues, newest updated first, at most five per category per
repository. Query every canonical label variant the map supports,
including kind and type prefixed variants and feature request.
Remove support and type support from question truth before fetch.
Exactly one mapped category required. Labels stripped before scoring.
Profile scan disjoint by issue number from holdout. Record fetching
label, state reason, author login, full body length, yield by
repository and category, profile size and question prior. Zero yield
repositories stated. No swaps after fetch.

Reserve trigger uses support counts only: if total rows below 64 or
question support below 16 after primary fetch, fetch reserve
repositories and pool everything. Scoring happens once after dataset
freeze. No per row predictions printed before proof is written.

## Decision rule

Support gates first: total at least 64 and question support at least
16 after reserves, otherwise inconclusive.

Guard confirmed against legacy only if all hold: A correct at least B
correct; A question hits at least B question hits; A question false
positives at most B question false positives; at least one strict;
bug, feature and docs recall for A each no more than one row below B.

Adoptable against prior default only if A correct is at least C
correct minus 2, with exact difference published either way.

Publish helped and hurt counts per promotion route, paired discordant
counts and Wilson intervals descriptively. No statistical significance
claim. Any failure publishes as negative or mixed, prior default
stands, nothing tuned on these rows.

## Blocker at preparation time

The fetch is large: profile plus holdout search calls across 16 to 24
repositories. Unauthenticated search pacing makes this a long run and
the custom GitHub helper returned 401 on 2026-12-19. V13 is therefore
ready to run, not run. No v13 result is claimed.
