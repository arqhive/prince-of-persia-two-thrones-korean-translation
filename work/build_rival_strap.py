"""Replace the English text in Rival Swords' Wii Remote strap movie."""

from functools import lru_cache
from pathlib import Path
from subprocess import CREATE_NO_WINDOW, STARTF_USESHOWWINDOW, STARTUPINFO, SW_HIDE, PIPE, Popen, run
import sys

from PIL import Image, ImageDraw, ImageFont

from bink import Bink


STRAP_LINES = (
    "스트랩을 손목에 끼우고 스토퍼를 조여서 고정시켜 주십시오.",
    "놓치지 않도록 꽉 쥐고 손을 놓거나 던지지 마십시오.",
    "Wii 리모컨 커버를 씌워서 사용하시기 바랍니다.",
)
CONTROLLER_LINES = (
    ("확장 컨트롤러를 사용할 때는",),
    ("스트랩 끈을 ", "플러그의 훅", "에"),
    ("끼웁시다.",),
)
TEXT_BOXES = ((36, 27, 493, 96), (251, 301, 499, 394))
TEXT_SCALE = 3


def render_text(size, fonts):
    scale = TEXT_SCALE
    font = {
        part: ImageFont.truetype(str(next(fonts.rglob(f"TmoneyRoundWind{weight}.otf"))), pts * scale)
        for part, weight, pts in (("strap", "ExtraBold", 17), ("controller", "Regular", 19))
    }
    pixels = Image.new("RGBA", (size[0] * scale, size[1] * scale))
    draw = ImageDraw.Draw(pixels)
    for index, line in enumerate(STRAP_LINES):
        assert 40 + font["strap"].getlength(line) / scale < TEXT_BOXES[0][2]
        draw.text(
            (40 * scale, (30 + index * 22) * scale), line, font=font["strap"],
            fill=(0, 132, 173), anchor="lt"
        )
    for index, parts in enumerate(CONTROLLER_LINES):
        x = 253 * scale
        for part in parts:
            draw.text(
                (x, (307 + index * 24) * scale), part, font=font["controller"],
                fill=(195, 22, 43) if part == "플러그의 훅" else (77, 77, 77), anchor="lt"
            )
            x += font["controller"].getlength(part)
        assert x / scale < TEXT_BOXES[1][2]
    return pixels.resize(size, Image.Resampling.LANCZOS)


def compose_video(input_path, avi, ffmpeg, fonts):
    source = Bink(input_path.read_bytes())
    width, height, numerator, denominator, flags = source.video
    assert (width, height, numerator, denominator, flags) == (512, 448, 2997, 100, 0)
    assert source.frames == 450 and source.tracks == []
    size = width, height
    rate = f"{numerator}/{denominator}"
    text = render_text(size, fonts)
    alpha = text.getchannel("A")
    rgb = text.convert("RGB")

    @lru_cache(maxsize=16)
    def faded_text(level):
        # Match the brightness of the original movie's fade-in and fade-out.
        return rgb.point(lambda value: min(255, round(value * level / 225)))

    decode = [str(ffmpeg), "-nostdin", "-v", "error", "-threads", "1", "-i", str(input_path),
              "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    encode = [str(ffmpeg), "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
              "-s", f"{width}x{height}", "-framerate", rate, "-i", "pipe:0", "-an",
              "-c:v", "rawvideo", "-pix_fmt", "bgr24", str(avi)]
    frame_size = width * height * 3
    with Popen(decode, stdout=PIPE) as reader, Popen(encode, stdin=PIPE) as writer:
        for index in range(source.frames):
            raw = reader.stdout.read(frame_size)
            assert len(raw) == frame_size, index
            frame = Image.frombytes("RGB", size, raw)
            background = frame.getpixel((10, 10))
            for box in TEXT_BOXES:
                frame.paste(background, box)
            frame.paste(faded_text(background[0]), (0, 0), alpha)
            frame_bgr = frame.tobytes("raw", "BGR")
            writer.stdin.write(frame_bgr)
        assert not reader.stdout.read(1)
        # The RAD AVI importer drops one trailing frame at 29.97 fps.
        writer.stdin.write(frame_bgr)
        writer.stdin.close()
        assert reader.wait() == writer.wait() == 0
    return source


def main(input_path, work, ffmpeg):
    avi = work / "strap-korean.avi"
    output = work / input_path.name
    source = compose_video(input_path, avi, ffmpeg, work / "font/official")
    encoder = (Path(__file__).resolve().parents[3] / "한국어화" / "도구"
               / "RAD Video Tools" / "2026.11" / "radvideo64.exe")
    startup = STARTUPINFO(dwFlags=STARTF_USESHOWWINDOW, wShowWindow=SW_HIDE)
    with (work / "radvideo.log").open("wb") as log:
        run(
            [str(encoder), "binkc", avi.name, output.name, "/Bink1", "/Bink1Old",
             "/DataRateByQuality0.82", "/NoSound", "/Overwrite", "/AutoClose"],
            cwd=work, stdout=log, stderr=log, startupinfo=startup, creationflags=CREATE_NO_WINDOW,
            check=True, timeout=45,
        )
    result = Bink(output.read_bytes())
    assert result.frames == source.frames
    assert result.video == source.video
    assert result.tracks == source.tracks
    for index in range(result.frames):
        assert len(result.frame(index)[2]) > 0
    print(f"{output.name}: {result.frames} BIKi frames, {len(result.data):,} bytes")


if __name__ == "__main__":
    main(*(Path(value).resolve() for value in sys.argv[1:]))
