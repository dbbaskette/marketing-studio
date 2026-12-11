# Local-network access

Marketing Studio can serve its responsive interface and all four studios to a
phone or tablet on the same trusted local network. Everything runs on the host
computer; nothing needs installing on the phone.

## Connect

1. Connect both devices to the same trusted network.
2. Run `marketing-studio start --all --lan` to start it in the background, or
   `marketing-studio serve --lan` to keep it in this terminal. If Marketing Studio
   is already running without phone access, use `marketing-studio restart --all --lan`
   instead. With phone access already enabled, `marketing-studio open --lan` reuses
   it, and `marketing-studio open --no-open` shows both private links in a terminal.
   Pipes and `--json` receive addresses without session keys.
3. Follow the private phone link printed in that terminal. After shared setup,
   the computer's own home page also offers **Continue on your phone**: scan its
   QR code with the phone's camera, or use **Copy link**.
4. Open a studio from the phone's home page. Its network address is supplied automatically.

The QR code is drawn on the computer by the page itself, from a small encoder in
`qr.js`: nothing is fetched or sent to make it. It holds the same private link, so
keep it out of sight of others. It is shown only on the computer's own (loopback)
home, never on the phone's and never in logs or JSON output. Its text alternative
names it for a screen reader.

The phone's home shows neither the private link nor the terminal note. It says
instead: "You are connected from another device. Work and the assistant stay on
the computer."

With phone access on, a studio opened on the computer still opens at its loopback
address, `127.0.0.1`. Only a studio opened from the phone goes through a network
bridge, which starts then. The bridge marks requests it carries to Marketing Studio,
so the home page knows which device asked. Each studio's **Marketing Studio** link
leads back to the home page on the same device.

Copy the whole link, including its fragment. A bare address loads the interface
but cannot read or change your work. Browsers retain the session key for that tab;
if a new tab asks to reconnect, reopen the private link. Copy support varies on
HTTP: if automatic copying is unavailable, the link is selected for manual copying.
Do assistant and Google sign-in on the host computer before using them from a phone.

To choose an interface explicitly, use the host's private IPv4 address:

```sh
marketing-studio serve --lan 192.168.1.20 --port 8765
```

The address is an example; use your own computer's address. `--port` selects the
Marketing Studio port. Each studio opened through Marketing Studio gets a separate
network port automatically. Address discovery follows the default network route;
with a VPN or several interfaces, choose the Wi-Fi address explicitly.

## Access boundary

Network access is an explicit, per-session CLI option. The default launch remains
loopback-only. The network bridge binds one private IPv4 interface; wildcard,
public, loopback, and hostname values are refused. Native studio servers stay on
loopback with their existing token and origin protections. Each bridge has one
fixed native destination and checks the network Host, session key, request origin,
method, and body size before forwarding. Studio launches are reused within the
session. No session links are saved in shared settings or ordinary logs; redirected
CLI JSON includes only an address. A private link is available in a personal terminal
or through an authenticated home API.

The link gives full access to the studios' work: its pages, files, settings that
name no folder, and explicit assistant jobs. Only the folders of the host computer
are kept to that computer (see [What a phone can change](#what-a-phone-can-change)).
It is not a read-only sharing link or a multi-user login.
**HTTP is unencrypted. Use a trusted network and keep the links private.** Do not
port-forward or expose these listeners to the internet. No TLS certificate,
remote tunnel, account, or cloud service is provisioned. Stop Marketing Studio to
close its bridges and owned processes; independent studio launchers remain local.
Restarting generates new session links. Existing project files stay on the host.

## What a phone can change

Everything the studios do is done from a phone as on the computer, except what names
a folder on the computer. The network bridge marks every request it carries
(`X-Marketing-Studio-Via: network`), and Marketing Studio, each studio's setup page and
the studios read that mark:

- **Set-up and folder settings are done on the computer.** In Shared settings a phone
  cannot change **Workspace folder** or **Installed skill folder**, nor a studio
  installation folder. Presentation Studio and Training Studio refuse their own set-up
  (moving or joining a workspace) from a phone with a sentence to do it on the computer.
  Their Settings say "The set-up is changed on the computer that runs …" in place of
  **Change the set-up**. Where the team repository moved, they say "Joining it is done on
  the computer that runs …" in place of **Join it**. A studio that is not set up yet shows
  a phone no set-up form: it says to set it up on the computer, and goes on to Home by
  itself once that is done. A form whose other settings changed is still saved from a
  phone, as long as each folder setting is left as the form showed it.
- **A repository is given only as a web address of another computer.** From a phone,
  **Brands folder or repository**, **Brand skill Git repository**, the team repository and
  the deck studios' **Brand skill** repository take only an `https://` or `ssh://` address,
  or the `user@host:path` form, on another computer. A folder, `file://`, `http://`, or an
  address of the computer the studios run on (`localhost`, a loopback address or its own
  name) is set only on that computer. In the deck studios, a brand skill repository that
  cannot be read is said without Git's own reason, which can name hosts and ports.
- **Installed brands are listed by name.** The Brand card and **Get brands** tell a phone
  each brand skill and its brands by name, with their variants, never a folder; the deck
  studios' Settings name no brand skill's folder to a phone. A skill folder a phone names
  is refused unread, except the one already saved, sent exactly as saved or as the form
  showed it. Brands authoring stays on the computer.
- **The brand skill is installed and upgraded on the computer.** Presentation Studio and
  Training Studio refuse a phone that asks to install or upgrade the brand skill
  (`/api/brand/install`): "Install or upgrade the brand skill on this computer itself:
  from a phone, neither is started." Their sheet says where it is done and offers only
  **Cancel**. The studios' own **Upgrade**, **Update the skills** and **Restart** are
  answered as before.
- **No sentence names a folder.** In Marketing Studio and each studio's setup page,
  where the reason would name one, a phone is told "That could not be done here. See why
  on the computer the studios run on." The studios' own refusals and advice reach a phone
  as they are. In what Presentation Studio and Training Studio show a phone of set-up,
  the brand and the skills' upkeep report, a folder is left out, and a sentence that
  names one, such as the one saying a skill link is broken, is said as "The reason names a folder on this computer, so it can be seen only on that computer itself."
- **Bring in and folder sources stay on the computer.** Presentation Studio and Training
  Studio refuse **Bring in** from a phone before any folder is read. A studio's source
  picker refuses a folder on the computer; a Google Drive folder link and uploads are
  still taken.
- **A Gemini API key is given on the computer**, in Marketing Studio and in each studio's
  setup page.

## What a phone is shown

A phone is not shown the folder paths of the computer. Marketing Studio's page and each
studio's setup page answer a phone with words in place of each one:

| Where | On the computer | On a phone |
| --- | --- | --- |
| Shared settings: **Workspace folder**, **Installed skill folder**, and a brands folder, brand skill repository or team repository saved as a folder | The folder | "Set on the computer" |
| Studio installation folders, in Shared settings | The folder set, and as a hint the one found | "Set on the computer", and as a hint "a folder on the computer" |
| A studio card's Details: its workspace folder, and where **Connect** would move its work | The folder | "a folder on the computer" |
| The message after **Connect**, and after a storage change prepares the studios | The folders | "a folder on the computer" |
| This computer: where Git and the other tools were found | The path | "Found on the computer" |
| The Document Library's folder | "Kept in *the folder* on this computer." | "Kept in its folder on this computer." |
| Add existing work: each studio's remembered workspace | The folder | "a folder on the computer" |

A sentence that names one of these folders, such as a studio card's "Works in …", is
said to a phone as "The details name a folder on the computer the studios run on, so
they are shown only there." A repository given as an `https://` or `ssh://` address, or in the
`user@host:path` form, of another computer is not a folder and is shown as it is; one
saved as an address of the computer the studios run on is hidden as a folder is. A phone
that leaves "Set on the computer" in a field changes nothing there, and a field it does
change is judged as before. On the computer every folder is shown as before.

Kept on purpose: in Presentation Studio and Training Studio a deck's or a training's
folder path is still its id in the studios' lists and pages, on a phone too, because the
pages address the work by it.

`marketing_studio/home_routes.py` (re-exported by `page.py`) and
`core/studio_core/onboarding.py` list, route by route,
where an answer holds a folder and what a phone is given in its place (`PHONE_HIDES`).
The walk tests ask every route from a phone and fail if any answer names a folder, or if
a list is incomplete.

## If your phone cannot connect

- Keep the host awake and the Marketing Studio terminal running.
- If the host firewall asks, allow incoming connections for the Python runtime
  running Marketing Studio. Studio ports are assigned dynamically; a rule for only
  one port will not cover all studios. Do not disable the firewall globally.
- Guest Wi-Fi and access-point client isolation may block device-to-device access.
  Use a network that permits it.
- If the network address changes, stop and restart with `--lan`, then copy the new
  link. The bridge does not silently follow changing interfaces.
- If another studio is already running independently, use its existing local page
  or close it before launching through Marketing Studio. Existing workspaces are
  never moved to enable phone access.
- Long actions answer at once and carry on in the background, which the page
  follows: Infographic Studio's planning and page builds, and Blog Studio's sends to
  Google, Google Doc intake and library adds with links. The phone bridge waits up to
  four minutes for reading research sources, Presentation Studio's folder or
  spreadsheet for a new deck, and Infographic Studio's remote source previews. Other
  requests keep the 100-second limit. If a connection times out, work may still
  finish on the computer: reopen the saved work and check it before retrying. The
  bridge never resubmits a request.
- A file or picture refused as too large says how large a file the network link takes
  there. The bridge allows each studio address exactly what that studio's own server
  allows: for example a 12 MB request for a Training Studio or Presentation Studio
  source, 1 MB for a saved Training Studio section, 28 MB for a slide picture, 120 MB
  for a new deck's form, 24 MB for Infographic Studio's sources and actions, and
  15 MiB for Blog Studio. Pages send files base64-encoded, a third larger, so the
  sentence names three quarters of the limit: about 9 MB for a source.

## Verification

`tests/test_network.py` uses disposable settings and loopback-only bridge fixtures
to check authentication, exact Host/Origin checks, duplicate headers, request size
limits, fixed targets, key rotation, unavailable children, CLI redaction, reuse,
and shutdown. It keeps every bridge size limit equal to the studio's own limit, and
checks which link the computer and the phone are each given. `tests/test_qr_code.py`
reads each QR code back with a separate decoder. Native launch acceptance also opens and authenticates the studios'
real HTTP servers through the bridge using synthetic workspaces and no
provider jobs. Responsive visual checks cover narrow forms and home pages; physical
phone connectivity still depends on the network and host firewall.
