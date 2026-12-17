# RICKROLL.EXE — Fullscreen Colour ASCII Player

A minimalist, full-screen ASCII animation player. It starts the supplied Tenor animation and the included audio automatically, loops both continuously, and shows **no playback buttons, menus, status bars, or window decorations**.

## What happens when you launch it

1. The app automatically downloads the exact GIF from the Tenor link below on first launch and saves it in `assets/rrt_reference.gif`.
2. Every animation frame is converted into coloured ASCII characters. The original frame colours are retained, so the person is rendered as a coloured character portrait rather than as ordinary video.
3. The included audio starts automatically.
4. The GIF loops continuously, and the audio track repeats continuously.
5. Press **Esc** or **Q** to exit. You can also use Alt+F4. There are no on-screen controls.

The animation and audio loop independently, so they do not stop at the same time.

## Windows setup

1. Install Python 3.10 or newer from <https://www.python.org/downloads/>. During setup, enable **Add Python to PATH**.
2. Extract the ZIP file.
3. Make sure the computer is connected to the internet on its first run (so the app can fetch the GIF).
4. Double-click `run_windows.bat`.
5. The launcher creates a virtual environment, installs the required packages, then opens the player directly in full-screen mode.

Subsequent launches use the cached GIF and do not need to download it again.

## macOS / Linux

Run these commands from the extracted project folder:

```bash
chmod +x run_mac_linux.sh
./run_mac_linux.sh
```

On Linux, install your distribution's SDL2 audio/video runtime libraries if pygame reports a missing SDL library.

## No manual loading

There is no Load GIF or Load Music button. Both assets are selected automatically:

- Animation: `assets/rrt_reference.gif` (automatically downloaded on the first launch).
- Music: `assets/rickroll_loop.wav` (already included in this ZIP).

If the first-run Tenor download is blocked by your network, download the GIF from <https://tenor.com/view/rrt-gif-8620676838080875721> and save it as `assets/rrt_reference.gif`. Relaunch the app; there is still no file picker or loading screen.

## Audio note

The audio file included here was converted from the MP3 uploaded with the request (the original MP3 is also kept in `assets/original_uploaded_audio.mp3`). That upload is approximately **8.8 seconds long**, so this exact excerpt repeats every 8.8 seconds. To use a full-length recording, replace `assets/rickroll_loop.wav` with a WAV version of the complete recording, keeping the same filename.

## Technical details

- Python 3.10+
- Pygame CE for the borderless full-screen playback and audio loop
- Pillow for GIF decoding
- NumPy for luminance mapping and colour-preserving ASCII conversion
- Fixed-width character grid with a dense brightness ramp
- Background suppression when the GIF has a reasonably uniform background
- `Esc` / `Q` exits; Alt+F4 is also supported

## Source references

- User-provided animation: <https://tenor.com/view/rrt-gif-8620676838080875721>
- User-provided music reference: <https://www.youtube.com/watch?v=dQw4w9WgXcQ>
- Visual inspiration: <https://github.com/iremcnar/eyeTutorial>

The GIF and music remain the property of their respective rights holders. This project ZIP includes only the audio file supplied by the user; the Tenor GIF is fetched directly from Tenor on the first launch.
