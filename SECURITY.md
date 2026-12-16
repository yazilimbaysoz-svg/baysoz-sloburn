# Security Policy — baysoz-sloburn

**Baysöz Labs** — baysozlabs@proton.me

## Supported Versions

| Version | Supported |
|---|---:|
| 0.1.x | yes |

## Security Model

`baysoz-sloburn` is an offline, local CLI/library. It:

- reads local policy/sample files provided by the user;
- performs deterministic in-memory validation and math;
- writes reports to stdout or an explicit output path.

It does **not**:

- make network requests;
- execute shell commands;
- load plugins or remote code;
- use `eval`/`exec`;
- collect telemetry.

## Threat Considerations

- **Malicious YAML**: mitigated by `yaml.safe_load` (no arbitrary object constructors).
- **Malformed inputs**: strict type/shape checks raise `PolicyError`; CLI returns exit code 2.
- **Path output**: `--output` writes only to the explicit user-provided path.
- **Supply chain**: minimal runtime dependency (`PyYAML`); CI runs `ruff` and `semgrep` with blocking gates.

## Reporting a Vulnerability

Report security issues privately to **baysozlabs@proton.me**.

Please include:
- affected version (`sloburn --version`)
- reproduction input
- impact assessment
- suggested fix (optional)

We will acknowledge reports and ship a patched release as soon as practical.
