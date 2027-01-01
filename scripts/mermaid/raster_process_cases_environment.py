from __future__ import annotations
import json
from pathlib import Path
from unittest.mock import patch
import produce_html_performance_evidence as owner
import produce_raster_process_evidence as producer
from raster_process_cases_fixture import RasterProcessFixtureBase


class RasterProcessEnvironmentTest(RasterProcessFixtureBase):
    def test_raster_child_environment_keeps_render_inputs_and_drops_credentials(self) -> None:
        supplied = {
            "PATH": "/usr/bin", "HOME": str(self.root), "USER": "renderer",
            "LANG": "ja_JP.UTF-8", "LC_CTYPE": "ja_JP.UTF-8", "TMPDIR": str(self.root),
            "FONTCONFIG_FILE": str(self.root / "fonts.conf"),
            "PLAYWRIGHT_BROWSERS_PATH": str(self.root / "browsers"), "NODE_ENV": "production",
            "TZ": "Asia/Tokyo", "AWS_SECRET_ACCESS_KEY": "synthetic-secret",
            "TEMP": str(self.root), "SystemRoot": str(self.root / "windows"),
            "USERPROFILE": str(self.root / "profile"), "LOCALAPPDATA": str(self.root / "local"),
            "DISPLAY": ":9", "WAYLAND_DISPLAY": "wayland-test", "XAUTHORITY": str(self.root / "xauth"),
            "XDG_RUNTIME_DIR": str(self.root / "runtime"), "XDG_DATA_DIRS": str(self.root / "data-dirs"),
            "XDG_CONFIG_DIRS": str(self.root / "config-dirs"),
            "UNRELATED_PRIVATE_SETTING": "synthetic-private",
        }
        child = producer.raster_child_environment(supplied)
        self.assertEqual(child, {key: supplied[key] for key in (
            "PATH", "HOME", "USER", "LANG", "LC_CTYPE", "TMPDIR", "FONTCONFIG_FILE",
            "PLAYWRIGHT_BROWSERS_PATH", "NODE_ENV", "TZ", "TEMP", "SystemRoot", "USERPROFILE",
            "LOCALAPPDATA", "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR",
            "XDG_DATA_DIRS", "XDG_CONFIG_DIRS",
        )})
        self.assertNotIn("AWS_SECRET_ACCESS_KEY", child)
        self.assertNotIn("UNRELATED_PRIVATE_SETTING", child)

    def test_raster_child_environment_rejects_runtime_and_unknown_render_overrides(self) -> None:
        for key in (
            "NODE_OPTIONS", "BUN_OPTIONS", "FONTCONFIG_UNREVIEWED_SETTING", "FREETYPE_RENDER_HINT",
            "PANGO_SCALE", "PANGOCAIRO_BACKEND", "SKIA_CACHE_PATH", "LIBGL_ALWAYS_SOFTWARE",
            "MESA_GL_VERSION_OVERRIDE", "VK_ICD_FILENAMES",
        ):
            with self.subTest(key=key):
                with self.assertRaisesRegex(RuntimeError, "unsupported raster environment keys"):
                    producer.raster_child_environment({"PATH": "/usr/bin", key: "synthetic-value"})

    def test_spawn_observer_receives_only_the_same_filtered_environment(self) -> None:
        start_identity = f"{self.started_ns // 1_000_000_000}.{(self.started_ns // 1_000) % 1_000_000:06d}"
        self.browser_start = start_identity
        supplied = {
            "PATH": "/usr/bin", "HOME": str(self.root), "LANG": "ja_JP.UTF-8",
            "TMPDIR": str(self.root), "FONTCONFIG_PATH": str(self.root / "fonts"),
            "GITHUB_TOKEN": "synthetic-secret", "NODE_OPTIONS": "",
        }
        expected = producer.raster_child_environment(supplied)

        def run_owner(*_args: object, **kwargs: object) -> owner.NativeCliCommandEvidence:
            self.assertEqual(kwargs.get("env"), expected)
            self.write_browser(producer_pid=self.browser_pid, producer_start=self.browser_start,
                               collector_reaped=self.collector_reaped)
            return self.owner_result()

        with patch.dict("os.environ", supplied, clear=True):
            with patch.object(owner, "observe_native_cli_command", side_effect=run_owner):
                producer.bind_process_evidence(
                    self.repo_root, self.config, str(self.config_sha), "official", self.executable,
                    self.root, self.root, self.root / "output", "*.md", self.executable, self.executable,
                )

    def test_unsupported_render_environment_fails_before_observer(self) -> None:
        with patch.dict("os.environ", {"PATH": "/usr/bin", "HOME": str(self.root),
                                       "FONTCONFIG_UNREVIEWED_SETTING": "synthetic-value"}, clear=True):
            with patch.object(owner, "observe_native_cli_command") as observed:
                with self.assertRaisesRegex(RuntimeError, "unsupported raster environment keys"):
                    producer.bind_process_evidence(
                        self.repo_root, self.config, str(self.config_sha), "official", self.executable,
                        self.root, self.root, self.root / "output", "*.md", self.executable, self.executable,
                    )
                observed.assert_not_called()

    def test_existing_proof_and_output_mismatch_rejected_before_child(self) -> None:
        owner_path = self.attempt / "raster-process-owner-observation.json"
        owner_path.write_text("prior\n")
        with patch.object(owner, "observe_native_cli_command") as observed:
            with self.assertRaisesRegex(RuntimeError, "already contains"):
                producer.bind_process_evidence(
                    self.repo_root, self.config, str(self.config_sha), "official", self.executable,
                    self.root, self.root, self.root / "output", "*.md", self.executable, self.executable,
                )
            observed.assert_not_called()
        owner_path.unlink()
        with patch.object(owner, "observe_native_cli_command") as observed:
            with self.assertRaisesRegex(RuntimeError, "differs from config"):
                producer.bind_process_evidence(
                    self.repo_root, self.config, str(self.config_sha), "official", Path("/bin/sh"),
                    self.root, self.root, self.root / "other-output", "*.md", Path("/bin/sh"), Path("/bin/sh"),
                )
            observed.assert_not_called()

    def test_changed_endpoint_between_live_observations_is_rejected(self) -> None:
        def change_endpoint() -> None:
            path = self.attempt / "browser-identity-1.json"
            value = json.loads(path.read_text())
            value["endpoint"]["version"] = "changed"
            path.write_text(json.dumps(value))

        start_identity = f"{self.started_ns // 1_000_000_000}.{(self.started_ns // 1_000) % 1_000_000:06d}"
        self.browser_start = start_identity
        with self.assertRaisesRegex((RuntimeError, ValueError), ".+"):
            self.run_binding(self.owner_result(), mutate=change_endpoint)
