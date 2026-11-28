"""Tests for tools/smoke_test.py's reading of the screen; build.yml's «minified» job runs the rest on an emulator."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(__file__))
import smoke_test  # noqa: E402

DUMP = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation="0">
<node index="0" text="" resource-id="" class="android.widget.FrameLayout" package="ch.giotta.kaliberkatalog"
 content-desc="" bounds="[0,0][1080,2400]">
<node index="0" text="9x19" resource-id="" class="android.widget.EditText" package="ch.giotta.kaliberkatalog"
 content-desc="" bounds="[42,200][1038,340]" />
<node index="1" text="9x19 mm" resource-id="" class="android.view.View" package="ch.giotta.kaliberkatalog"
 content-desc="" bounds="[0,400][1080,560]" />
<node index="2" text="" resource-id="" class="android.view.View" package="ch.giotta.kaliberkatalog"
 content-desc="Overall length 29.69 mm" bounds="[100,600][301,661]" />
</node></hierarchy>"""


class ScreenTests(unittest.TestCase):
    def test_every_node_with_its_text_description_class_and_centre(self):
        frame, search, row, label = smoke_test.nodes(DUMP)
        self.assertEqual(frame, smoke_test.Node("", "", "android.widget.FrameLayout", smoke_test.PACKAGE, 540, 1200))
        self.assertEqual(search, smoke_test.Node("9x19", "", "android.widget.EditText", smoke_test.PACKAGE, 540, 270))
        self.assertEqual((row.text, row.x, row.y), ("9x19 mm", 540, 480))
        self.assertEqual((label.desc, label.x, label.y), ("Overall length 29.69 mm", 200, 630))

    def test_only_the_apps_own_nodes_count(self):
        # After a back too many, the home screen's search field must not pass for the app's.
        home = smoke_test.Node("", "", "android.widget.EditText", "com.google.android.apps.nexuslauncher", 540, 270)
        app = home._replace(package=smoke_test.PACKAGE)
        with mock.patch.object(smoke_test, "screen", return_value=[home, app]):
            self.assertIs(smoke_test.wait_for(lambda n: n.cls == "android.widget.EditText", "the search field"), app)


if __name__ == "__main__":
    unittest.main()
