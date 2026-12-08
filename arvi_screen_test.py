
import asyncio
import uuid
from pathlib import Path
from urllib.parse import urlparse, unquote

from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus

PORTAL = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
SCREENSHOT_IFACE = "org.freedesktop.portal.Screenshot"
REQUEST_IFACE = "org.freedesktop.portal.Request"


async def main():
    bus = await MessageBus().connect()
    pending = {}
    loop = asyncio.get_running_loop()

    def handle_signal(message):
        if (
            message.message_type == MessageType.SIGNAL
            and message.interface == REQUEST_IFACE
            and message.member == "Response"
            and message.path
        ):
            if message.path in pending and not pending[message.path].done():
                pending[message.path].set_result(message.body)

    bus.add_message_handler(handle_signal)

    token = "arvi_" + uuid.uuid4().hex

    print("Requesting screenshot permission from GNOME...")

    reply = await bus.call(Message(
        destination=PORTAL,
        path=PORTAL_PATH,
        interface=SCREENSHOT_IFACE,
        member="Screenshot",
        signature="sa{sv}",
        body=[
            "",
            {
                "interactive": Variant("b", True),
                "handle_token": Variant("s", token),
            },
        ],
    ))

    if reply.message_type == MessageType.ERROR:
        raise RuntimeError(f"{reply.error_name}: {reply.body}")

    handle = reply.body[0]
    future = loop.create_future()
    pending[handle] = future

    print("Waiting for GNOME. Approve the screenshot if prompted.")

    try:
        response = await asyncio.wait_for(future, timeout=120)
    except asyncio.TimeoutError:
        print("Timed out waiting for GNOME.")
        return
    finally:
        pending.pop(handle, None)
        bus.remove_message_handler(handle_signal)

    response_code, results = response

    if response_code != 0:
        print(f"Screenshot cancelled or failed. Code: {response_code}")
        return

    uri_value = results.get("uri")
    uri = uri_value.value if isinstance(uri_value, Variant) else uri_value

    if not uri:
        print("No screenshot URI returned:", results)
        return

    parsed = urlparse(uri)

    if parsed.scheme != "file":
        print("Unexpected screenshot URI:", uri)
        return

    path = Path(unquote(parsed.path))

    if path.is_file():
        print("\nSUCCESS! Screenshot received.")
        print("Path:", path)
        print("Size:", path.stat().st_size, "bytes")
    else:
        print("Screenshot file not found:", path)

    bus.disconnect()


asyncio.run(main())
