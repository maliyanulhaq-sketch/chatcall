"""ChatCall network client. Same wire format as server_only.py."""
import asyncio
import json
import struct


def pack(head, payload=b""):
    hb = json.dumps(head).encode()
    return struct.pack("!II", len(hb), len(payload)) + hb + payload


async def read_frame(r):
    hl, pl = struct.unpack("!II", await r.readexactly(8))
    head = json.loads(await r.readexactly(hl))
    body = await r.readexactly(pl) if pl else b""
    return head, body


class Server:
    def __init__(self, on_event):
        self.on_event = on_event          # async function(head) for pushed messages
        self.replies = asyncio.Queue()    # answers to register and login
        self.w = None

    async def connect(self, host, port):
        r, self.w = await asyncio.wait_for(asyncio.open_connection(host, port), 10)
        asyncio.get_running_loop().create_task(self._read(r))

    async def _read(self, r):
        try:
            while True:
                head, _ = await read_frame(r)
                if head.get("t") in ("registered", "login"):
                    await self.replies.put(head)
                else:
                    await self.on_event(head)
        except Exception:
            pass
        await self.on_event({"t": "closed"})

    async def send(self, head):
        self.w.write(pack(head))
        await self.w.drain()

    async def register(self, user, pw):
        await self.send({"t": "register", "user": user, "pw": pw})
        h = await asyncio.wait_for(self.replies.get(), 15)
        return h["ok"], h.get("err")

    async def login(self, user, pw):
        await self.send({"t": "login", "user": user, "pw": pw})
        h = await asyncio.wait_for(self.replies.get(), 15)
        return h["ok"], h.get("err"), h.get("contacts", [])

    async def add(self, user):
        await self.send({"t": "add", "user": user})

    async def msg(self, to, text, mid):
        await self.send({"t": "msg", "to": to, "text": text, "id": mid})
