"""Use a local portable Dolphin build to verify a boot and capture frames."""

import argparse
import os
from pathlib import Path
from struct import pack, pack_into
from subprocess import CREATE_NO_WINDOW, STARTF_USESHOWWINDOW, STARTUPINFO, SW_HIDE, Popen
from time import sleep


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=Path)
    parser.add_argument("label")
    parser.add_argument("--seconds", type=int, default=48)
    parser.add_argument("--inputs", choices=("start", "new-game"), default="new-game")
    parser.add_argument("--backend", default="OGL")
    parser.add_argument("--no-movie", action="store_true")
    parser.add_argument("--audio", action="store_true")
    parser.add_argument("--single-core", action="store_true")
    parser.add_argument("--textures", action="store_true")
    parser.add_argument("--movie-template", type=Path)
    parser.add_argument("--speed", type=float, default=2.0)
    parser.add_argument("--skip-opening", action="store_true")
    parser.add_argument("--no-frames", action="store_true")
    parser.add_argument("--pulse", action="store_true", help="Use timed buttons with --no-movie")
    parser.add_argument("--card", choices=("absent", "empty"))
    args = parser.parse_args()
    work = Path(__file__).resolve().parent
    dolphin = (work.parent.parent / "PopSoT 폰트 변경 및 맞춤법 맞추기"
               / "work" / "Dolphin-x64" / "Dolphin.exe")
    user = work / args.label
    config = user / "Config"
    config.mkdir(parents=True, exist_ok=False)
    frames = user / "Dump" / "Frames"
    frames.mkdir(parents=True)
    slot = {"absent": "SlotA = 255\n", "empty": "SlotA = 8\n"}.get(args.card, "")
    (config / "Dolphin.ini").write_text(
        "[Analytics]\nPermissionAsked = True\nEnabled = False\n"
        "[Interface]\nUsePanicHandlers = False\nOnScreenDisplayMessages = False\n"
        f"[Core]\nGFXBackend = {args.backend}\nEmulationSpeed = {args.speed}\n"
        f"CPUThread = {not args.single_core}\nSIDevice0 = 6\n{slot}"
        "[Input]\nBackgroundInput = True\n"
        f"[Movie]\nDumpFrames = {not args.no_frames}\nDumpFramesSilent = True\n"
        f"[DSP]\nDumpAudio = {args.audio}\n", encoding="ascii",
    )
    (config / "GFX.ini").write_text(
        "[Settings]\nDumpFramesAsImages = True\nPNGCompressionLevel = 1\n"
        f"DumpTextures = {args.textures}\n", encoding="ascii",
    )
    (config / "Logger.ini").write_text(
        "[Options]\nVerbosity = 4\nWriteToFile = True\n"
        "[Logs]\nBOOT = True\nCORE = True\nFileMon = True\nOSREPORT = True\n", encoding="ascii",
    )
    a = "timer(1200)<0.026 & timer(0.5)>0.65" if args.pulse else "`X`"
    start = "timer(1200)<0.014 & timer(4)>0.85" if args.pulse else "`RETURN`"
    (config / "GCPadNew.ini").write_text(
        f"[GCPad1]\nDevice = DInput/0/Keyboard Mouse\nButtons/A = {a}\nButtons/B = `Z`\n"
        f"Buttons/Start = {start}\nMain Stick/Up = `UP`\nMain Stick/Down = `DOWN`\n"
        "Main Stick/Left = `LEFT`\nMain Stick/Right = `RIGHT`\n", encoding="ascii",
    )
    movie = user / "boot.dtm"
    count = 12000
    header = bytearray(256)
    header[:12] = b"DTM\x1aGKME41\x00\x01"
    pack_into("<QQ", header, 13, count, count)
    pack_into("<Q", header, 237, 2**58)
    header[137] = header[141] = header[143] = header[144] = header[145] = header[148] = 1
    header[139] = int(not args.single_core)
    header[151] = 1
    events = bytearray()
    for frame in range(count):
        buttons = 0
        if 1000 <= frame < 1600 and frame % 100 < 12:
            buttons = 1
        if args.inputs == "new-game" and 1650 <= frame < 2200 and frame % 70 < 12:
            buttons = 2
        events.extend(pack("<H6B", 0x4000 | buttons, 0, 0, 128, 128, 128, 128))
    if args.movie_template:
        data = bytearray(args.movie_template.read_bytes())
        if data[:4] != b"DTM\x1a" or len(data) < 256:
            raise ValueError("Expected a Dolphin movie template")
        data[4:10] = b"GKME41"
        data[139] = int(not args.single_core)
        if args.skip_opening:
            for frame in range(4500, min(7600, (len(data) - 256) // 8)):
                buttons = 1 if frame % 180 < 24 else 0
                pack_into("<H", data, 256 + 8 * frame, 0x4000 | buttons)
        movie.write_bytes(data)
    else:
        movie.write_bytes(header + events)
    temp = work / "tmp"
    temp.mkdir(exist_ok=True)
    env = {**os.environ, **dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(temp))}
    command = [str(dolphin), "-u", str(user), "-b", "-e", str(args.iso.resolve())]
    if not args.no_frames:
        command += ["-C", "Dolphin.Movie.DumpFrames=True", "-C", "Dolphin.Movie.DumpFramesSilent=True",
                    "-C", "Graphics.Settings.DumpFramesAsImages=True"]
    if not args.no_movie:
        command += ["-m", str(movie)]
    with (user / "process.log").open("wb") as log:
        startup = STARTUPINFO(dwFlags=STARTF_USESHOWWINDOW, wShowWindow=SW_HIDE)
        process = Popen(command, cwd=work, env=env, stdout=log, stderr=log, startupinfo=startup,
                        creationflags=CREATE_NO_WINDOW)
        try:
            for _ in range(args.seconds):
                if process.poll() is not None:
                    break
                sleep(1)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait()
    print(f"Captured {len(list(frames.glob('*.png')))} frames in {frames}")


if __name__ == "__main__":
    main()
