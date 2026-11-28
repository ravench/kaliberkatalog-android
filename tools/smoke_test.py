"""Starts the release build, shrunk and obfuscated by R8, on an emulator and goes through the app: the search, a
calibre's page, its dimensioned drawing, the open pages restored after Android ended the app's process, and the way
back. The unit tests run the debug build, which R8 leaves alone (build.yml, job «minified»).

    python3 tools/smoke_test.py app/build/outputs/apk/release/app-release.apk

The emulator shows the app in English.
"""
import collections
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

PACKAGE = "ch.giotta.kaliberkatalog"
Node = collections.namedtuple("Node", "text desc cls package x y")


def nodes(dump):
    """The nodes of a uiautomator dump, each with the centre of its bounds."""
    out = []
    for node in ET.fromstring(dump).iter("node"):
        left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
        out.append(Node(node.get("text", ""), node.get("content-desc", ""), node.get("class", ""),
                        node.get("package", ""), (left + right) // 2, (top + bottom) // 2))
    return out


def adb(*args):
    return subprocess.run(["adb", *args], check=True, capture_output=True, text=True).stdout


def screen():
    adb("shell", "rm", "-f", "/sdcard/window.xml")  # a failed dump leaves no file rather than the last one
    adb("shell", "uiautomator", "dump", "/sdcard/window.xml")
    return nodes(adb("shell", "cat", "/sdcard/window.xml"))


def crashes():
    return adb("logcat", "-d", "-b", "crash")


def process():
    """The app's process id, or "" while it doesn't run (pidof then fails)."""
    return subprocess.run(["adb", "shell", "pidof", PACKAGE], capture_output=True, text=True).stdout.strip()


def wait_for(match, what, seconds=30):
    """The first of the app's nodes on screen that `match` accepts, within `seconds`: not another app's, such as the
    home screen's."""
    end = time.monotonic() + seconds
    shown = []
    while time.monotonic() < end:
        try:
            shown = screen()
        except (subprocess.CalledProcessError, ET.ParseError):  # the screen changing while it is read
            shown = []
        found = [n for n in shown if n.package == PACKAGE and match(n)]
        if found:
            return found[0]
        time.sleep(1)
    raise SystemExit(f"Not on screen: {what}\nShown: {[n.text or n.desc for n in shown if n.text or n.desc]}\n"
                     f"{crashes()}")


def tap(node):
    adb("shell", "input", "tap", str(node.x), str(node.y))


def launch():
    adb("shell", "am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity")


def main(apk):
    adb("install", "-r", apk)
    adb("logcat", "-b", "all", "-c")
    launch()
    # The catalogue, read with kotlinx.serialization at the start.
    search = lambda n: n.cls == "android.widget.EditText"  # noqa: E731
    tap(wait_for(search, "the search field"))
    adb("shell", "input", "text", "9x19")
    tap(wait_for(lambda n: n.text.startswith("9x19 mm"), "9x19 mm in the list"))
    page = lambda n: n.text.startswith("Show dimensioned drawing")  # noqa: E731
    tap(wait_for(page, "the calibre page"))
    drawing = lambda n: n.desc.startswith("Overall length ")  # noqa: E731
    wait_for(drawing, "the dimensioned drawing")
    # Android ends the process of an app in the background when it needs the memory; back in front, the app restores
    # the open pages in a new process, from the state saved with Java serialization (Page in MainActivity.kt).
    adb("shell", "input", "keyevent", "KEYCODE_HOME")
    time.sleep(2)  # until the screen has stopped and saved its state
    before = process()
    adb("shell", "am", "kill", PACKAGE)
    launch()
    wait_for(drawing, "the dimensioned drawing after the restore")
    if process() == before:
        raise SystemExit(f"The app's process {before} outlived am kill, so nothing was restored")
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    wait_for(page, "the calibre page after back")
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    wait_for(search, "the list after back")
    if PACKAGE in crashes():
        raise SystemExit(crashes())
    print("The minified app started, showed a calibre and its drawing, restored them in a new process and went back.")


if __name__ == "__main__":
    main(sys.argv[1])
