"""Pygame preview, Python source highlighting, and FFmpeg export."""

import argparse
import inspect
import io
import keyword
import math
import os
from pathlib import Path
import subprocess
import tempfile
import tokenize

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame

WIDTH, HEIGHT = 1080, 1920
FPS, DURATION = 30, 12
PANEL_TOP = 1266
TAU = math.tau


def font(size, monospace=False):
    names = ("menlo", "consolas", "dejavusansmono", "couriernew") if monospace else (
        "avenirnext", "segoeui", "dejavusans", "arial")
    for name in names:
        filename = pygame.font.match_font(name)
        if filename:
            return pygame.font.Font(filename, size)
    return pygame.font.Font(pygame.font.get_default_font(), size)


def label(surface, face, value, x, y, color, right=False):
    image = face.render(value, True, color)
    surface.blit(image, (x - image.get_width() if right else x, y))


def color_source(code_font, function, accent):
    lines, first_line = inspect.getsourcelines(function)
    tokens = tokenize.generate_tokens(io.StringIO("".join(lines)).readline)
    colors = {}
    for token in tokens:
        color = (207, 220, 232)
        if keyword.iskeyword(token.string):
            color = accent
        elif token.type == tokenize.NUMBER:
            color = (228, 170, 127)
        elif token.type == tokenize.OP:
            color = (137, 161, 184)
        elif token.string == function.__name__:
            color = (152, 217, 176)
        line, start = token.start
        if token.end[0] == line:
            for column in range(start, token.end[1]):
                colors[line, column] = color

    result = []
    cell = code_font.size("M")[0]
    for row, line in enumerate(lines, 1):
        line = line.rstrip("\n")
        bitmap = pygame.Surface((max(1, len(line) * cell), 31), pygame.SRCALPHA)
        start = 0
        while start < len(line):
            color = colors.get((row, start), (207, 220, 232))
            end = start + 1
            while end < len(line) and colors.get((row, end), (207, 220, 232)) == color:
                end += 1
            label(bitmap, code_font, line[start:end], start * cell, 0, color)
            start = end
        result.append((first_line + row - 1, bitmap))
    return result

def preview(film, maximum_size, soundtrack=None):
    pygame.display.init()
    size = (round(maximum_size * WIDTH / HEIGHT), maximum_size)
    window = pygame.display.set_mode(size, pygame.RESIZABLE)
    pygame.display.set_caption(f"{film.title} — Space: pause · R: restart · Esc: quit")
    clock = pygame.time.Clock()
    elapsed = 0.0
    paused = False
    if soundtrack is not None:
        pygame.mixer.init()
        pygame.mixer.music.load(str(soundtrack))
        pygame.mixer.music.play(loops=-1)
    while True:
        dt = clock.tick(FPS) / 1000
        if not paused:
            elapsed = (elapsed + dt) % DURATION
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return
                if event.key == pygame.K_SPACE:
                    paused = not paused
                    if soundtrack is not None:
                        if paused:
                            pygame.mixer.music.pause()
                        else:
                            pygame.mixer.music.unpause()
                if event.key == pygame.K_r:
                    elapsed = 0.0
                    if soundtrack is not None:
                        pygame.mixer.music.play(loops=-1)
                        if paused:
                            pygame.mixer.music.pause()
        frame = film.render(min(DURATION * FPS - 1, int(elapsed * FPS)))
        area = window.get_rect()
        scale = min(area.width / WIDTH, area.height / HEIGHT)
        target = (max(1, int(WIDTH * scale)), max(1, int(HEIGHT * scale)))
        window.fill((0, 0, 0))
        window.blit(pygame.transform.smoothscale(frame, target),
                    ((area.width - target[0]) // 2, (area.height - target[1]) // 2))
        pygame.display.flip()


def export(film, destination, audio=None, audio_start=0, credit=None):
    from imageio_ffmpeg import get_ffmpeg_exe

    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    total = DURATION * FPS
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        temporary = Path(staging) / "render.mp4"
        command = [
            get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error",
            "-f", "rawvideo", "-pixel_format", "rgb24",
            "-video_size", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS),
            "-i", "pipe:0",
        ]
        if audio is None:
            command += ["-an"]
        else:
            command += [
                "-ss", str(audio_start), "-i", str(audio.resolve()),
                "-map", "0:v:0", "-map", "1:a:0", "-af", "apad",
                "-c:a", "aac", "-b:a", "192k", "-t", str(DURATION),
            ]
        command += [
            "-c:v", "libx264", "-preset", "fast",
            "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        ]
        if credit:
            command += ["-metadata", f"comment={credit}"]
        command.append(str(temporary))
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            try:
                with encoder.stdin as raw_video:
                    for number in range(total):
                        frame = film.render(number)
                        raw_video.write(pygame.image.tobytes(frame, "RGB"))
                        if (number + 1) % FPS == 0:
                            print(f"Rendered {number + 1}/{total} frames", flush=True)
            except BrokenPipeError as error:
                raise RuntimeError("FFmpeg stopped while receiving frames") from error
            if encoder.wait():
                raise RuntimeError("FFmpeg could not encode the MP4")
        temporary.replace(destination)
    print(f"Saved {destination}")


def preview_with_audio(film, args):
    from imageio_ffmpeg import get_ffmpeg_exe

    with tempfile.TemporaryDirectory() as staging:
        soundtrack = Path(staging) / "preview.wav"
        subprocess.run([
            get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-nostdin",
            "-ss", str(args.audio_start), "-i", str(args.audio.resolve()),
            "-map", "0:a:0", "-af", "apad", "-t", str(DURATION), str(soundtrack),
        ], check=True)
        preview(film, args.preview_height, soundtrack)


def run_cli(film_type, default_output, default_audio=None, credit=None):
    parser = argparse.ArgumentParser(description=film_type.title)
    parser.add_argument("mode", choices=("preview", "export"), nargs="?", default="preview")
    parser.add_argument("--output", type=Path, default=Path(default_output))
    audio_group = parser.add_mutually_exclusive_group()
    audio_group.add_argument("--audio", type=Path, default=default_audio)
    audio_group.add_argument("--mute", action="store_true")
    parser.add_argument("--audio-start", type=float, default=0)
    parser.add_argument("--preview-height", type=int, default=820, metavar="PX")
    args = parser.parse_args()
    if args.mute:
        args.audio = None
    if args.audio is not None and not args.audio.is_file():
        parser.error("--audio must point to a local audio file")
    if not math.isfinite(args.audio_start) or args.audio_start < 0:
        parser.error("--audio-start must be a nonnegative time in seconds")
    if args.preview_height < 120:
        parser.error("--preview-height must be at least 120 px")
    pygame.font.init()
    try:
        film = film_type()
        if args.mode == "export":
            use_credit = credit if args.audio == default_audio else None
            export(film, args.output, args.audio, args.audio_start, use_credit)
        elif args.audio is not None:
            preview_with_audio(film, args)
        else:
            preview(film, args.preview_height)
    finally:
        pygame.quit()


