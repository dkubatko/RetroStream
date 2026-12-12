FROM ubuntu:24.04
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update -qq && apt-get install -y --no-install-recommends ca-certificates curl && \
    curl -fLsS --retry 3 'https://github.com/SunshineStream/Sunshine/releases/download/v2026.914.233613/sunshine_2026.914.233613-1%2Bubuntu24.04_amd64.deb' -o /tmp/sun.deb && \
    echo 'c38e9c705f650f8705f61702717e99bec34044c5028fcb8f23a08fe041292c21  /tmp/sun.deb' | sha256sum -c - && \
    apt-get install -y --no-install-recommends /tmp/sun.deb libcap2-bin xvfb x11-utils xdotool openbox pulseaudio pulseaudio-utils libgl1-mesa-dri fonts-dejavu-core python3-pygame python3-evdev dosbox retroarch retroarch-assets libretro-nestopia libretro-snes9x libretro-genesisplusgx libretro-gambatte libretro-mgba libretro-beetle-psx libretro-beetle-pce-fast libretro-desmume && \
    rm /tmp/sun.deb && rm -rf /var/lib/apt/lists/*
RUN dpkg --add-architecture i386 && apt-get update -qq && apt-get install -y --no-install-recommends wine wine64 wine32:i386 libgl1-mesa-dri:i386 fonts-wine locales && locale-gen ru_RU.UTF-8 && rm -rf /var/lib/apt/lists/*
RUN apt-get update -qq && apt-get install -y --no-install-recommends cc65 python3-pil libgl1:i386 libglx-mesa0:i386 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL --retry 3 https://github.com/FunkyFr3sh/cnc-ddraw/releases/download/v7.1.0.0/cnc-ddraw.zip -o /tmp/dd.zip && \
    echo '0b13ab89a64c9918189b1dadd449ef6ed3cb3b7b19cabd96d8adbd95505bb908  /tmp/dd.zip' | sha256sum -c - && \
    python3 -c "import zipfile; zipfile.ZipFile('/tmp/dd.zip').extract('ddraw.dll','/opt')" && rm /tmp/dd.zip
ENV HOME=/home/ubuntu DISPLAY=:99 XDG_RUNTIME_DIR=/tmp/runtime LANG=C.UTF-8 SDL_AUDIODRIVER=pulseaudio
RUN ln -s /data/games /games
USER ubuntu
WORKDIR /opt/retro
COPY runtime/ ./
RUN cp tree.s /tmp/ && cd /tmp && cl65 -t none --start-addr 0x7ff0 -o tree.nes tree.s
USER root
CMD ["sh","entry.sh"]
