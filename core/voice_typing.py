"""
Offline Telugu Voice Typing Wrapper using whisper.cpp (language locked to Telugu: `-l te`).

Features:
- Lightweight quantized multilingual GGML model registry with on-demand HTTPS download
  (models are NEVER bundled in the core installer).
- Cross-platform 16kHz mono 16-bit PCM audio capture:
    1. sounddevice (if installed)
    2. PyAudio (if installed)
    3. miniaudio (if installed)
    4. Windows native winmm.dll (waveIn*) pure-ctypes fallback (zero external deps)
    5. Linux CLI fallback (arecord / parecord / pw-record / ffmpeg)
- Automatic whisper.cpp binary discovery (`whisper-cli` / `whisper-cpp` / `main`).
- Clean state machine (`VoiceTypingController`) for hotkeys (`F9` / `Ctrl+Alt+V`) and tray UI.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from enum import Enum
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Callable, Dict, List, Optional
import urllib.request
import wave
import zipfile

SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2  # 16-bit signed PCM

DEFAULT_MODEL_KEY = "small-q5_1"

HF_BASE_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main"
WHISPER_RELEASES_API = "https://api.github.com/repos/ggml-org/whisper.cpp/releases/latest"


@dataclass(frozen=True)
class WhisperModelInfo:
    key: str
    filename: str
    size_mb: int
    description: str

    @property
    def url(self) -> str:
        return f"{HF_BASE_URL}/{self.filename}"


WHISPER_MODELS: Dict[str, WhisperModelInfo] = {
    "base": WhisperModelInfo(
        key="base",
        filename="ggml-base.bin",
        size_mb=142,
        description="Fast multilingual model (~142 MB)",
    ),
    "small-q5_1": WhisperModelInfo(
        key="small-q5_1",
        filename="ggml-small-q5_1.bin",
        size_mb=190,
        description="Recommended quantized Telugu model (~190 MB)",
    ),
    "medium-q5_0": WhisperModelInfo(
        key="medium-q5_0",
        filename="ggml-medium-q5_0.bin",
        size_mb=539,
        description="High accuracy quantized model (~539 MB)",
    ),
}


class VoiceState(str, Enum):
    IDLE = "idle"
    DOWNLOADING = "downloading"
    LISTENING = "listening"
    TRANSCRIBING = "transcribing"
    ERROR = "error"


def get_app_data_dir() -> Path:
    """Return per-user writable TeluguKey data directory."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "TeluguKey"
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(xdg) / "telugukey"


def get_models_dir() -> Path:
    return get_app_data_dir() / "models"


def get_bin_dir() -> Path:
    return get_app_data_dir() / "bin"


def get_model_path(model_key: str = DEFAULT_MODEL_KEY) -> Path:
    info = WHISPER_MODELS.get(model_key, WHISPER_MODELS[DEFAULT_MODEL_KEY])
    return get_models_dir() / info.filename


def is_model_downloaded(model_key: str = DEFAULT_MODEL_KEY) -> bool:
    path = get_model_path(model_key)
    return path.exists() and path.stat().st_size > 1_000_000


def find_whisper_binary(extra_dirs: Optional[List[Path]] = None) -> Optional[Path]:
    """Locate a local whisper.cpp CLI executable (`whisper-cli`, `whisper-cpp`, or `main`)."""
    names = (
        ["whisper-cli.exe", "whisper-cpp.exe", "main.exe"]
        if os.name == "nt"
        else ["whisper-cli", "whisper-cpp", "main"]
    )
    search_dirs: List[Path] = []
    if extra_dirs:
        search_dirs.extend(extra_dirs)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        search_dirs.append(Path(meipass) / "whisper")
        search_dirs.append(Path(meipass))
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        search_dirs.append(exe_dir / "whisper")
        search_dirs.append(exe_dir)
    search_dirs.append(get_bin_dir())

    for directory in search_dirs:
        for name in names:
            candidate = directory / name
            if candidate.is_file():
                return candidate

    for name in ("whisper-cli", "whisper-cpp"):
        found = shutil.which(name)
        if found:
            return Path(found)

    # Check bundled `main` only if it isn't a random unrelated script
    main_found = shutil.which("whisper-main")
    if main_found:
        return Path(main_found)
    return None


def download_model(
    model_key: str = DEFAULT_MODEL_KEY,
    progress_cb: Optional[Callable[[int, int], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Path:
    """Download a quantized GGML Whisper model on demand (atomic `.part` -> `.bin`)."""
    if model_key not in WHISPER_MODELS:
        raise ValueError(f"Unknown Whisper model: {model_key}")
    info = WHISPER_MODELS[model_key]
    dest_dir = get_models_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / info.filename
    if dest_path.exists() and dest_path.stat().st_size > 1_000_000:
        return dest_path

    tmp_path = dest_dir / f"{info.filename}.part"
    req = urllib.request.Request(
        info.url,
        headers={"User-Agent": "TeluguKey/2.0 (offline voice typing)"},
    )
    downloaded = 0
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            total = int(resp.headers.get("Content-Length") or (info.size_mb * 1024 * 1024))
            with open(tmp_path, "wb") as out:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise InterruptedError("Model download cancelled")
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if progress_cb is not None:
                        progress_cb(downloaded, total)
        tmp_path.replace(dest_path)
        return dest_path
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def download_whisper_binary_windows(
    progress_cb: Optional[Callable[[int, int], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Path:
    """Download the latest prebuilt Windows x64 whisper.cpp binary zip on demand."""
    if os.name != "nt":
        raise RuntimeError(
            "Install whisper.cpp locally on Linux (e.g. build `whisper-cli` and place it in "
            f"{get_bin_dir()} or on PATH)."
        )
    req = urllib.request.Request(
        WHISPER_RELEASES_API,
        headers={"User-Agent": "TeluguKey/2.0"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        release = json.loads(resp.read().decode("utf-8"))

    assets = release.get("assets", [])
    is_x64 = platform.machine().lower() in ("amd64", "x86_64")
    preferred = "bin-x64" if is_x64 else "bin-Win32"
    zip_url = None
    for asset in assets:
        name = str(asset.get("name", ""))
        if name.endswith(".zip") and preferred.lower() in name.lower() and "cuda" not in name.lower():
            zip_url = asset.get("browser_download_url")
            break
    if not zip_url:
        raise RuntimeError("Could not find a prebuilt Windows CPU whisper.cpp release archive.")

    bin_dir = get_bin_dir()
    bin_dir.mkdir(parents=True, exist_ok=True)
    tmp_zip = bin_dir / "whisper-bin.zip.part"
    try:
        zreq = urllib.request.Request(zip_url, headers={"User-Agent": "TeluguKey/2.0"})
        downloaded = 0
        with urllib.request.urlopen(zreq, timeout=60) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            with open(tmp_zip, "wb") as out:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise InterruptedError("Binary download cancelled")
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if progress_cb is not None:
                        progress_cb(downloaded, total)

        with zipfile.ZipFile(tmp_zip, "r") as zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                fname = Path(member.filename).name
                if fname.lower().endswith((".exe", ".dll")):
                    target = bin_dir / fname
                    with zf.open(member) as src, open(target, "wb") as dst:
                        shutil.copyfileobj(src, dst)
    finally:
        if tmp_zip.exists():
            try:
                tmp_zip.unlink()
            except OSError:
                pass

    binary = find_whisper_binary()
    if not binary:
        raise RuntimeError("Downloaded archive did not contain whisper-cli.exe or main.exe.")
    return binary


def build_whisper_command(
    binary_path: Path,
    model_path: Path,
    wav_path: Path,
    language: str = "te",
    threads: Optional[int] = None,
) -> List[str]:
    """Construct the whisper.cpp CLI invocation locked to Telugu (`-l te`)."""
    cpu_threads = threads or max(1, min(8, os.cpu_count() or 4))
    return [
        str(binary_path),
        "-m",
        str(model_path),
        "-f",
        str(wav_path),
        "-l",
        language,
        "-nt",
        "--no-prints",
        "-t",
        str(cpu_threads),
    ]


_NOISE_PATTERNS = re.compile(
    r"^\s*(\[BLANK_AUDIO\]|\(music\)|\[music\]|\(silence\)|\[silence\]|\(.*?\)|\[.*?\])\s*$",
    re.IGNORECASE,
)


def clean_transcript(raw_output: str) -> str:
    """Strip whisper.cpp diagnostics, timestamps, and non-speech markers."""
    lines: List[str] = []
    for line in raw_output.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("whisper_", "ggml_", "main:", "system_info:")):
            continue
        # Remove leading [00:00:00.000 --> 00:00:03.000] if present
        stripped = re.sub(r"^\[\d{2}:\d{2}:\d{2}\.\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}\.\d{3}\]\s*", "", stripped)
        if not stripped or _NOISE_PATTERNS.match(stripped):
            continue
        lines.append(stripped)
    return " ".join(lines).strip()


def transcribe_audio(
    wav_path: Path,
    model_key: str = DEFAULT_MODEL_KEY,
    binary_path: Optional[Path] = None,
    language: str = "te",
    timeout: int = 120,
) -> str:
    """Run whisper.cpp locally on a 16kHz mono PCM WAV file and return Telugu text."""
    exe = binary_path or find_whisper_binary()
    if exe is None:
        raise FileNotFoundError(
            "whisper.cpp binary not found. Place `whisper-cli` in "
            f"{get_bin_dir()} or install it on PATH."
        )
    model = get_model_path(model_key)
    if not model.exists():
        raise FileNotFoundError(f"Whisper model not found: {model}")

    cmd = build_whisper_command(exe, model, wav_path, language=language)
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        creationflags=creationflags,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"whisper.cpp exited with code {proc.returncode}: {err[:300]}")
    out = proc.stdout.decode("utf-8", errors="replace")
    return clean_transcript(out)


def _write_wav_bytes(pcm_bytes: bytes, path: Path) -> Path:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm_bytes)
    return path


class _WinMMRecorder:
    """Pure-ctypes Windows winmm.dll 16kHz mono 16-bit PCM recorder (zero external deps)."""

    WAVE_MAPPER = 0xFFFFFFFF
    WAVE_FORMAT_PCM = 1
    CALLBACK_NULL = 0
    WHDR_DONE = 0x00000001
    BUF_SIZE = SAMPLE_RATE * SAMPLE_WIDTH // 5  # 200 ms chunks
    NUM_BUFS = 4

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._pcm = io.BytesIO()
        self._error: Optional[Exception] = None

    def start(self) -> None:
        self._stop_event.clear()
        self._pcm = io.BytesIO()
        self._error = None
        self._thread = threading.Thread(target=self._record_loop, daemon=True)
        self._thread.start()

    def stop(self, out_path: Path) -> Path:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
        if self._error is not None:
            raise self._error
        return _write_wav_bytes(self._pcm.getvalue(), out_path)

    def _record_loop(self) -> None:
        try:
            winmm = ctypes.WinDLL("winmm")

            class WAVEFORMATEX(ctypes.Structure):
                _fields_ = [
                    ("wFormatTag", ctypes.c_ushort),
                    ("nChannels", ctypes.c_ushort),
                    ("nSamplesPerSec", ctypes.c_uint32),
                    ("nAvgBytesPerSec", ctypes.c_uint32),
                    ("nBlockAlign", ctypes.c_ushort),
                    ("wBitsPerSample", ctypes.c_ushort),
                    ("cbSize", ctypes.c_ushort),
                ]

            class WAVEHDR(ctypes.Structure):
                _fields_ = [
                    ("lpData", ctypes.c_char_p),
                    ("dwBufferLength", ctypes.c_uint32),
                    ("dwBytesRecorded", ctypes.c_uint32),
                    ("dwUser", ctypes.c_size_t),
                    ("dwFlags", ctypes.c_uint32),
                    ("dwLoops", ctypes.c_uint32),
                    ("lpNext", ctypes.c_void_p),
                    ("reserved", ctypes.c_size_t),
                ]

            fmt = WAVEFORMATEX(
                wFormatTag=self.WAVE_FORMAT_PCM,
                nChannels=CHANNELS,
                nSamplesPerSec=SAMPLE_RATE,
                nAvgBytesPerSec=SAMPLE_RATE * CHANNELS * SAMPLE_WIDTH,
                nBlockAlign=CHANNELS * SAMPLE_WIDTH,
                wBitsPerSample=SAMPLE_WIDTH * 8,
                cbSize=0,
            )
            hwave = ctypes.c_void_p()
            rc = winmm.waveInOpen(
                ctypes.byref(hwave),
                self.WAVE_MAPPER,
                ctypes.byref(fmt),
                0,
                0,
                self.CALLBACK_NULL,
            )
            if rc != 0:
                raise RuntimeError(f"waveInOpen failed (code {rc}). Check microphone permissions.")

            raw_bufs = [ctypes.create_string_buffer(self.BUF_SIZE) for _ in range(self.NUM_BUFS)]
            headers = []
            for rb in raw_bufs:
                hdr = WAVEHDR(
                    lpData=ctypes.cast(rb, ctypes.c_char_p),
                    dwBufferLength=self.BUF_SIZE,
                )
                winmm.waveInPrepareHeader(hwave, ctypes.byref(hdr), ctypes.sizeof(hdr))
                winmm.waveInAddBuffer(hwave, ctypes.byref(hdr), ctypes.sizeof(hdr))
                headers.append((rb, hdr))

            winmm.waveInStart(hwave)
            try:
                while not self._stop_event.is_set():
                    any_done = False
                    for rb, hdr in headers:
                        if hdr.dwFlags & self.WHDR_DONE:
                            any_done = True
                            if hdr.dwBytesRecorded > 0:
                                self._pcm.write(rb.raw[: hdr.dwBytesRecorded])
                            hdr.dwBytesRecorded = 0
                            hdr.dwFlags &= ~self.WHDR_DONE
                            winmm.waveInAddBuffer(hwave, ctypes.byref(hdr), ctypes.sizeof(hdr))
                    if not any_done:
                        time.sleep(0.02)
            finally:
                winmm.waveInStop(hwave)
                winmm.waveInReset(hwave)
                for rb, hdr in headers:
                    if hdr.dwBytesRecorded > 0:
                        self._pcm.write(rb.raw[: hdr.dwBytesRecorded])
                    winmm.waveInUnprepareHeader(hwave, ctypes.byref(hdr), ctypes.sizeof(hdr))
                winmm.waveInClose(hwave)
        except Exception as exc:
            self._error = exc


class AudioRecorder:
    """Cross-platform 16kHz mono 16-bit PCM microphone recorder."""

    def __init__(self) -> None:
        self._mode: str = ""
        self._proc: Optional[subprocess.Popen[bytes]] = None
        self._tmp_wav: Optional[Path] = None
        self._winmm: Optional[_WinMMRecorder] = None
        self._sd_stream = None
        self._sd_frames: List[bytes] = []
        self._pa = None
        self._pa_stream = None
        self._pa_frames: List[bytes] = []
        self._pa_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def start(self, out_path: Path) -> None:
        self._tmp_wav = out_path
        self._stop_event.clear()

        # 1. Try sounddevice
        try:
            import sounddevice as sd  # type: ignore

            self._sd_frames = []

            def _cb(indata, _frames, _time_info, _status) -> None:
                self._sd_frames.append(bytes(indata))

            self._sd_stream = sd.RawInputStream(
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                callback=_cb,
            )
            self._sd_stream.start()
            self._mode = "sounddevice"
            return
        except Exception:
            self._sd_stream = None

        # 2. Try PyAudio
        try:
            import pyaudio  # type: ignore

            self._pa = pyaudio.PyAudio()
            self._pa_frames = []
            self._pa_stream = self._pa.open(
                format=pyaudio.paInt16,
                channels=CHANNELS,
                rate=SAMPLE_RATE,
                input=True,
                frames_per_buffer=1024,
            )

            def _pa_loop() -> None:
                while not self._stop_event.is_set() and self._pa_stream is not None:
                    self._pa_frames.append(self._pa_stream.read(1024, exception_on_overflow=False))

            self._pa_thread = threading.Thread(target=_pa_loop, daemon=True)
            self._pa_thread.start()
            self._mode = "pyaudio"
            return
        except Exception:
            if self._pa is not None:
                try:
                    self._pa.terminate()
                except Exception:
                    pass
                self._pa = None
            self._pa_stream = None

        # 3. Windows native pure-ctypes winmm.dll fallback
        if os.name == "nt":
            self._winmm = _WinMMRecorder()
            self._winmm.start()
            self._mode = "winmm"
            return

        # 4. Linux CLI fallback (arecord / parecord / pw-record / ffmpeg)
        cmd = _find_linux_record_cmd(out_path)
        if cmd is not None:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._mode = "subprocess"
            return

        raise RuntimeError(
            "No audio capture backend found. Install `sounddevice` (pip install sounddevice) "
            "or system `arecord` / `parecord` / `ffmpeg`."
        )

    def stop(self) -> Path:
        out_path = self._tmp_wav
        if out_path is None:
            raise RuntimeError("Recorder was not started")

        self._stop_event.set()
        if self._mode == "sounddevice" and self._sd_stream is not None:
            self._sd_stream.stop()
            self._sd_stream.close()
            self._sd_stream = None
            return _write_wav_bytes(b"".join(self._sd_frames), out_path)

        if self._mode == "pyaudio" and self._pa_stream is not None:
            if self._pa_thread is not None:
                self._pa_thread.join(timeout=3.0)
            self._pa_stream.stop_stream()
            self._pa_stream.close()
            self._pa_stream = None
            if self._pa is not None:
                self._pa.terminate()
                self._pa = None
            return _write_wav_bytes(b"".join(self._pa_frames), out_path)

        if self._mode == "winmm" and self._winmm is not None:
            path = self._winmm.stop(out_path)
            self._winmm = None
            return path

        if self._mode == "subprocess" and self._proc is not None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                self._proc.kill()
            self._proc = None
            return out_path

        raise RuntimeError("Audio recorder stopped in unknown state")


def _find_linux_record_cmd(out_path: Path) -> Optional[List[str]]:
    if shutil.which("arecord"):
        return [
            "arecord",
            "-q",
            "-f",
            "S16_LE",
            "-r",
            str(SAMPLE_RATE),
            "-c",
            str(CHANNELS),
            str(out_path),
        ]
    if shutil.which("pw-record"):
        return [
            "pw-record",
            "--rate",
            str(SAMPLE_RATE),
            "--channels",
            str(CHANNELS),
            "--format",
            "s16",
            str(out_path),
        ]
    if shutil.which("parecord"):
        return [
            "parecord",
            "--rate",
            str(SAMPLE_RATE),
            "--channels",
            str(CHANNELS),
            "--format",
            "s16le",
            "--file-format=wav",
            str(out_path),
        ]
    if shutil.which("ffmpeg"):
        return [
            "ffmpeg",
            "-y",
            "-f",
            "pulse",
            "-i",
            "default",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            str(CHANNELS),
            "-c:a",
            "pcm_s16le",
            str(out_path),
        ]
    return None


class VoiceTypingController:
    """High-level toggleable Telugu voice-typing state machine."""

    def __init__(
        self,
        on_state_change: Optional[Callable[[VoiceState, str], None]] = None,
        on_text: Optional[Callable[[str], None]] = None,
        model_key: str = DEFAULT_MODEL_KEY,
    ) -> None:
        self.on_state_change = on_state_change
        self.on_text = on_text
        self.model_key = model_key
        self._lock = threading.Lock()
        self._state = VoiceState.IDLE
        self._recorder = AudioRecorder()
        self._tmp_wav: Optional[Path] = None
        self._cancel_event = threading.Event()

    @property
    def state(self) -> VoiceState:
        with self._lock:
            return self._state

    def _emit(self, state: VoiceState, message: str = "") -> None:
        with self._lock:
            self._state = state
        if self.on_state_change is not None:
            try:
                self.on_state_change(state, message)
            except Exception:
                pass

    def toggle(self) -> None:
        """Toggle between listening and transcribing (or start on-demand download)."""
        st = self.state
        if st == VoiceState.LISTENING:
            self.stop_and_transcribe()
        elif st in (VoiceState.IDLE, VoiceState.ERROR):
            self.start()
        elif st == VoiceState.DOWNLOADING:
            self.cancel()

    def cancel(self) -> None:
        self._cancel_event.set()
        if self.state == VoiceState.LISTENING:
            try:
                self._recorder.stop()
            except Exception:
                pass
        self._cleanup_wav()
        self._emit(VoiceState.IDLE, "")

    def start(self) -> None:
        self._cancel_event.clear()
        if find_whisper_binary() is None or not is_model_downloaded(self.model_key):
            threading.Thread(target=self._prepare_then_record, daemon=True).start()
            return
        self._begin_recording()

    def _prepare_then_record(self) -> None:
        try:
            if find_whisper_binary() is None:
                if os.name == "nt":
                    self._emit(VoiceState.DOWNLOADING, "Downloading whisper.cpp...")

                    def _bin_prog(done: int, total: int) -> None:
                        pct = int(done * 100 / total) if total else 0
                        self._emit(VoiceState.DOWNLOADING, f"Downloading whisper.cpp ({pct}%)")

                    download_whisper_binary_windows(
                        progress_cb=_bin_prog, cancel_event=self._cancel_event
                    )
                else:
                    self._emit(
                        VoiceState.ERROR,
                        f"whisper-cli not found. Install whisper.cpp or copy to {get_bin_dir()}",
                    )
                    return

            if not is_model_downloaded(self.model_key):
                info = WHISPER_MODELS[self.model_key]
                self._emit(
                    VoiceState.DOWNLOADING,
                    f"Downloading Telugu model ({info.size_mb} MB)...",
                )

                def _mod_prog(done: int, total: int) -> None:
                    pct = int(done * 100 / total) if total else 0
                    mb = done / (1024 * 1024)
                    self._emit(
                        VoiceState.DOWNLOADING,
                        f"Downloading {info.key} ({pct}% · {mb:.0f} MB)",
                    )

                download_model(
                    self.model_key,
                    progress_cb=_mod_prog,
                    cancel_event=self._cancel_event,
                )

            if self._cancel_event.is_set():
                self._emit(VoiceState.IDLE, "")
                return
            self._begin_recording()
        except InterruptedError:
            self._emit(VoiceState.IDLE, "")
        except Exception as exc:
            self._emit(VoiceState.ERROR, str(exc)[:140])

    def _begin_recording(self) -> None:
        try:
            fd, path = tempfile.mkstemp(prefix="telugukey_voice_", suffix=".wav")
            os.close(fd)
            self._tmp_wav = Path(path)
            self._recorder.start(self._tmp_wav)
            self._emit(VoiceState.LISTENING, "Listening... (F9 to stop)")
        except Exception as exc:
            self._cleanup_wav()
            self._emit(VoiceState.ERROR, str(exc)[:140])

    def stop_and_transcribe(self) -> None:
        self._emit(VoiceState.TRANSCRIBING, "Transcribing Telugu...")
        threading.Thread(target=self._finish_and_transcribe, daemon=True).start()

    def _finish_and_transcribe(self) -> None:
        try:
            wav_path = self._recorder.stop()
            if not wav_path.exists() or wav_path.stat().st_size < 1000:
                self._emit(VoiceState.IDLE, "")
                return
            text = transcribe_audio(wav_path, model_key=self.model_key, language="te")
            self._emit(VoiceState.IDLE, "")
            if text and self.on_text is not None:
                self.on_text(text)
        except Exception as exc:
            self._emit(VoiceState.ERROR, str(exc)[:140])
        finally:
            self._cleanup_wav()

    def _cleanup_wav(self) -> None:
        if self._tmp_wav is not None and self._tmp_wav.exists():
            try:
                self._tmp_wav.unlink()
            except OSError:
                pass
        self._tmp_wav = None
