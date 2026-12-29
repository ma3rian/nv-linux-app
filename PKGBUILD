pkgname=nvidia-linux-app
pkgver=1.4.0
pkgrel=1
pkgdesc="NVIDIA App & Control Panel GUI for Linux (Telemetry, 3D Driver Profiles, Power Tuning)"
arch=("any")
license=("MIT")
depends=("python" "tk" "nvidia-utils" "polkit")
source=("main.py")
sha256sums=("SKIP")

package() {
    install -Dm644 "$srcdir/main.py" "$pkgdir/opt/nvidia-linux-app/main.py"

    install -dm755 "$pkgdir/usr/bin"
    cat << "EOF" > "$pkgdir/usr/bin/nvidia-linux-app"
#!/usr/bin/env bash
exec python3 /opt/nvidia-linux-app/main.py "$@"
EOF
    chmod 755 "$pkgdir/usr/bin/nvidia-linux-app"

    install -dm755 "$pkgdir/usr/share/icons/hicolor/scalable/apps"
    cat << "EOF" > "$pkgdir/usr/share/icons/hicolor/scalable/apps/nvidia-linux-app.svg"
<svg xmlns="http://w3.org" viewBox="0 0 128 128">
  <rect width="128" height="128" rx="24" fill="#0f1115"/>
  <rect x="8" y="8" width="112" height="112" rx="18" fill="none" stroke="#76b900" stroke-width="6"/>
  <text x="64" y="78" font-family="sans-serif" font-weight="bold" font-size="44" fill="#76b900" text-anchor="middle">NV</text>
</svg>
EOF

    install -dm755 "$pkgdir/usr/share/applications"
    cat << "EOF" > "$pkgdir/usr/share/applications/nvidia-linux-app.desktop"
[Desktop Entry]
Name=NVIDIA App
Comment=NVIDIA GPU Telemetry, 3D Settings & Power Tuning
Exec=nvidia-linux-app
Icon=nvidia-linux-app
Terminal=false
Type=Application
Categories=System;Settings;HardwareSettings;
EOF
}
