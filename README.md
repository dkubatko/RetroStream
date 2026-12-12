# RetroStream on Tower

One Docker container runs Sunshine, RetroArch, DOSBox and Wine. Moonlight on Apple TV displays the library and sends the Xbox controller input back to Tower. No router changes or public web panel are needed.

## Deployment from a Mac

The image targets Linux amd64 with an NVIDIA GPU, NVIDIA Container Toolkit and Docker Compose. The example expects the SSH alias `tower`, the NVIDIA runtime, Linux input group 71, and the device paths in [compose.yaml](compose.yaml). Check these values for your host. Games, BIOS files and credentials are supplied separately.

1. Copy `.env.example` to `.env` and set `TOWER_IP` to the host’s LAN IPv4 address. Keep this file private.
2. Push changes to `main`. [GitHub Actions](https://github.com/dkubatko/RetroStream/actions/workflows/image.yml) builds and tests the image, then publishes `ghcr.io/dkubatko/retrostream` with the full commit SHA and `latest` tags.
3. Run `./deploy` after the build passes. It pulls the current commit’s image, checks its revision and updates the RetroStream Compose project. The deployment reuses the existing host folders. No source checkout or build runs on the server. To roll back, use `./deploy <previous-commit>` with a previously published revision and compatible Compose file.

The optional `./build` command builds a development image on your local Docker engine. The service publishes HTTPS on TCP 8790 for the library, browser player and pairing. Streaming ports bind to the LAN IP. Use a trusted network and keep the ports off the public internet.

## Web library and browser play

Visit **https://tower:8790/**, **https://tower.local:8790/** or use the LAN IPv4 address on port 8790. The certificate is self-signed. Check its fingerprint with the server administrator before trusting it. The default login is `admin` / `admin`. Change `RETROSTREAM_USER` and `RETROSTREAM_PASSWORD` in the container configuration. The Mac deployment helper preserves these variables from the existing container. Keep the service on a trusted LAN. Sessions expire after seven days or a container restart.

Sign in to search, edit titles and covers, mark favorites, hide or restore games, upload a single console ROM, or rescan the mounted library. Hidden games and their saves stay on disk. Choose **Play in browser** and click the picture for keyboard input. Use the arrow keys, Z, X, Enter and right Shift for the NES demo. PC games accept mouse and keyboard. Standard browser gamepads map to keyboard and mouse controls. Save first, leave fullscreen with Escape and select **Exit game**. A disconnected browser can resume in the same login for about 90 seconds.

The experimental browser player uses HTTPS for JPEG frames at up to 30 fps, stereo PCM audio and input. It uses more LAN bandwidth than the hardware-encoded Moonlight stream. Both players use the same display, one at a time.

## Apple TV and Mac

1. Connect the controller in Apple TV Settings → Remotes and Devices → Bluetooth. Install [Moonlight for Apple TV](https://apps.apple.com/us/app/moonlight-game-streaming/id1000551566) or [Moonlight for Mac](https://github.com/moonlight-stream/moonlight-qt/releases/latest).
2. Add the LAN address in Moonlight. In the web library select **Pair device**, verify the requesting device and enter the four digits shown by Moonlight. Already paired devices can skip this step.
3. Open the **RetroStream** tile. Use the D-pad to browse, A to launch, X to search, Y to favorite and the bumpers to switch views. On a keyboard use arrows, Enter, slash, F and Page Up/Down.
4. Save before leaving a game. Click both thumbsticks together or press F10 to return to the launcher. B or Escape clears filters, then exits the launcher. If you disconnect with a game running, choose **Quit App** in Moonlight to release the display.

Christmas Tree tests movement and sound. In Кузя Новый год, let the intro finish. Move the pointer with the left stick. A clicks and B right-clicks. The D-pad sends arrows, Menu sends Enter and View sends Escape. The game runs on its own desktop and the 640×480 game area scales to 960×720 centered in the stream.

## Library

The library lives in `/mnt/user/media/games` under per-platform folders. Web uploads, Mac imports and qBittorrent imports all use that library. `/mnt/user/appdata/retrostream` holds catalog metadata, pairing credentials, saves, BIOS files and writable PC installations. A PC folder gets copied on first launch. Keep both folders when updating. There is no automatic backup in this project.

Use `./import-game nes "/path/to/Game.nes"` from this directory on the Mac, then choose **Rescan** in the web library. Supported folder names and extensions are in [library.py](runtime/library.py). CD games need all referenced tracks, and some systems require BIOS files under `/home/ubuntu/bios` in appdata.

For a trusted portable 32-bit Windows game, put the relative path of its EXE in a UTF-8 file called `launch.txt` beside the game files. Run `./import-game windows "/path/to/Game Folder"`. For DOS use `dos` and a DOS-compatible filename. These defaults target older titles. Installers, disc checks and custom controls can need individual setup.

### Optional RetroArch cores

RetroStream detects additional cores in `.config/retroarch/cores` under its appdata directory. Place the Linux amd64 [Libretro builds](https://buildbot.libretro.com/nightly/linux/x86_64/latest/) of `mupen64plus_next_libretro.so` and `ppsspp_libretro.so` there to enable Nintendo 64 and PSP respectively. Extract [PPSSPP system assets](https://buildbot.libretro.com/assets/system/PPSSPP.zip) under `bios` so the assets live in `bios/PPSSPP`. Restart RetroStream after installing cores. Full-size PSP images can be imported via the share or download queue. The browser upload limit remains 64 MB.

## Maintenance

Use `./tower-ssh docker stop retrostream` and `./tower-ssh docker start retrostream` to pause and resume the service. Keep the appdata and games folders intact. Games share a user account and the container has access to virtual input devices. Only import trusted games.

For a compatible Russian Jul99 CD, the game folder contains the extracted CD under `cd`, the files from data1.cab flattened into the parent, and `launch.txt` pointing to Jul99.exe. [hugo.py](runtime/hugo.py) configures the CD paths and [cnc-ddraw](https://github.com/FunkyFr3sh/cnc-ddraw) for the 4:3 display.

## Discovery and imports

**Discover → Games** searches [LaunchBox](https://gamesdb.launchbox-app.com/) for box art, release year and details. Exact title and platform matches are applied automatically. Use **Details → Find artwork and details** to correct a match. Titles are sent to the catalog for matching. Images are cached privately in appdata. A matching cover may be unavailable. Console artwork can also use [Libretro thumbnails](https://github.com/libretro-thumbnails/libretro-thumbnails).

**Discover → Releases** searches the configured Prowlarr indexers. Review the release name, platform, size and seeding requirements before choosing Download. The chosen platform tells the importer how to handle the files. Results can include releases for other systems. Only use trusted, authorized downloads.

**Settings** tests and stores the qBittorrent login. Credentials are stored as plain text in the private appdata folder. Trusted games and administrators with access to that folder can read them. Change the default RetroStream password before connecting. The internal connections to Prowlarr and qBittorrent use HTTP on the trusted Tower network. No API keys or download URLs are sent to the browser.

Tower-specific deployment prerequisites:

- Mount the shared media tree once at `/data` for same-filesystem imports. The image exposes `/data/games` as `/games`. Pre-create the games and appdata folders writable for UID 1000. This Compose example masks Tower’s existing movie, TV and unrelated download folders with empty read-only mounts. Adapt those paths for other hosts before deploying.
- The qBittorrent games category must use `/data/downloads/complete/games`. qBittorrent controls incomplete downloads. Completed requests use a unique subdirectory inside the games category. The library uses hardlinks on the same filesystem with verified copy fallback. Single supported ROMs are imported automatically. ZIP members are extracted separately. Choose an executable for a trusted portable Windows or DOS game. Installers and disc images need manual setup.
- For the Mac helper set `USE_TOWER_PROWLARR=1` in private `.env` to supply the existing Prowlarr key at deployment. For manual Compose set `PROWLARR_API_KEY`. Set `LONG_SEED_INDEXERS` to a comma-separated list of numeric Prowlarr IDs with the longer seeding requirement.
- **Requests** tracks only downloads requested through this app. qBittorrent stops each at a ratio of 1 or 24 hours of seeding, whichever comes first. Long-seed indexers use 10 days instead of 24 hours. Only verified imports with a matching stopped torrent, hash, request directory and category qualify for automatic removal. Dismissing a request stops tracking without removing files. Failed or unsupported imports stay available for manual review.
