import asyncio
import base64
import io
import os
import threading
import time
import uuid

from pathlib import Path

import numpy as np
from PIL import Image
from dotenv import load_dotenv
from groq import Groq

from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus
from pipewire_capture import CaptureStream


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

VISION_MODEL = "qwen/qwen3.8-27b"

DEST = "org.freedesktop.portal.Desktop"
BASE = "/org/freedesktop/portal/desktop"
SCREENCAST = "org.freedesktop.portal.ScreenCast"
REQUEST = "org.freedesktop.portal.Request"
SESSION = "org.freedesktop.portal.Session"


# --------------------------------------------------
# LIVE SCREEN CAPTURE
# --------------------------------------------------

class ArviVision:

    def __init__(self):
        self.thread = None
        self.stop_event = threading.Event()
        self.ready_event = threading.Event()
        self.frame_lock = threading.Lock()

        self.latest_frame = None
        self.latest_frame_time = 0

        self.error = None
        self.active = False

    def start(self):
        if self.active:
            print("Arvi screen sharing is already active.")
            return

        self.stop_event.clear()
        self.ready_event.clear()
        self.error = None

        self.thread = threading.Thread(
            target=self._thread_main,
            daemon=True
        )

        self.thread.start()

        if not self.ready_event.wait(timeout=100):
            self.stop()
            raise RuntimeError(
                "Timed out waiting for GNOME screen-sharing permission."
            )

        if self.error:
            raise RuntimeError(str(self.error))

        if not self.active:
            raise RuntimeError("Screen capture did not start.")

        print("Arvi live screen observation is ready.")

    def _thread_main(self):
        try:
            asyncio.run(self._capture_loop())
        except Exception as exc:
            self.error = exc
            self.ready_event.set()
            print("Arvi capture thread error:", repr(exc))

    async def _capture_loop(self):

        bus = await MessageBus(
            negotiate_unix_fd=True
        ).connect()

        responses = {}
        waiters = {}

        session_path = None
        fd = None
        capture = None

        def handle_signal(msg):
            if (
                msg.message_type == MessageType.SIGNAL
                and msg.interface == REQUEST
                and msg.member == "Response"
            ):
                future = waiters.pop(msg.path, None)

                if future and not future.done():
                    future.set_result(msg.body)
                else:
                    responses[msg.path] = msg.body

            return False

        bus.add_message_handler(handle_signal)

        async def request(method, signature, body):

            reply = await bus.call(Message(
                destination=DEST,
                path=BASE,
                interface=SCREENCAST,
                member=method,
                signature=signature,
                body=body
            ))

            if reply.message_type == MessageType.ERROR:
                raise RuntimeError(
                    f"{method} failed: {reply.body}"
                )

            path = reply.body[0]

            if path in responses:
                result = responses.pop(path)
            else:
                future = asyncio.get_running_loop().create_future()
                waiters[path] = future

                try:
                    result = await asyncio.wait_for(
                        future,
                        timeout=90
                    )
                finally:
                    waiters.pop(path, None)

            code, values = result

            if code != 0:
                raise RuntimeError(
                    f"{method} cancelled or failed: {code}"
                )

            return {
                key: value.value
                if isinstance(value, Variant)
                else value
                for key, value in values.items()
            }

        try:
            token = uuid.uuid4().hex

            print("\nCreating Arvi screen-sharing session...")

            result = await request(
                "CreateSession",
                "a{sv}",
                [{
                    "handle_token": Variant(
                        "s", "arvi_" + token
                    ),
                    "session_handle_token": Variant(
                        "s", "arvi_session_" + token
                    )
                }]
            )

            session_path = result["session_handle"]

            print("Requesting monitor permission...")

            await request(
                "SelectSources",
                "oa{sv}",
                [
                    session_path,
                    {
                        "types": Variant("u", 1),
                        "multiple": Variant("b", False),
                        "handle_token": Variant(
                            "s", "arvi_select_" + token
                        )
                    }
                ]
            )

            print("Please approve screen sharing in GNOME.")

            result = await request(
                "Start",
                "osa{sv}",
                [
                    session_path,
                    "",
                    {
                        "handle_token": Variant(
                            "s", "arvi_start_" + token
                        )
                    }
                ]
            )

            streams = result.get("streams", [])

            if not streams:
                raise RuntimeError(
                    "GNOME returned no PipeWire streams."
                )

            node_id, properties = streams[0]

            width, height = properties["size"].value

            print(f"Monitor approved: {width}x{height}")
            print("Opening PipeWire remote...")

            reply = await bus.call(Message(
                destination=DEST,
                path=BASE,
                interface=SCREENCAST,
                member="OpenPipeWireRemote",
                signature="oa{sv}",
                body=[session_path, {}]
            ))

            if reply.message_type == MessageType.ERROR:
                raise RuntimeError(
                    f"OpenPipeWireRemote failed: {reply.body}"
                )

            fd = reply.unix_fds[reply.body[0]]

            capture = CaptureStream(
                fd,
                node_id,
                width,
                height
            )

            capture.start()

            self.active = True
            self.ready_event.set()

            print("\nARVI LIVE SCREEN CAPTURE ACTIVE")

            while not self.stop_event.is_set():

                if capture.window_invalid:
                    raise RuntimeError(
                        capture.error
                        or "PipeWire stream ended unexpectedly."
                    )

                frame = capture.get_frame()

                if frame is not None:

                    # Copy frame so native capture can reuse its buffer.
                    frame_copy = np.array(
                        frame,
                        copy=True
                    )

                    with self.frame_lock:
                        self.latest_frame = frame_copy
                        self.latest_frame_time = time.monotonic()

                await asyncio.sleep(0.05)

        except Exception as exc:
            self.error = exc
            self.ready_event.set()
            print("Screen capture error:", repr(exc))

        finally:

            print("\nStopping live screen capture...")

            self.active = False

            if capture is not None:
                try:
                    capture.stop()
                    print("PipeWire capture stopped.")
                except Exception as exc:
                    print("Capture cleanup warning:", repr(exc))

            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass

            if session_path is not None:
                try:
                    await bus.call(Message(
                        destination=DEST,
                        path=session_path,
                        interface=SESSION,
                        member="Close"
                    ))
                    print("GNOME screen-sharing session closed.")
                except Exception as exc:
                    print("Portal cleanup warning:", repr(exc))

            bus.disconnect()

    def get_latest_frame(self):

        with self.frame_lock:
            if self.latest_frame is None:
                return None

            if time.monotonic() - self.latest_frame_time > 10:
                return None

            return self.latest_frame.copy()

    def stop(self):

        self.stop_event.set()

        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=15)

        self.active = False
        self.thread = None

        with self.frame_lock:
            self.latest_frame = None
            self.latest_frame_time = 0

        print("Arvi screen sharing stopped.")


def calculate_frame_change(previous, current):
    """Return a lightweight visual-change score between two BGRA frames."""

    if previous is None or current is None:
        return 100.0

    # Sample pixels locally; no image upload or file creation.
    old = previous[::24, ::24, :3].astype(np.int16)
    new = current[::24, ::24, :3].astype(np.int16)

    if old.shape != new.shape:
        return 100.0

    difference = np.abs(old - new)

    # Mean absolute pixel difference.
    return float(np.mean(difference))


# --------------------------------------------------
# GROQ VISION ANALYSIS
# --------------------------------------------------

def analyze_latest_frame(vision):

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing.")

    frame = vision.get_latest_frame()

    if frame is None:
        return (
            "मुझे अभी स्क्रीन की नई तस्वीर नहीं मिल रही है। "
            "कृपया स्क्रीन शेयरिंग चेक कीजिए।"
        )

    client = Groq(api_key=api_key)

    # PipeWire supplies BGRA frames.
    # Convert BGRA to RGB entirely in memory.
    rgb = frame[:, :, [2, 1, 0]]

    image = Image.fromarray(rgb, mode="RGB")

    # Resize large frames to reduce upload size.
    image.thumbnail((1280, 1280))

    buffer = io.BytesIO()

    image.save(
        buffer,
        format="JPEG",
        quality=80
    )

    encoded = base64.b64encode(
        buffer.getvalue()
    ).decode("utf-8")

    image_url = (
        "data:image/jpeg;base64,"
        + encoded
    )

    response = client.chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are Arvi, a helpful Hindi-speaking "
                    "screen assistant. Describe visible screen "
                    "content accurately. Never guess hidden "
                    "information. Keep your response concise "
                    "and conversational."
                )
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "मेरी स्क्रीन पर क्या दिख रहा है? "
                            "इसे सरल और स्वाभाविक हिंदी में समझाओ।"
                        )
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_url
                        }
                    }
                ]
            }
        ],
        temperature=0.3,
        max_completion_tokens=250
    )

    answer = response.choices[0].message.content

    return answer.strip() if answer else (
        "माफ़ कीजिए, मैं स्क्रीन को समझ नहीं पाई।"
    )

def analyze_screen_event(vision):
    """Identify important screen events; ignore routine visual changes."""

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing.")

    frame = vision.get_latest_frame()
    if frame is None:
        return "NO_ALERT"

    rgb = frame[:, :, [2, 1, 0]]
    image = Image.fromarray(rgb, mode="RGB")
    image.thumbnail((1280, 1280))

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=75)

    encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
    image_url = "data:image/jpeg;base64," + encoded

    client = Groq(api_key=api_key)

    response = client.chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are Arvi, a careful Hindi-speaking desktop assistant. "
                    "Inspect the current screen for events that genuinely need "
                    "the user's attention. Report only clearly visible important "
                    "events such as application changes, error dialogs, failed "
                    "operations, security warnings, or permission requests. "
                    "Ignore cursor movement, ordinary typing, scrolling, and "
                    "minor visual changes. Do not read private content aloud. "
                    "Never guess. If there is no clearly important event, reply "
                    "with exactly NO_ALERT. Otherwise give one short natural "
                    "Hindi sentence."
                )
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "क्या इस स्क्रीन पर कोई महत्वपूर्ण घटना दिख रही है?"
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url}
                    }
                ]
            }
        ],
        temperature=0.1,
        max_completion_tokens=100
    )

    answer = response.choices[0].message.content
    return answer.strip() if answer else "NO_ALERT"

