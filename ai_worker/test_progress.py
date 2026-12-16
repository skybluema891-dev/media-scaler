"""Exercise a live child without requiring a Vulkan driver on CI."""
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image
import worker


class BatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.frames = [Image.new("RGB", (16, 16), c) for c in ("red", "blue")]
        self.source = self.root / "a.png"
        self.frames[0].resize((32, 32)).save(self.source)

    def child(self, body):
        return [sys.executable, "-c", """
import sys, time
from pathlib import Path
root = Path(sys.argv[1])
png = (root / 'a.png').read_bytes()
out = root / 'gpu_batch/output'
out.mkdir(parents=True, exist_ok=True)
a, b = out / '00000.png', out / '00001.png'
""" + body, str(self.root)]

    def test_partial_and_out_of_order_png_wait_for_decode(self):
        cmd = self.child("""
sys.stderr.write('x' * 200000)
sys.stdout.write('y' * 200000)
b.write_bytes(png)
a.write_bytes(png[:-12])
time.sleep(.25)
a.write_bytes(png)
for _ in range(100):
    if (root / 'consumed').exists(): break
    time.sleep(.05)
else: sys.exit(5)
""")
        (self.root / 'gpu_batch').mkdir()
        frames = worker.gpu_frames(cmd, self.root / "gpu_batch/output", self.frames, 2, 10)
        with contextlib.closing(frames):
            self.assertEqual(next(frames).size, (32, 32))
            (self.root / "consumed").touch()
            self.assertEqual(len(list(frames)), 1)

    @unittest.skipUnless(sys.platform == "darwin", "macOS Vulkan model path")
    def test_long_utf8_model_path_for_image_and_video(self):
        model = self.root / ("日本語 " * 14) / ("開発 " * 18) / "models"
        model.mkdir(parents=True)
        for suffix in (".bin", ".param"):
            (model / ("realesr-animevideov3-x2" + suffix)).touch()
        self.assertGreater(len(bytes(model)), 255)
        tool = model.parent / "realesrgan-ncnn-vulkan"
        tool.write_text("""#!/bin/sh
set -eu
test "$6" = models
test -f "$6/realesr-animevideov3-x2.param"
if [ -d "$2" ]; then
    cp fixture.png "$4/00000.png"
else
    cp fixture.png "$4"
fi
""")
        tool.chmod(0o700)
        (model.parent / "fixture.png").write_bytes(self.source.read_bytes())
        args = SimpleNamespace(models=str(model), quality="fast", scale=2, gpu=True, kind="image")
        with contextlib.redirect_stdout(io.StringIO()):
            engine = worker.Engine(args, self.root)
            self.assertEqual(engine.enhance(self.frames[0]).size, (32, 32))
            args.kind = "video"
            self.assertEqual([f.size for f in engine.enhance_batch(self.frames[:1])], [(32, 32)])
            self.assertTrue(engine.gpu)

    def test_abnormal_exit_retries_only_unwritten_frames(self):
        engine = worker.Engine.__new__(worker.Engine)
        engine.temp, engine.binary = self.root, Path(sys.executable)
        engine.gpu_cwd, engine.gpu_models = None, str(self.root)
        engine.args = SimpleNamespace(models=str(self.root), quality="fast", kind="video")
        engine.gpu, engine.model, engine.native_scale = True, "test", 2
        cmd = self.child("""
a.write_bytes(png)
b.write_bytes(png[:-12])
for _ in range(100):
    if (root / 'consumed').exists(): break
    time.sleep(.05)
sys.exit(7)
""")
        start = subprocess.Popen
        with patch.object(worker.subprocess, "Popen", lambda _, **kw: start(cmd, **kw)), \
                patch.object(engine, "cpu", side_effect=lambda im: im.resize((32, 32))) as cpu, \
                contextlib.redirect_stdout(io.StringIO()) as events, \
                contextlib.redirect_stderr(io.StringIO()):
            frames = engine.enhance_batch(self.frames)
            self.assertEqual(next(frames).getpixel((0, 0)), (255, 0, 0))
            (self.root / "consumed").touch()
            self.assertEqual([im.getpixel((0, 0)) for im in frames], [(0, 0, 255)])
            self.assertEqual(cpu.call_count, 1)
            self.assertIn('"device": "CPU"', events.getvalue())

    def test_timeout_and_cancel_reap_child_then_next_batch_succeeds(self):
        output = self.root / 'gpu_batch/output'
        output.mkdir(parents=True)
        with self.assertRaises(subprocess.TimeoutExpired):
            list(worker.gpu_frames(self.child("time.sleep(10)"), output, self.frames, 2, .2))
        children = []
        start = subprocess.Popen
        def record(*args, **kwargs):
            children.append(start(*args, **kwargs))
            return children[-1]
        with patch.object(worker.subprocess, "Popen", record):
            frames = worker.gpu_frames(self.child("a.write_bytes(png); time.sleep(10)"),
                                       output, self.frames, 2, 5)
            next(frames)
            frames.close()
            self.assertIsNotNone(children[0].poll())
        (output / '00000.png').unlink()
        cmd = self.child("a.write_bytes(png); b.write_bytes(png)")
        self.assertEqual(len(list(worker.gpu_frames(cmd, output, self.frames, 2, 5))), 2)
