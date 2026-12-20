---
name: minimal-networking
description: Use when previewing a dev server running inside a Minimal box or session, publishing or forwarding a port from a min box, reaching a box by its .min.internal name, choosing a box's --network mode, restricting what a box can reach with egress rules, reaching the host or another box from inside one, running min finalize-install so box names resolve, or when a box or session name does not resolve. Do not use for general nginx, proxy, or networking questions unrelated to Minimal, production ingress, Docker, or Kubernetes networking.
---

# Minimal box networking

These skills describe Minimal 0.8. On a 0.7 install, read
https://minimal.dev/docs/0.7 instead.

The reference documents every flag and command here. Read it instead of
guessing.

| Activity | Reference |
|---|---|
| `--network`, egress and ingress flags on `min session start`; `min box show --network`; `min net forward`; `min finalize-install` | https://minimal.dev/docs/reference/cli-min |
| Network modes, and which host enforces egress | https://minimal.dev/docs/concepts/supply-chain-and-sandboxing |
| What network a task box gets | https://minimal.dev/docs/reference/tasks |
| `[host-exposures]`, the VM's proxy port | https://minimal.dev/docs/reference/cli-minvmd |
| Daemon flags: pinning the proxy port, the egress deny-all opt-out | https://minimal.dev/docs/reference/cli-minimald |
| `min net expose` inside a box | https://minimal.dev/docs/reference/sandbox-operations |
| Linux host where no box can start (user namespaces) | https://minimal.dev/docs/reference/linux-host-setup |

## Pick the mode at start

Pass `--network <none|host_ip|own_ip>` to `min session start` or
`min box start`. Without the flag, the box takes the entry's `network.mode` in
`minimal.toml`, or `host_ip` when the entry sets none. `host_ip` shares the
network of the machine `minimald` runs on. On macOS and
`--provider local-minvmd`, that is the VM's network. `own_ip` gives the box
its own address and network namespace, and it is the only mode that takes
`--ingress`. `none` has no network. Write the underscore spellings. `no-net`,
`host-net` and `own-ip` still work but print a hint. A box keeps the network
and rules it started with. To change them, start a new box.
`min box show <box> --network` prints what a box ended up with, including
ports published at runtime.

## See a dev server running in a box

Choose by what the user already has:

- **Any mode, server already running:** `min net forward <box>
  <local>:<port>` puts the box's port on `localhost:<local>`. It dials
  `127.0.0.1:<port>` inside the box, so a localhost-only bind works. The
  forward needs no restart and nothing installed in the box, and it stays in
  the foreground until Ctrl-C. A `<local>` of `0` picks a free port. Offer
  this first. It does not resume a stopped box.
  `min box resume --detach <box>` does that.
- **The name route:** `http://<box>.min.internal:<port>/`. The start result
  line and the `Box names:` line at the end of `min ls -o wide` say how a name opens on
  this machine. Either it opens at its name, or the line says to open it
  through the HTTP proxy at `127.0.0.1:<port>`. Below, `<proxy>` means that
  address. The proxy port is `7654` unless that port was busy, so read it
  rather than assume it. To go through the proxy, run `curl -x
  http://<proxy> http://<box>.min.internal:<port>/`, or start a browser with
  `--proxy-server=http://<proxy>`. A `host_ip` box answers at its name on any
  port it listens on, with nothing to publish.
- **`own_ip` box:** publish ports. `--ingress <ext>:<int>` at start, or
  `network.ingress` in the entry, puts the port on `<address>:<ext>` on the
  host. `<address>` is the box's `ADDRESS` in `min ls -o wide`
  (`loopback_address` in `-o json`). Before `min finalize-install`, every box
  uses `127.0.0.1`. After it, each box has its own reserved local address,
  and its name resolves to that address. The server must bind all addresses
  (`0.0.0.0`, `--host` for Vite and Astro). `--dynamic-ingress allow
  --dynamic-range <lo-hi>` lets the box publish later. Run `min net expose
  <port>` inside it, or let `min` publish any listener inside the range on
  its own. The proxy and a direct connection both refuse a port the box did not
  publish.

A start refuses an `--ingress` host port that something on this machine
already holds, and names the holder and the next port up. Before
`min finalize-install`, all boxes share `127.0.0.1`, so two boxes cannot
declare the same host port.

## Decide what a box can reach

- An `own_ip` box with no egress rules reaches no external address. Its
  start prints one line that says so. Open it with `--allow-dns-hosts <host>`
  (that host by name, and no address directly), `--allow-service <name>`
  (every host of a Service Library service, such as `github`),
  `--allow-subnets <cidr>`, or `--allow-subnets 0.0.0.0/0` for everything.
  Narrow with `--deny-subnets` and `--allow-protocols`. `--deny-all-egress`
  combines with those two and conflicts with `--allow-subnets`,
  `--allow-dns-hosts` and `--allow-service`. The list flags add to the
  entry's `network.egress` lists, `--allow-protocols` replaces the entry's
  list, and `--deny-all-egress` drops the entry's allow lists.
- Every host enforces the rules of an `own_ip` box. For `host_ip`, a
  VM-backed host enforces the rules of all running `host_ip` boxes together,
  so one can reach what another allows. On Linux with the `local` provider,
  a host with the classifier from `min finalize-install` refuses a `host_ip`
  box with rule lists. A host without the classifier runs the box and does
  not enforce its rules. Use `own_ip` when the rules matter.
- When a tool fails behind an allow list, `min box show <box> --network`
  lists the names the box looked up and was refused.
- `min task run` takes `--network`, `--ingress` and the egress flags.
  Without `--network`, it uses the task's `network.mode`, then the mode in
  `[defaults]`, then `host_ip`. On a VM-backed host, which every macOS host
  is, it refuses `own_ip` for a box with no written name. Pass
  `--name <name>` or set the task's `[box] name`. `min run <task>` inside a
  box takes that box's mode, as the tasks reference above describes.

## Reach the host or another box from inside

- `host.min.internal` is the host. A `host_ip` box on a native Linux host
  shares the host's network and reaches host services directly.
- A box on a VM host (every macOS host), and an `own_ip` box on any host,
  reaches the host only at a port that `[host-exposures]` opens in
  `~/.config/minimal/config.toml`, the client `config.toml` whose folder
  `min dirs` prints:

  ```toml
  [host-exposures]
  devserver = { port = 8787 }
  ```

  `proto` is `tcp` or `udp`, and defaults to `tcp`. `minvmd` reads the change
  within a second, with no restart. Then
  `curl http://host.min.internal:8787/` works from a `host_ip` box. An
  `own_ip` box also needs an egress rule for the host:
  `--allow-dns-hosts host.min.internal`, or an `--allow-subnets` range that
  covers its address. A deny-all box reaches no exposure.
- `127.0.0.1` inside a box on macOS is the VM's or the box's loopback, not
  the host's.
- Peer boxes resolve by name inside a box: `curl
  http://<peer>.min.internal:<port>/` reaches a `host_ip` peer, or a port an
  `own_ip` peer published. An `own_ip` box also needs an egress rule that
  names the peer.

## Names and sharp edges

- A box name is one DNS label. `host`, `local`, `localhost`, `minimald` and
  `self` are reserved, and `min` refuses a name shaped like a box id.
  `min box rename <box> <new>` gives a box a new name and keeps its id, so
  `<new>.min.internal` is its hostname from then on.
- `min finalize-install` is the one root step. `--show` lists what the
  machine is missing and runs nothing, `--show --script` prints the script,
  and `--undo` removes it. Until it runs, names work only through the proxy.
- After an upgrade, an older box-name service can refuse the daemon. A new
  box in a VM then fails to start with a message about Minimal's DNS
  service. `min finalize-install --show` names it, and `min finalize-install`
  replaces it.
- Own-address boxes take addresses from `100.64.0.0/16`. A VPN in
  `100.64.0.0/10`, such as Tailscale, can break their connections.
- Minimal has no IPv6 path. Every host refuses `min net expose --public`, so
  for a public URL bring your own tunnel, such as cloudflared or ngrok,
  pointed at a forwarded or published port. Do not tunnel the proxy port
  itself, which reaches every box by name.
