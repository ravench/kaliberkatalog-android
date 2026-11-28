"""Checks that the release signing in app/build.gradle.kts, release.yml, build.yml and CONTRIBUTING.md fit together."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


class ReleaseTests(unittest.TestCase):
    def test_the_key_and_its_password_have_the_same_names_everywhere(self):
        gradle = read("app", "build.gradle.kts")
        release = read(".github", "workflows", "release.yml")
        build = read(".github", "workflows", "build.yml").split("\n  app:", 1)[1]
        guide = read("CONTRIBUTING.md")
        for variable in ("UPLOAD_KEYSTORE", "UPLOAD_KEYSTORE_PASSWORD"):
            self.assertIn(f'providers.environmentVariable("{variable}")', gradle)
            self.assertIn(f"{variable}=", build)
        self.assertIn('export UPLOAD_KEYSTORE="$RUNNER_TEMP/upload.jks"', release)
        for secret in ("UPLOAD_KEYSTORE_BASE64", "UPLOAD_KEYSTORE_PASSWORD"):
            self.assertIn(f"${{{{ secrets.{secret} }}}}", release)
            self.assertIn(f"gh secret set {secret} ", guide)
        self.assertIn('keyAlias = "upload"', gradle)
        self.assertIn("-alias upload", build)
        self.assertIn("-alias upload", guide)

    def test_both_workflows_build_the_bundle_and_check_its_signature(self):
        for workflow in ("release.yml", "build.yml"):
            text = read(".github", "workflows", workflow)
            self.assertIn(":app:bundleRelease", text, workflow)
            # jarsigner also exits 0 for an unsigned file.
            self.assertIn("jarsigner -verify app/build/outputs/bundle/release/app-release.aab | grep -x 'jar verified.'",
                          text, workflow)
        release = read(".github", "workflows", "release.yml")
        self.assertIn("on: workflow_dispatch", release)
        self.assertIn('[ "$GITHUB_REF" = refs/heads/main ] ||', release)

    def test_r8_shrinks_the_release_build_which_ci_starts_on_an_emulator(self):
        release_type = read("app", "build.gradle.kts").split('getByName("release")', 1)[1]
        self.assertIn("isMinifyEnabled = true", release_type)
        self.assertIn("isShrinkResources = true", release_type)
        # Line numbers for Google Play's crash reports, which R8 drops otherwise.
        self.assertIn('getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")', release_type)
        self.assertIn("-keepattributes LineNumberTable,SourceFile", read("app", "proguard-rules.pro"))
        # Google Play takes R8's mapping file from the bundle (AGP 4.1 and later): no separate upload.
        for workflow in ("release.yml", "build.yml"):
            self.assertIn("unzip -l app/build/outputs/bundle/release/app-release.aab | grep -q "
                          "BUNDLE-METADATA/com.android.tools.build.obfuscation/proguard.map",
                          read(".github", "workflows", workflow), workflow)
        minified = read(".github", "workflows", "build.yml").split("\n  minified:", 1)[1]
        self.assertIn("./gradlew :app:assembleRelease", minified)
        self.assertIn("script: python3 tools/smoke_test.py app/build/outputs/apk/release/app-release.apk", minified)


if __name__ == "__main__":
    unittest.main()
