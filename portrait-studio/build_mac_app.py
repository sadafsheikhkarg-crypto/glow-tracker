"""Create the icon and `Portrait Studio Pro.app` on the Desktop, with a copy in ./dist."""
import os
import plistlib
import platform
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
ASSETS, NAME, ID = ROOT / "assets", "Portrait Studio Pro", "local.portraitstudio.pro"
EXE = "PortraitStudioPro"


def draw_icon(size=1024, ss=2):
    n = size * ss
    y, x = np.mgrid[0:n, 0:n] / n
    top, bottom = np.array([58, 60, 66]), np.array([22, 23, 27])
    plate = Image.fromarray((top + (bottom - top) * y[..., None]).astype(np.uint8)).convert("RGBA")
    mask = Image.new("L", (n, n), 0)
    pad = int(.098 * n)
    ImageDraw.Draw(mask).rounded_rectangle((pad, pad, n - pad, n - pad), int(.18 * n), fill=255)
    icon = Image.new("RGBA", (n, n))
    shadow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 110), (0, int(.012 * n)), mask)
    icon = Image.alpha_composite(icon, shadow.filter(ImageFilter.GaussianBlur(.012 * n)))
    icon.paste(plate, (0, 0), mask)
    # Six aperture blades around a hexagonal opening that frames a portrait.
    d, c, R, r = ImageDraw.Draw(icon), n / 2, .315 * n, .185 * n
    at = lambda rad, deg: (c + rad * np.cos(np.radians(deg)), c + rad * np.sin(np.radians(deg)))
    shades = [(255, 196, 92), (248, 176, 66), (236, 156, 48), (222, 138, 40), (236, 156, 48), (248, 176, 66)]
    for i in range(6):
        a = i * 60
        arc = [at(R, t) for t in np.linspace(a, a + 60, 40)]
        d.polygon([at(r, a - 30)] + arc + [at(r, a + 30)], fill=shades[i])
    for i in range(6):
        d.line([at(r, i * 60 - 30), at(R, i * 60)], fill=(30, 31, 35), width=int(.009 * n))
    d.polygon([at(r, i * 60 + 30) for i in range(6)], fill=(30, 31, 35))
    hole = Image.new("L", (n, n), 0)
    ImageDraw.Draw(hole).polygon([at(r * .95, i * 60 + 30) for i in range(6)], fill=255)
    person = Image.new("L", (n, n), 0)
    p = ImageDraw.Draw(person)
    p.ellipse((c - .058 * n, c - .105 * n, c + .058 * n, c + .025 * n), fill=255)
    p.ellipse((c - .115 * n, c + .05 * n, c + .115 * n, c + .3 * n), fill=255)
    both = Image.fromarray(np.minimum(np.asarray(hole), np.asarray(person)))
    icon.paste((246, 240, 230, 255), (0, 0), both)
    return icon.resize((size, size), Image.LANCZOS)


def make_icons():
    iconset = ASSETS / "AppIcon.iconset"
    iconset.mkdir(parents=True, exist_ok=True)
    icon = draw_icon()
    icon.save(ASSETS / "icon_1024.png")
    for s in (16, 32, 128, 256, 512):
        icon.resize((s, s), Image.LANCZOS).save(iconset / f"icon_{s}x{s}.png")
        icon.resize((2 * s, 2 * s), Image.LANCZOS).save(iconset / f"icon_{s}x{s}@2x.png")
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(ASSETS / "AppIcon.icns")], check=True)


def build_bundle(app):
    old = app / "Contents" / "Info.plist"
    if app.exists():
        # Replace only a bundle this script made.
        if not old.exists() or plistlib.loads(old.read_bytes()).get("CFBundleIdentifier") != ID:
            sys.exit(f"{app} already exists and was not created by this script. Nothing was changed.")
        shutil.rmtree(app)
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "Resources").mkdir()
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleIdentifier": ID,
        "CFBundleExecutable": EXE, "CFBundleIconFile": "AppIcon", "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "1.0", "CFBundleVersion": "1", "LSMinimumSystemVersion": "14.0",
        "LSUIElement": False,
        # Script launchers default to Rosetta; the installed packages are native.
        "LSArchitecturePriority": [platform.machine()], "LSRequiresNativeExecution": True, "NSHighResolutionCapable": True,
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}}))
    shutil.copy(ASSETS / "AppIcon.icns", app / "Contents" / "Resources" / "AppIcon.icns")
    exe = app / "Contents" / "MacOS" / EXE
    exe.write_text(f"""#!/bin/zsh
PROJECT={shlex.quote(str(ROOT))}
LOG="$PROJECT/logs/app_launch.log"
TEST="$1"
fail() {{
  [[ "$TEST" == "--smoke-test" ]] && exit 1
  /usr/bin/osascript -e 'display alert "Portrait Studio Pro could not start" message "'"$1"'"'
  exit 1
}}
cd "$PROJECT" 2>/dev/null || fail "The project folder was moved or access was denied. Run build_mac_app.py again."
mkdir -p logs
[[ -x .venv/bin/python ]] || fail "The Python environment (.venv) is missing."
export PYTHONUNBUFFERED=1
print "--- $(date) $(uname -m)" > "$LOG"
.venv/bin/python desktop_launcher.py "$@" >> "$LOG" 2>&1
code=$?
(( code == 0 || code == 143 )) || fail "Details are in logs/app_launch.log."
""")
    exe.chmod(0o755)
    subprocess.run(["xattr", "-cr", str(app)], check=False)
    subprocess.run(["codesign", "--force", "--sign", "-", str(app)], check=False, capture_output=True)
    os.utime(app)


def main():
    if platform.system() != "Darwin":
        sys.exit("This builder is for macOS.")
    make_icons()
    desktop = Path.home() / "Desktop" / f"{NAME}.app"
    for app in (desktop, ROOT / "dist" / f"{NAME}.app"):
        app.parent.mkdir(exist_ok=True)
        build_bundle(app)
        print("built", app)
    subprocess.run(["/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/"
                    "Support/lsregister", "-f", str(desktop)], check=False)


if __name__ == "__main__":
    main()
