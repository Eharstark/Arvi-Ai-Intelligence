import asyncio
import uuid

from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus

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
            if msg.path in waiters:
                future = waiters.pop(msg.path)
                if not future.done():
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

        request_path = reply.body[0]

        if request_path in responses:
            result = responses.pop(request_path)
        else:
            future = asyncio.get_running_loop().create_future()
            waiters[request_path] = future
            result = await asyncio.wait_for(future, timeout=90)

        code, values = result
        values = {
            key: value.value if isinstance(value, Variant) else value
            for key, value in values.items()
        }

        if code != 0:
            raise RuntimeError(f"{method} cancelled or failed: {code}")

        return values

    session_path = None

    try:
        print("1. Creating GNOME ScreenCast session...")

        token = uuid.uuid4().hex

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

        print("2. Requesting monitor source...")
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

        print("3. Starting monitor sharing...")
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
        print("GNOME approved the sharing session!")
        print("Available streams:", len(streams))

        for node_id, properties in streams:
            print("PipeWire node ID:", node_id)
            print("Stream properties:", properties)

        print("\nPortal selection test completed successfully.")

    except Exception as exc:
        print("\nTest failed:", repr(exc))

    finally:
        if session_path:
            try:
                await bus.call(Message(
                    destination=DEST,
                    path=session_path,
                    interface=SESSION,
                    member="Close"
                ))
                print("Portal session closed.")
            except Exception as exc:
                print("Session cleanup warning:", exc)

        bus.disconnect()


asyncio.run(main())
