import asyncio
import os
import time
import uuid

from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus
from pipewire_capture import CaptureStream

DEST = "org.freedesktop.portal.Desktop"
BASE = "/org/freedesktop/portal/desktop"
SCREENCAST = "org.freedesktop.portal.ScreenCast"
REQUEST = "org.freedesktop.portal.Request"
SESSION = "org.freedesktop.portal.Session"


async def main():
    bus = await MessageBus(negotiate_unix_fd=True).connect()

    responses = {}
    waiters = {}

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
            raise RuntimeError(f"{method}: {reply.body}")

        path = reply.body[0]

        if path in responses:
            result = responses.pop(path)
        else:
            future = asyncio.get_running_loop().create_future()
            waiters[path] = future
            result = await asyncio.wait_for(future, timeout=90)

        code, values = result

        if code != 0:
            raise RuntimeError(f"{method} cancelled or failed: {code}")

        return {
            key: value.value if isinstance(value, Variant) else value
            for key, value in values.items()
        }

    session_path = None
    fd = None
    capture = None

    try:
        token = uuid.uuid4().hex

        print("Creating Arvi screen-sharing session...")

        result = await request(
            "CreateSession",
            "a{sv}",
            [{
                "handle_token": Variant("s", "arvi_" + token),
                "session_handle_token": Variant("s", "arvi_session_" + token)
            }]
        )

        session_path = result["session_handle"]
        print("Session created.")

        print("Requesting monitor permission...")

        await request(
            "SelectSources",
            "oa{sv}",
            [
                session_path,
                {
                    "types": Variant("u", 1),
                    "multiple": Variant("b", False),
                    "handle_token": Variant("s", "arvi_select_" + token)
                }
            ]
        )

        print("Waiting for your GNOME approval...")

        result = await request(
            "Start",
            "osa{sv}",
            [
                session_path,
                "",
                {"handle_token": Variant("s", "arvi_start_" + token)}
            ]
        )

        streams = result.get("streams", [])

        if not streams:
            raise RuntimeError("GNOME returned no PipeWire streams.")

        node_id, properties = streams[0]
        size = properties["size"].value
        width, height = size

        print(f"Monitor approved: {width}x{height}")
        print("PipeWire node:", node_id)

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
            raise RuntimeError(f"OpenPipeWireRemote: {reply.body}")

        fd_index = reply.body[0]
        fd = reply.unix_fds[fd_index]

        print("PipeWire FD acquired:", fd)

        capture = CaptureStream(fd, node_id, width, height)
        capture.start()

        print("\nARVI LIVE MONITOR IS ACTIVE")
        print("No screenshots are saved.")
        print("Press Ctrl+C to stop sharing.\n")

        last_report = 0
        first_frame = False

        while True:
            if capture.window_invalid:
                raise RuntimeError(
                    capture.error or "PipeWire stream ended unexpectedly."
                )

            frame = capture.get_frame()

            if frame is not None:
                if not first_frame:
                    print("First live frame received:", frame.shape)
                    first_frame = True

                if time.monotonic() - last_report >= 5:
                    print(
                        "Live stream OK | Shape:",
                        frame.shape,
                        "| Mean pixel value:",
                        round(float(frame.mean()), 2)
                    )
                    last_report = time.monotonic()

            await asyncio.sleep(0.1)

    except asyncio.CancelledError:
        raise

    except Exception as exc:
        print("\nCapture error:", repr(exc))

    finally:
        print("\nStopping Arvi screen sharing...")

        if capture is not None:
            capture.stop()
            print("Capture stream stopped.")

        if fd is not None:
            os.close(fd)
            print("Original PipeWire FD closed.")

        if session_path is not None:
            try:
                await bus.call(Message(
                    destination=DEST,
                    path=session_path,
                    interface=SESSION,
                    member="Close"
                ))
                print("GNOME portal session closed.")
            except Exception as exc:
                print("Session cleanup warning:", repr(exc))

        bus.disconnect()
        print("Arvi monitor test finished.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nArvi stopped by user.")
