{
  pkgs ? import <nixpkgs> { },
}:

pkgs.mkShell {
  name = "sentinelos";

  buildInputs = with pkgs; [
    # Python + uv
    python312
    python312Packages.pip # provides Python.h for native builds
    uv

    # Qt6 — required by PyQt6
    qt6.qtbase
    qt6.qtwayland
    libGL

    # Audio — pyaudio / pyttsx3
    portaudio
    espeak-ng
    alsa-lib
    alsa-utils

    # Camera — opencv
    v4l-utils

    # Network tools — python-nmap
    nmap

    # Build tools for native extensions
    gcc
    pkg-config
    stdenv.cc.cc.lib
    patchelf

    # Qt6 runtime deps
    zstd
    glib
  ];

  shellHook = ''
    # Qt6 plugin paths
    export QT_PLUGIN_PATH="${pkgs.qt6.qtbase}/${pkgs.qt6.qtbase.qtPluginPrefix}"
    export QT_QPA_PLATFORM_PLUGIN_PATH="${pkgs.qt6.qtbase}/${pkgs.qt6.qtbase.qtPluginPrefix}/platforms"

    # Wayland-first, fallback to xcb
    if [ -n "$WAYLAND_DISPLAY" ]; then
      export QT_QPA_PLATFORM=wayland
    else
      export QT_QPA_PLATFORM=xcb
    fi

    # Native lib paths for portaudio, espeak, GL
    export LD_LIBRARY_PATH="${pkgs.portaudio}/lib:${pkgs.espeak-ng}/lib:${pkgs.libGL}/lib:${pkgs.stdenv.cc.cc.lib}/lib:${pkgs.zstd}/lib:${pkgs.glib}/lib:$LD_LIBRARY_PATH"

    # Force uv to use nix Python — never download its own
    export UV_PYTHON_DOWNLOADS=never
    export UV_PYTHON="$(which python3)"

    # uv manages its own venv at .venv — create if missing
    if [ ! -d .venv ]; then
      echo "[sentinel] Creating venv with uv..."
      uv venv .venv --python "$(which python3)"
    fi

    source .venv/bin/activate

    # Install deps if PyQt6 is missing
    if ! python -c "import PyQt6" 2>/dev/null; then
      echo "[sentinel] Installing dependencies with uv..."
      uv sync --no-install-project
    fi

    # Symlink missing nix-store libs into PyQt6's Qt lib dir (fixes $ORIGIN RPATH on NixOS)
    PYQT6_QT=".venv/lib/python3.12/site-packages/PyQt6/Qt6/lib"
    if [ -d "$PYQT6_QT" ]; then
      _link_nixlib() {
        local name="$1"
        local dest="$PYQT6_QT/$name"
        [ -e "$dest" ] && return 0
        local src
        src=$(find /nix/store -name "$name" -not -path "*fhsenv*" -not -path "*proton*" -not -path "*umu*" 2>/dev/null | grep -v "/32/" | head -1)
        [ -n "$src" ] && ln -sf "$src" "$dest" && echo "[sentinel] linked $name → $src"
      }
      _link_nixlib libzstd.so.1
      _link_nixlib libglib-2.0.so.0
      _link_nixlib libgthread-2.0.so.0
    fi

    echo ""
    echo "  SentinelOS shell ready"
    echo "  python main.py --simple-login"
    echo ""
  '';
}
