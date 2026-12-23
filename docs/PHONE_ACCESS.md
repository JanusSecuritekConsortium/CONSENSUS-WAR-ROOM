# Phone access: submit proposals and read verdicts from a phone

The phone page is a small web page served by the CONSENSUS PC. From the phone's
browser you sign in with your operator profile and PIN, write a proposal, and
read the verdict when the tribunal has finished.

The PC must be on, with Msty running, because the models live there. The phone
only shows the page.

## What you need once

1. **Operator profiles.** The phone page uses the same profiles and PINs as the
   lock before boot (docs/OPERATOR_LOCK.md). Without at least one profile the
   page refuses to start. Create them with `tools\launchers\manage_users.cmd`.
   To keep them for the phone page only, so the PC opens without the check,
   choose **5 PC check on/off** in the same menu.
2. **Tailscale on the PC and on the phone.** Tailscale is a private network
   between your own devices: the phone can reach the PC from anywhere, and
   nothing is opened to the internet. Install it from tailscale.com on both,
   and sign in to the same Tailscale account on both.

## Opening the page

1. On the PC, run `tools\launchers\start_phone_page.cmd`. It prints an address
   such as `http://100.x.y.z:8891/`.
2. On the phone, with Tailscale switched on, open that address in the browser.
   The PC's Tailscale name works too: `http://<pc-name>:8891/`.
3. Choose your name, type your PIN, sign in.

The page stays available while that window on the PC is open. Closing the
window closes the page and signs every phone out.

### How the phone reaches it (Tailscale Serve, since 10.20.1)

The page listens on the PC only (`127.0.0.1`). At each start the launcher asks
Tailscale to pass connections to the PC's Tailscale address, on port 8891, on
to the page (`tailscale serve --bg --tcp=8891 tcp://127.0.0.1:8891`). Tailscale
keeps this across restarts. Before 10.20.1 the page listened on the Tailscale
address itself, and the phone could not open it: Windows puts the Tailscale
network on its Private profile, and the firewall let the page's Python in only
on Public networks. A firewall rule needs an administrator; Tailscale Serve
does not, and only your own Tailscale devices can use it (it is not Funnel, so
nothing opens to the internet).

- To see it: `tailscale serve status`.
- To undo it: `tailscale serve --tcp=8891 off`. Then the launcher needs
  `--host tailscale` again, and the firewall rule.

### Starting it at Windows sign-in

Put a shortcut to `tools\launchers\start_phone_page.cmd` in the Windows Startup
folder (Win+R, `shell:startup`), set to start minimized, with
`G:\CONSENSUS_SYSTEM` as its start folder. The page then opens at each sign-in,
as a minimized window on the taskbar. The launcher waits up to 5 minutes for
Tailscale to connect (since 10.2.1). To stop it starting, delete the shortcut.

## What the page does

- **Submit** a proposal (up to 4,000 characters). It becomes an ordinary
  tribunal deliberation with your name on it. One deliberation runs at a time;
  while one is running, a new proposal is refused, and the page says why (since
  10.2.0): another phone vote, one waiting for your answers (the page then shows
  it and puts the cursor in its answer box), a vote sent from MCP or the web, or
  the desktop window, a talk or a monolith's voice using the voters. On local
  models a deliberation can take up to an hour.
- **Recent** lists the proposals submitted from phones, by anyone, with who
  submitted each one, its state, and the verdict, confidence and reason once
  finished. While a vote deliberates, a small line shows its round, the voter
  answering and when progress last happened (since 10.2.0). It refreshes every
  30 seconds.
- **Cancel this vote** stops a proposal from a phone that is still waiting or
  deliberating (since 10.1.0). It asks first, then the vote stops within
  seconds, also while a voter is answering, and shows "Cancelled"; nothing is saved as a verdict.

The page does not show the War Room, the voters' full arguments, or decisions
made at the desktop.

## Safety

- The page listens only on this PC (`127.0.0.1`) or on the one address you
  give it. It refuses to listen on every network. With `tailscale-serve` it
  listens on this PC only, and Tailscale passes on visits from your own
  Tailscale devices.
- Never forward a router port to it or put it on the public internet. The
  connection is plain web traffic, protected only by Tailscale's encryption, and
  a PIN is short.
- Wrong PINs from the phone count toward the same growing wait as at the PC.
- A sign-in lasts 12 hours. Removing a profile ends its phone access at once.

## Settings

Stored in `.env` or the environment:

- `CONSENSUS_PHONE_HOST`: `tailscale-serve` (this PC only, reached through
  Tailscale Serve; the launcher's choice since 10.20.1), `tailscale` (listen on
  this PC's Tailscale address; needs a firewall rule for the Private profile),
  or one private address. Default `127.0.0.1` (this PC only, for testing). The
  launcher's `--host` wins over this setting.
- `CONSENSUS_PHONE_PORT`: default `8891`.
