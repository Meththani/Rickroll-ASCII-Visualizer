#!/usr/bin/env python3
"""Fullscreen, button-free, looping colour-ASCII Rickroll player."""
from __future__ import annotations

import ctypes
import io
import sys
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pygame
from PIL import Image, ImageSequence

APP_DIR = Path(__file__).resolve().parent
ASSETS_DIR = APP_DIR / "assets"
GIF_PATH = ASSETS_DIR / "rrt_reference.gif"
MUSIC_PATH = ASSETS_DIR / "rickroll_loop.wav"
ERROR_LOG = APP_DIR / "startup_error.log"

# Direct media URL for the GIF page supplied by the user.
GIF_URL = "https://media1.tenor.com/m/d6LL6PE_jMkAAAAd/rrt.gif"

# Dense character ramp: darker pixels use lighter marks; brighter pixels use
# denser glyphs. RGB colours are taken from the original GIF frame pixels.
CHAR_RAMP = " .,:;irsXA253hMHGS#9B&@"
ASCII_COLUMNS = 112
MAX_CACHED_FRAME_BYTES = 180 * 1024 * 1024
MAX_RENDER_SIDE = 1360
BACKGROUND = (4, 5, 9)


@dataclass(frozen=True)
class VideoFrame:
    image: Image.Image
    duration_ms: int


def log_error(message: str) -> None:
    try:
        ERROR_LOG.write_text(message, encoding="utf-8")
    except OSError:
        pass


def show_startup_error(message: str) -> None:
    """Show a native error only if startup fails; normal playback has no UI."""
    log_error(message)
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.MessageBoxW(
                0,
                message + "\n\nSee startup_error.log for details.",
                "Rickroll ASCII Player - Startup Error",
                0x10,
            )
            return
        except Exception:
            pass
    print(message, file=sys.stderr)


def ensure_gif() -> Path:
    """Use a cached GIF, or fetch it automatically on the first launch."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if GIF_PATH.is_file() and GIF_PATH.stat().st_size > 1_000:
        return GIF_PATH

    request = urllib.request.Request(
        GIF_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; RickrollASCIIPlayer/2.0)",
            "Referer": "https://tenor.com/",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read()
            content_type = response.headers.get("Content-Type", "")
    except (OSError, urllib.error.URLError) as exc:
        raise RuntimeError(
            "The Tenor animation could not be downloaded. Connect to the internet "
            "for the first launch, or place the GIF at:\n"
            f"{GIF_PATH}"
        ) from exc

    if not data.startswith((b"GIF87a", b"GIF89a")):
        raise RuntimeError(
            "Tenor did not return a GIF file "
            f"(received Content-Type: {content_type or 'unknown'})."
        )
    GIF_PATH.write_bytes(data)
    return GIF_PATH


def read_gif(path: Path) -> list[VideoFrame]:
    frames: list[VideoFrame] = []
    with Image.open(path) as source:
        for item in ImageSequence.Iterator(source):
            duration = int(item.info.get("duration", source.info.get("duration", 80)) or 80)
            duration = max(25, min(duration, 2_000))
            rgba = item.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (*BACKGROUND, 255))
            background.alpha_composite(rgba)
            frames.append(VideoFrame(background.convert("RGB"), duration))
    if not frames:
        raise RuntimeError("The downloaded GIF contains no readable frames.")
    return frames


def estimate_corner_background(pixels: np.ndarray) -> tuple[np.ndarray | None, bool]:
    h, w, _ = pixels.shape
    ph, pw = max(2, int(h * 0.08)), max(2, int(w * 0.08))
    patches = (
        pixels[:ph, :pw].reshape(-1, 3),
        pixels[:ph, -pw:].reshape(-1, 3),
        pixels[-ph:, :pw].reshape(-1, 3),
        pixels[-ph:, -pw:].reshape(-1, 3),
    )
    medians = np.array([np.median(patch, axis=0) for patch in patches], dtype=np.float32)
    center = np.median(medians, axis=0)
    spread = float(np.max(np.linalg.norm(medians - center, axis=1)))
    return (center, True) if spread < 58.0 else (None, False)


def frame_to_ascii(
    image: Image.Image,
    columns: int = ASCII_COLUMNS,
    contrast: float = 1.22,
) -> list[list[tuple[str, tuple[int, int, int]]]]:
    """Map a frame to coloured ASCII glyphs, retaining the source RGB palette."""
    width, height = image.size
    rows = max(1, int(round((height / max(1, width)) * columns * 0.54)))
    resized = image.convert("RGB").resize((columns, rows), Image.Resampling.LANCZOS)
    pixels = np.asarray(resized, dtype=np.float32)

    corner, plain_background = estimate_corner_background(pixels)
    background_mask = np.zeros((rows, columns), dtype=bool)
    if plain_background and corner is not None:
        distance = np.linalg.norm(pixels - corner[None, None, :], axis=2)
        background_mask = distance < 20.0
        fade = np.clip((distance - 8.0) / 50.0, 0.0, 1.0)
        pixels = pixels * (0.20 + 0.80 * fade[:, :, None])

    pixels = np.clip((pixels - 127.5) * contrast + 127.5, 0, 255)
    luminance = (
        0.2126 * pixels[:, :, 0]
        + 0.7152 * pixels[:, :, 1]
        + 0.0722 * pixels[:, :, 2]
    )
    luminance = np.clip(luminance + 8.0, 0, 255)
    char_values = np.power(luminance / 255.0, 0.84) * (len(CHAR_RAMP) - 1)
    char_indices = np.clip(np.rint(char_values).astype(np.int16), 0, len(CHAR_RAMP) - 1)
    char_indices = np.where((luminance < 25.0) & ~background_mask, 1, char_indices)

    # Quantized full-colour pixels make the person readable while keeping the
    # number of distinct rendered colour runs practical for real-time playback.
    rgb = np.clip((pixels + 15.5) // 32 * 32 + 15, 0, 255).astype(np.uint8)
    result: list[list[tuple[str, tuple[int, int, int]]]] = []
    for y in range(rows):
        line: list[tuple[str, tuple[int, int, int]]] = []
        for x in range(columns):
            ch = " " if background_mask[y, x] else CHAR_RAMP[int(char_indices[y, x])]
            r, g, b = (int(v) for v in rgb[y, x])
            line.append((ch, (r, g, b)))
        result.append(line)
    return result


def render_ascii_frame(
    frame: VideoFrame,
    font: pygame.font.Font,
    cell_width: int,
    line_height: int,
    columns: int,
    target_side: int,
) -> pygame.Surface:
    rows = frame_to_ascii(frame.image, columns=columns)
    logical = pygame.Surface((columns * cell_width, len(rows) * line_height)).convert()
    logical.fill(BACKGROUND)

    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            colour = row[x][1]
            end = x + 1
            while end < len(row) and row[end][1] == colour:
                end += 1
            text = "".join(row[index][0] for index in range(x, end))
            if text.strip():
                glyphs = font.render(text, True, colour)
                logical.blit(glyphs, (x * cell_width, y * line_height))
            x = end

    width, height = logical.get_size()
    scale = min(target_side / max(1, width), target_side / max(1, height))
    output_size = (max(1, int(width * scale)), max(1, int(height * scale)))
    if output_size != logical.get_size():
        logical = pygame.transform.smoothscale(logical, output_size)
    return logical


def prepare_frame_surfaces(
    frames: list[VideoFrame],
    screen_size: tuple[int, int],
) -> tuple[list[pygame.Surface | None], pygame.font.Font, int, int, int, bool]:
    screen_w, screen_h = screen_size
    side = max(480, min(int(min(screen_w, screen_h) * 0.94), MAX_RENDER_SIDE))

    # Use a fixed character grid so the subject remains visually consistent
    # throughout the animation and across different monitor resolutions.
    rows_estimate = max(1, int(round(ASCII_COLUMNS * 0.54)))
    desired_line_height = max(12, int(side / rows_estimate))
    font_size = max(10, min(28, int(desired_line_height * 0.82)))
    font_path = (
        pygame.font.match_font("consolas")
        or pygame.font.match_font("dejavusansmono")
        or pygame.font.match_font("liberationmono")
        or pygame.font.get_default_font()
    )
    font = pygame.font.Font(font_path, font_size)
    cell_width = max(1, font.size("M")[0])
    line_height = max(1, font.get_linesize())

    logical_w = ASCII_COLUMNS * cell_width
    logical_h = rows_estimate * line_height
    fit_scale = min(side / logical_w, side / logical_h)
    target_side = max(480, int(min(side, max(logical_w, logical_h) * fit_scale)))
    target_side = min(target_side, side)

    bytes_per_frame = target_side * target_side * 4
    max_frames = max(2, min(len(frames), MAX_CACHED_FRAME_BYTES // max(1, bytes_per_frame)))
    all_fit = len(frames) <= max_frames

    cache: list[pygame.Surface | None] = [None] * len(frames)
    cache_indices = range(len(frames)) if all_fit else range(min(3, len(frames)))
    for index in cache_indices:
        cache[index] = render_ascii_frame(
            frames[index], font, cell_width, line_height, ASCII_COLUMNS, target_side
        )

    # Keep the font metrics alongside the initial surfaces so lazily rendered
    # frames use exactly the same grid and do not jump in size.
    return cache, font, cell_width, line_height, target_side, all_fit


def run_player() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    source = ensure_gif()
    frames = read_gif(source)
    if not MUSIC_PATH.is_file():
        raise RuntimeError(f"Bundled music file is missing:\n{MUSIC_PATH}")

    pygame.init()
    pygame.mixer.init()
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    pygame.display.set_caption("Rickroll ASCII")
    pygame.mouse.set_visible(False)
    pygame.display.set_allow_screensaver(False)
    screen.fill(BACKGROUND)
    pygame.display.flip()

    surfaces, font, cell_width, line_height, target_side, all_frames_cached = prepare_frame_surfaces(
        frames, screen.get_size()
    )
    screen_w, screen_h = screen.get_size()
    first = surfaces[0]
    if first is None:
        surfaces[0] = render_ascii_frame(
            frames[0], font, cell_width, line_height, ASCII_COLUMNS, target_side
        )

    # Centre the ASCII artwork, leaving black space around it when the screen
    # is a widescreen ratio and the clip itself is square.
    def destination(surface: pygame.Surface) -> pygame.Rect:
        rect = surface.get_rect()
        rect.center = (screen_w // 2, screen_h // 2)
        return rect

    # Audio and animation both begin at launch and loop forever independently.
    pygame.mixer.music.load(str(MUSIC_PATH))
    pygame.mixer.music.play(-1)

    frame_index = 0
    current = surfaces[0]
    assert current is not None
    next_frame_at = time.perf_counter() + frames[0].duration_ms / 1000.0
    clock = pygame.time.Clock()
    running = True

    try:
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False

            now = time.perf_counter()
            if now >= next_frame_at:
                frame_index = (frame_index + 1) % len(frames)
                if surfaces[frame_index] is None:
                    surfaces[frame_index] = render_ascii_frame(
                        frames[frame_index], font, cell_width, line_height,
                        ASCII_COLUMNS, target_side,
                    )
                    if not all_frames_cached and len(frames) > 4:
                        # Keep a moving four-frame window in RAM for long GIFs.
                        evict_index = (frame_index - 4) % len(frames)
                        if evict_index != frame_index:
                            surfaces[evict_index] = None
                current = surfaces[frame_index]
                while next_frame_at <= now:
                    next_frame_at += frames[frame_index].duration_ms / 1000.0

            screen.fill(BACKGROUND)
            screen.blit(current, destination(current))
            pygame.display.flip()
            clock.tick(60)
    finally:
        pygame.mixer.music.stop()
        pygame.mixer.quit()
        pygame.quit()


def main() -> int:
    try:
        run_player()
        return 0
    except Exception as exc:
        show_startup_error(f"Could not start the fullscreen ASCII player.\n\n{exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
