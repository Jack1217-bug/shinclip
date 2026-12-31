import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shinclip import Options, build_command, collect_inputs, output_path


def test_crop_command():
    cmd = build_command("ffmpeg", Path("clip.mp4"), Path("out.mp4"),
                        Options(mode="crop"), has_audio=True)
    joined = " ".join(cmd)
    assert "crop=1080:1920" in joined
    assert "loudnorm" in joined
    assert "libx264" in joined


def test_fit_blur_command():
    cmd = build_command("ffmpeg", Path("clip.mp4"), Path("out.mp4"),
                        Options(mode="fit-blur", width=720, height=1280),
                        has_audio=False)
    joined = " ".join(cmd)
    assert "gblur" in joined
    assert "-an" in cmd


def test_output_path_avoids_overwrite(tmp_path):
    src = tmp_path / "clip.mp4"
    src.touch()
    (tmp_path / "clip_vertical.mp4").touch()
    out = output_path(src, Options())
    assert out.name == "clip_vertical_2.mp4"


def test_collect_inputs_folder(tmp_path):
    (tmp_path / "a.mp4").touch()
    (tmp_path / "b.txt").touch()
    (tmp_path / "c.mov").touch()
    files = collect_inputs([str(tmp_path)])
    assert [f.name for f in files] == ["a.mp4", "c.mov"]
