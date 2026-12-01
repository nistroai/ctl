# Nistro CLI

[![Build](https://github.com/nistroai/ctl/actions/workflows/build.yml/badge.svg?branch=main)](https://github.com/nistroai/ctl/actions/workflows/build.yml)
[![Package](https://github.com/nistroai/ctl/actions/workflows/package.yml/badge.svg?branch=main)](https://github.com/nistroai/ctl/actions/workflows/package.yml)
[![Grype Image Scan](https://github.com/nistroai/ctl/actions/workflows/grype-scan.yml/badge.svg)](https://github.com/nistroai/ctl/actions/workflows/grype-scan.yml)
[![Release](https://github.com/nistroai/ctl/actions/workflows/release.yml/badge.svg)](https://github.com/nistroai/ctl/actions/workflows/release.yml)
[![Latest Release](https://img.shields.io/github/v/release/nistroai/ctl)](https://github.com/nistroai/ctl/releases/latest)

Nistro CLI manages Nistro inference and PostgreSQL deployments from a terminal
or automation workflow. It supports interactive authentication, JSON output,
configuration files, and non-interactive credentials for CI environments.

## Install

The installer detects the operating system and CPU architecture, downloads the
matching release archive, verifies its SHA-256 checksum, and installs `nistro`
under `~/.nistro/bin`.

| Platform | Architectures |
| --- | --- |
| Linux | AMD64, ARM64 |
| macOS | Intel, Apple silicon |
| Windows with Git Bash | AMD64, ARM64 |

Install the latest stable release:

```bash
curl -fsSL https://raw.githubusercontent.com/nistroai/ctl/main/install.sh | sh
```

Install a specific release:

```bash
curl -fsSL https://raw.githubusercontent.com/nistroai/ctl/main/install.sh | sh -s -- --version v0.1.0
```

The installer is validated on native Linux AMD64, Linux ARM64, macOS, and
Windows runners. Use `--install-dir` to choose another destination or
`--no-modify-path` to leave shell profiles unchanged.

## Container image

Stable releases publish a signed Linux AMD64/ARM64 image to GitHub Container
Registry:

```bash
docker pull ghcr.io/nistroai/ctl:latest
docker run --rm ghcr.io/nistroai/ctl:latest --help
```

The production image uses a shell-free distroless runtime and runs as the
non-root numeric user `65532:65532`. Its writable home is `/home/nistro`; mount
that path when login sessions must persist across container runs.

Use an immutable release version in production automation:

```bash
docker run --rm ghcr.io/nistroai/ctl:0.1.0 --version
```

## Development

Build and run the local binary with Go 1.27.3 or newer:

```bash
make build
./dist/nistro-$(go env GOOS)-$(go env GOARCH) --help
```

The binary is written to `dist/nistro-<os>-<arch>` (`.exe` on Windows).
Override the target platform with, for example, `make build GOOS=linux GOARCH=amd64`.

Pull requests and merge-queue checks targeting `main` run linting, dependency
verification, unit tests, and build the CLI for Linux, macOS, and Windows on
AMD64 and ARM64.

Every successful merge to `main` runs the Build workflow and then creates the
next semantic-version tag. The default version bump is a patch; include
`#minor` or `#major` in the merge commit message for a larger bump.

## Release process

Releases are controlled through GitHub draft releases. After CI creates a new
version tag:

1. Open the repository's **Releases** page and choose **Draft a new release**.
2. Select the generated version tag and prepare the customer-facing title and
   release notes.
3. Keep the release as a draft until it is approved and ready for validation.
4. Publish the draft to start the Release workflow. The workflow immediately
   marks it as a prerelease while it builds and validates the artifacts.

Publishing builds and uploads archives for Linux, macOS, and Windows on AMD64
and ARM64, generates `SHA256SUMS`, validates the native installer and installed
binary contracts, publishes a signed multi-architecture image to GHCR, and runs
container checks. Versioned CLI archives also receive GitHub build-provenance
attestations. Every candidate then runs public CLI authentication, read and
discovery smoke against Dev from the trusted `main` workflow. The release uses
its same-repository `GITHUB_TOKEN` to start that smoke run and waits for success
before continuing. Intended stable candidates then run authenticated production
CLI smoke while the GitHub release remains a prerelease and existing GHCR stable
aliases remain unchanged. Promotion to GitHub stable/latest and GHCR stable
aliases occurs only after both smoke environments pass. A production failure
leaves the versioned candidate available as a prerelease and preserves the prior
stable release and aliases. Prerelease tags and releases explicitly marked as
prereleases never enter production validation or promotion. Configure the
protected public smoke environments before publishing; missing Dev or production
smoke configuration blocks stable promotion. See
[the test framework guide](test/README.md) for coverage and setup.

Deployment lifecycle canaries and their regression fixtures live in the private
[Nistro E2E repository](https://github.com/omnistrate/nistro-e2e-tests).
That repository independently checks the latest stable CLI release on schedules
and manual runs, with all four production lifecycle cases running hourly.
Private canaries use their own environment configuration and do not participate
in CLI release promotion. Run `make test-readme` to execute the documented CLI
examples and configuration checks against a local test API using the real binary.

Creating the draft does not start publication, so maintainers retain control
over when customer-facing artifacts become available. Tags can also be created
manually when necessary:

```bash
git tag v0.1.0
git push origin v0.1.0
```

Create and update require inputs through flags or `--config-file`; there are no
configuration prompts, confirmation prompts, or automatic event watchers.
Optional settings use the defaults shown in command help. JSON files use
underscore keys (for example `model_url`); flags use hyphens (`--model-url`).
Flags override file values. Use `--config-file -` to read JSON from stdin.

```bash
nistro inference create on-demand --model-url Qwen/Qwen2.5-7B-Instruct --max-model-len 32768 --location ANY
nistro inference create scale --config-file inference.json
nistro inference update scale <id> --replicas 2
nistro postgres create on-demand --vcpu 2 --storage-gib 50 --location US
nistro postgres create scale --cloud aws --region us-east-1 --instance-type m7i.large --storage-gib 100 --replicas 1
nistro postgres update on-demand <id> --vcpu 4 --storage-gib 100
nistro postgres update scale <id> --replicas 2 --parameters work_mem=32MB
```

Required create inputs:

| Product/tier | Required fields |
| --- | --- |
| Inference On-Demand | `model_url`, `max_model_len`, `location` |
| Inference Scale | `model_url`, `max_model_len`, `cloud`, `region`, `instance_type`, `replicas` (1–8) |
| Postgres On-Demand | `vcpu`, `storage_gib`, `location`; memory is calculated at 4 GiB per vCPU |
| Postgres Scale | `storage_gib`, `cloud`, `region`, `instance_type`; `replicas` is optional (0–8 standbys, default 1); CPU/memory come from the matching offer |

On-Demand (the API's Base tier) requires `location`: `US`, `EU`, `ASIA`, or
`ANY`. `ANY` selects the cheapest eligible placement across locations; values
are case-insensitive and trimmed. On-Demand accepts location only for placement,
without cloud, region, or instance type. On-Demand inference also does not accept
GPU type; the server selects hardware automatically. Deployments placed with
`ANY` report `Nistro Managed` as their location. Scale create and Postgres offers commands
require cloud and region and do not accept location in flags or JSON configuration;
the server derives it from placement. Inference hardware recommendations require
location and do not accept cloud or region; Scale does not accept `ANY`.

Inference supports Scale replica updates. Postgres On-Demand supports CPU/storage
updates; Scale supports storage, PostgreSQL version, replicas,
and parameters. Provide at least one update field. The CLI checks the deployment
tier before updating; the server validates expansions and version upgrades.

Inspect model and placement options before selecting create/update inputs:

```bash
nistro inference recommend-hardware scale --model-url Qwen/Qwen2.5-7B-Instruct --max-model-len 32768 --location US -o json
nistro inference offers on-demand --model-url Qwen/Qwen2.5-7B-Instruct --max-model-len 32768 --location ANY
nistro inference offers scale --model-url Qwen/Qwen2.5-7B-Instruct --max-model-len 32768 --cloud aws --region us-east-1 --instance-type g5.xlarge --replicas 2 -o json
nistro postgres placements scale
nistro postgres offers on-demand --vcpu 2 --storage-gib 50 --location ANY
nistro postgres offers scale --storage-gib 100 --cloud aws --region us-east-1 --replicas 2 -o json
```

Discovery command inputs:

| Command | Inputs |
| --- | --- |
| Inference recommend-hardware Scale | Required model URL/ID, context length, and location (US, EU, or ASIA); optional quantization and GPU type |
| Inference offers On-Demand | Required model URL/ID, context length, and location (US, EU, ASIA, or ANY); optional quantization; hardware is selected automatically |
| Inference offers Scale | Required model URL/ID, context length, cloud, region, and instance type; optional quantization, GPU type, and replicas (1–8, default 1) |
| Postgres offers On-Demand | vCPU, storage, location; memory is calculated at 4 GiB per vCPU |
| Postgres offers Scale | Required storage, cloud, and region; optional instance type and standby replicas (0–8, plus one primary); compute is resolved from placement |
| Postgres placements Scale | No inputs; lists available clouds, regions, and instance types |

All inference discovery commands and Postgres offers accept `--config-file`.
Inference hardware recommendations are available for Scale.
Recommendation tables show cloud, region, instance type (the API's `sku`), and
GPU type. `postgres offers scale` tables show `estimated_price_per_hour_usd`.
Inference offer tables show `price_per_hour_usd`; Scale quotes cover all requested
replicas (`--replicas` maps to the API's `node_count`). Use a hardware recommendation's
`sku` as `--instance-type` when quoting Scale pricing.
Other CLI tables and hardware selectors omit price information.
Postgres offer tables also omit source; Scale also omits requested CPU and memory.
Postgres offers and create/update responses omit `estimated_price_per_month_usd`
in JSON output.

JSON output preserves other API fields and contains no progress messages.
Placements uses `/v1/postgres/scale/catalog`. Inference placement choices come
from `/v1/vllm/hardware-recommendations`; there is no separate inference placement API.
Inference offers use `/v1/vllm/price-estimates` for both On-Demand and Scale.

Useful commands:

- `nistro login` prompts for email and password, then saves a session for the selected server in `~/.nistro/sessions.json` with owner-only file permissions. Password input is masked. Use `--email` and/or `--password` to skip the corresponding prompts.
- `nistro login --email <email> --password-stdin` reads the password from stdin, for example `printf '%s' "$NISTRO_PASSWORD" | nistro login --email "$NISTRO_EMAIL" --password-stdin`.
- `nistro logout` clears the saved session for the selected server.
- `nistro inference list` and `nistro postgres list` show deployments for the authenticated tenant.
- `nistro inference describe <id>` and `nistro postgres describe <id>` show deployment details.
- `nistro inference delete <id>` and `nistro postgres delete <id>` request deployment deletion.
- List, describe, and delete use the same table formatter as `nistro-ctl`: lists show only summary fields, details redact credentials, and `--output json` returns the complete API response.

Configuration:

- The default REST API server is production: `https://api.nistro.ai`. Override it with `--server` or `NISTRO_SERVER` (for example, `http://127.0.0.1:8080` for local development).
- For the confirmed Dev API, set `NISTRO_SERVER=https://dev-api.nistro.ai`.
- Commands use the session saved by `nistro login`. `NISTRO_TOKEN` can override it for automation. Logout clears the saved session; unset `NISTRO_TOKEN` to stop using that override.
- `NISTRO_EMAIL` and `NISTRO_PASSWORD` can supply login credentials instead of flags.
