# CTFy VPN automatic handoff — 2026-11-13

The latest paused Platform Playground Run (`fe5c88aa-b51b-4967-ac2f-910defe0910f`) launched a VPN target on `172.16.13.0/24` via `node8.tpctf.ctfy.run:41575`. Kali still had the previous profile for `172.16.12.0/24` via `node3.tpctf.ctfy.run:43745`. Its WireGuard interface sent traffic but received no handshake; target DNS and HTTP probes failed. The Pi process also tried `unshare` and received `Operation not permitted`, which is expected for the non-privileged Executor user and is not the VPN repair path.

Authenticated HTTPS GET of the platform's `/api/v1/instances/<id>/vpn-config` for two historical instances returned distinct 289-byte profiles. The same URL without authentication returned HTTP 401. The `start_instance` VPN surface had `config_url: ""`; a subsequent `get_instance` response included the relative configuration URL. No private key was printed or placed in an Agent tool argument.

The existing `ctfy_call_tool` now performs a deterministic post-`start_instance` handoff on the control host. It fetches full instance metadata if needed, constrains the download to the platform's same-origin VPN endpoint, downloads using the existing control-side token, checks active Executor work, retains the prior profile, force-recreates only Kali, verifies its pinned SSH identity, and waits briefly for a WireGuard handshake. It returns a separate `vpn_setup` readiness status. The platform start operation remains succeeded if VPN setup fails; it is not retried. Model/Pi/Kali never receive the platform token or WireGuard private key. The Main/Pi/A2A and Executor business protocols are unchanged.

## Acceptance boundary

| Check | Result |
| --- | --- |
| Historical profile URL authenticated download; no-auth rejection | PASS |
| Real response shape: blank start URL, populated get-instance URL | PASS |
| Safe URL validation, deterministic handoff, active-job gate, prior-profile preservation | PASS in targeted tests |
| Existing CTFy MCP unit tests and local static/encoding checks | PASS |
| Two existing user-opened instances: authenticated fetch and control-host profile switch | PASS: Hidden Admin `b50826a2-...` and UDP Connectivity Check `0d9547de-...` both reported `ready`; no new instance was started |
| Kali interface, instance routes, split DNS configuration | PASS: `wg0` used `172.16.29.254/32` then `172.16.13.254/32`; routes matched `AllowedIPs`; Docker default route remained on `eth0` |
| WireGuard handshake for either active instance | FAIL: sent encrypted traffic, received zero bytes, latest handshake remained `0`; `vpn_setup.status=handshake_pending` for both |
| `.internal` resolution and target HTTP/UDP traffic | NOT VERIFIED: VPN handshake was absent; Hidden Admin DNS lookup failed |
| Windows SSH tunnel, Executor HTTP, installed code, PostgreSQL | PASS: pinned SSH key, Executor health/capabilities, 27 source hashes, both containers healthy after profile switches |
| Deterministic Main and Pi tool proxy to Kali | PASS: isolated PostgreSQL integration test, no model or challenge traffic; does not prove VPN target access |
| Existing Run status and Kali identity after control restart | PASS: 14 paused and 3 recovering Runs unchanged; SSH key and local credentials hashes unchanged; new API/Worker/Runner started with `--no-recover` |
| Platform `start_instance` to handoff in one live Agent call | NOT VERIFIED: acceptance used a synthetic start response with real `get_instance`, authenticated profile download, and real Kali deployment; no extra platform instance was created |
| `ctfy-callback` from challenge side | NOT VERIFIED: no safe challenge-side callback source was available |

The two active instances were in separate VPN subnets and required different profiles. They were tested sequentially; the most recent UDP instance profile remains installed. Container UDP egress and return traffic to a public DNS server worked, and ordinary HTTPS from Kali returned HTTP 200, so Docker networking is not globally broken. The two platform WireGuard endpoints did not answer the authenticated handshake. CTFy `get_instance_status` still reported `ready` for both IDs after the tests while `list_instances` returned an empty list. `get_me` was denied because the token lacks `profile:read`, so the same-team relationship could not be checked through that tool. Platform-side instance/peer registration and path-specific UDP reachability need checking. No private key, token, exploit, flag, or challenge payload was logged or submitted.
