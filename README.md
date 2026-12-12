# RetroStream on Tower

One Docker container runs Sunshine, RetroArch, DOSBox and Wine. Moonlight on Apple TV displays the library and sends the Xbox controller input back to Tower. No router changes or public web panel are needed.

## Deployment from a Mac

The image targets Linux amd64 with an NVIDIA GPU, NVIDIA Container Toolkit and Docker Compose. The example expects the SSH alias `tower`, the NVIDIA runtime, Linux input group 71, and the device paths in [compose.yaml](compose.yaml). Check these values for your host. Games, BIOS files and credentials are supplied separately.

1. Copy `.env.example` to `.env` and set `TOWER_IP` to the host’s LAN IPv4 address. Keep this file private.
2. Push changes to `main`. [GitHub Actions](https://github.com/dkubatko/RetroStream/actions/workflows/image.yml) builds and tests the image, then publishes `ghcr.io/dkubatko/retrostream` with the full commit SHA and `latest` tags.
3. Run `./deploy` after the build passes. It pulls the current commit’s image, checks its revision and updates the RetroStream Compose project. The deployment uses the existing named volumes. No source checkout or build runs on the server. To roll back, use `./deploy <previous-commit>` with a previously published revision and compatible Compose file.

The optional `./build` command builds a development image on your local Docker engine. The service publishes TCP 8790 for browser pairing. Streaming ports bind to the LAN IP. Use a trusted network and keep the ports off the public internet.

## Play

1. Pair the Xbox controller in Apple TV Settings → Remotes and Devices → Bluetooth.
2. Install [Moonlight](https://apps.apple.com/us/app/moonlight-game-streaming/id1000551566). Manually add the server LAN IP on the home network.
3. Open **Pair Apple TV.command** on this Mac and enter Moonlight’s PIN. The Mac needs SSH access to Tower. Select 720p, 60 fps, SDR for the first test.
4. Choose **Christmas Tree**. Move the tree with the D-pad and press the two face buttons for sound. Choose Quit Game in Moonlight before switching games.
5. In **Кузя Новый год**, let the intro finish. Move the pointer with the left stick. A clicks and B right-clicks. The D-pad sends arrows, Menu sends Enter and View sends Escape. The village changes with the date. Minesweeper is a separate Windows mouse test.

## Exit or change games

Save first. Press Play/Pause on the Apple TV remote, double-tap Back/Menu, or press LB + RB + View + Menu together on the Xbox controller. This returns to the library and leaves the game running. Select its tile and choose **Quit App**. Selecting another game offers **Quit Running App and Start**.

## Mac and input

On the same LAN, install [Moonlight for Mac](https://github.com/moonlight-stream/moonlight-qt/releases/latest). Add `Tower.local` or the server LAN IP, then run **Pair Mac.command** on this Mac. Pair one client at a time. Use a gamepad or the Mac keyboard and mouse. Sunshine passes the virtual keyboard and mice to the active game. The Xbox controller remains available. The stream is LAN-only. There is no browser player.

Кузя runs in a 640×480 window at the origin of its own virtual desktop. Only that window is enlarged to 960×720 inside the 720p stream. Pointer coordinates stay in the original window.

## Browser pairing

Open **Open RetroStream.command** on this Mac to authorize the default browser. It checks Tower’s local certificate over SSH and opens the first working address among `tower`, `tower.local` and the server LAN IP on port 8790. The certificate is self-signed. The helper prints the SHA-256 fingerprint for comparison. Bookmark the address that opens. Authorization lasts 30 days for that browser and hostname. The one-use link expires after five minutes.

Select the server in Moonlight. Check the pending device name and address in the browser and enter the four-digit PIN. The page only handles pairing. The Sunshine administrator API remains internal.

## Library

The Docker volume `retrostream_games` holds the library. The service mounts it read-only. `retrostream_state` holds pairing credentials, saves, BIOS files, and writable PC installations. A PC folder gets copied on first launch. Keep both volumes when updating. There is no automatic backup in this project.

Use `./import-game nes "/path/to/Game.nes"` from this directory on the Mac, then open **Refresh Games.command** when idle. Refresh interrupts an active session. Supported folder names and extensions are in [library.py](runtime/library.py). CD games need all referenced tracks, and some systems require BIOS files under `/home/ubuntu/bios` in the state volume.

For a trusted portable 32-bit Windows game, put the relative path of its EXE in a UTF-8 file called `launch.txt` beside the game files. Run `./import-game windows "/path/to/Game Folder"`. For DOS use `dos` and a DOS-compatible filename. These defaults target older titles. Installers, disc checks and custom controls can need individual setup.

## Maintenance

Use `./tower-ssh docker stop retrostream` and `./tower-ssh docker start retrostream` to pause and resume the service. Keep the volumes intact. Games share a user account and the container has access to virtual input devices. Only import trusted games.

For a compatible Russian Jul99 CD, the game folder contains the extracted CD under `cd`, the files from data1.cab flattened into the parent, and `launch.txt` pointing to Jul99.exe. [hugo.py](runtime/hugo.py) configures the CD paths and [cnc-ddraw](https://github.com/FunkyFr3sh/cnc-ddraw) for the 4:3 display.
