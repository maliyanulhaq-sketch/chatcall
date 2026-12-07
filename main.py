"""ChatCall mobile app (Flet). Text chat with contacts through your ChatCall server."""
import asyncio
import flet as ft
from net import Server

GREEN = "#075e54"
BUBBLE_ME = "#dcf8c6"
BUBBLE_THEM = "#ffffff"


class ChatApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.server = None
        self.me = None
        self.active = None
        self.contacts = {}          # username -> online (bool)
        self.history = {}           # username -> list of (sender, text)
        self.msg_id = 0

        page.title = "ChatCall"
        page.bgcolor = "#e5ddd5"
        page.padding = 0
        page.theme_mode = ft.ThemeMode.LIGHT

        self.server_box = ft.TextField(label="Server (IP:port)", width=320)
        self.user_box = ft.TextField(label="Username", width=320)
        self.pw_box = ft.TextField(label="Password", password=True, can_reveal_password=True, width=320)
        self.error = ft.Text(color="red", width=320)

        self.add_box = ft.TextField(label="Add contact (username)", expand=True)
        self.contact_list = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO, expand=True)
        self.status = ft.Text(color="white", size=12)

        self.title = ft.Text(color="white", size=18, weight=ft.FontWeight.BOLD)
        self.chat = ft.ListView(expand=True, spacing=6, auto_scroll=True, padding=10)
        self.msg_box = ft.TextField(hint_text="Type a message", expand=True,
                                    on_submit=lambda e: page.run_task(self.send_message))

        self.show_login()

    # ---------- screens ----------
    def show_login(self):
        self.page.controls.clear()
        self.page.appbar = None
        self.page.add(ft.Container(
            expand=True, padding=30,
            content=ft.Column(
                [
                    ft.Text("ChatCall", size=28, weight=ft.FontWeight.BOLD, color=GREEN),
                    self.server_box, self.user_box, self.pw_box, self.error,
                    ft.Row([
                        ft.ElevatedButton("Log in", on_click=lambda e: self.page.run_task(self.do_auth, "login")),
                        ft.OutlinedButton("Register", on_click=lambda e: self.page.run_task(self.do_auth, "register")),
                    ]),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=12,
            ),
        ))
        self.page.update()

    def show_contacts(self):
        self.active = None
        self.page.controls.clear()
        self.page.add(ft.Container(
            bgcolor=GREEN, padding=ft.padding.only(left=16, top=40, right=16, bottom=12),
            content=ft.Column([ft.Text("ChatCall", color="white", size=20, weight=ft.FontWeight.BOLD),
                               self.status], spacing=2),
        ))
        self.page.add(ft.Container(
            padding=10,
            content=ft.Row([self.add_box, ft.IconButton(ft.Icons.PERSON_ADD, on_click=lambda e: self.page.run_task(self.add_contact))]),
        ))
        self.page.add(self.contact_list)
        self.refresh_contacts()
        self.page.update()

    def show_chat(self, peer):
        self.active = peer
        self.page.controls.clear()
        self.page.add(ft.Container(
            bgcolor=GREEN, padding=ft.padding.only(left=8, top=40, right=8, bottom=12),
            content=ft.Row([
                ft.IconButton(ft.Icons.ARROW_BACK, icon_color="white", on_click=lambda e: self.show_contacts()),
                self.title,
            ]),
        ))
        self.title.value = peer
        self.page.add(ft.Container(expand=True, content=self.chat))
        self.page.add(ft.Container(
            bgcolor="#f0f0f0", padding=8,
            content=ft.Row([self.msg_box, ft.IconButton(ft.Icons.SEND, icon_color=GREEN,
                                                        on_click=lambda e: self.page.run_task(self.send_message))]),
        ))
        self.render_chat()
        self.page.update()

    # ---------- drawing ----------
    def refresh_contacts(self):
        self.contact_list.controls = []
        for name in sorted(self.contacts):
            online = self.contacts[name]
            self.contact_list.controls.append(ft.ListTile(
                leading=ft.CircleAvatar(content=ft.Text(name[:1].upper()), bgcolor="#b2dfdb"),
                title=ft.Text(name),
                subtitle=ft.Text("online" if online else "offline", size=12),
                on_click=lambda e, n=name: self.show_chat(n),
            ))
        if not self.contacts:
            self.contact_list.controls.append(ft.Text("No contacts yet. Add someone above.", color="#777"))
        self.status.value = f"Logged in as {self.me}" if self.me else ""
        self.page.update()

    def render_chat(self):
        self.chat.controls = []
        for sender, text in self.history.get(self.active, []):
            mine = sender == self.me
            self.chat.controls.append(ft.Row(
                [ft.Container(
                    bgcolor=BUBBLE_ME if mine else BUBBLE_THEM, padding=10, border_radius=10,
                    content=ft.Text(text, selectable=True),
                    width=min(280, self.page.width * 0.75) if self.page.width else 260,
                )],
                alignment=ft.MainAxisAlignment.END if mine else ft.MainAxisAlignment.START,
            ))
        self.page.update()

    # ---------- actions ----------
    async def connect(self):
        if self.server and self.server.w:
            return True
        try:
            host, port = self.server_box.value.strip().rsplit(":", 1)
            self.server = Server(self.on_event)
            await self.server.connect(host.strip(), int(port))
            return True
        except Exception as ex:
            self.error.value = f"Cannot reach the server: {ex}"
            self.page.update()
            return False

    async def do_auth(self, kind):
        self.error.value = ""
        user = self.user_box.value.strip().lower()
        pw = self.pw_box.value
        if not user or not pw:
            self.error.value = "Enter a username and password."
            self.page.update()
            return
        if not await self.connect():
            return
        try:
            if kind == "register":
                ok, err = await self.server.register(user, pw)
                self.error.value = "Account created. Now press Log in." if ok else err
                self.page.update()
                return
            ok, err, contacts = await self.server.login(user, pw)
        except Exception as ex:
            self.error.value = f"Server did not answer: {ex}"
            self.page.update()
            return
        if not ok:
            self.error.value = err
            self.page.update()
            return
        self.me = user
        self.contacts = {c["name"]: c["online"] for c in contacts}
        self.show_contacts()

    async def add_contact(self):
        user = self.add_box.value.strip().lower()
        if not user or not self.server:
            return
        self.add_box.value = ""
        await self.server.add(user)
        self.page.update()

    async def send_message(self):
        text = self.msg_box.value.strip()
        if not text or not self.active or not self.server:
            return
        self.msg_box.value = ""
        self.msg_id += 1
        self.history.setdefault(self.active, []).append((self.me, text))
        self.render_chat()
        await self.server.msg(self.active, text, f"m{self.msg_id}")
        self.page.update()

    # ---------- events from the server ----------
    async def on_event(self, h):
        t = h.get("t")
        if t == "msg":
            peer = h.get("from", "")
            self.history.setdefault(peer, []).append((peer, h.get("text", "")))
            if self.active == peer:
                self.render_chat()
            else:
                self.status.value = f"New message from {peer}"
                self.page.update()
        elif t == "presence":
            if h.get("user") in self.contacts:
                self.contacts[h["user"]] = h.get("online", False)
                self.refresh_contacts()
        elif t == "added":
            if h.get("ok"):
                self.contacts[h["user"]] = h.get("online", False)
                self.refresh_contacts()
            else:
                self.status.value = h.get("err", "Could not add that user.")
                self.page.update()
        elif t == "closed":
            self.status.value = "Disconnected from the server."
            self.page.update()


def main(page: ft.Page):
    ChatApp(page)


if __name__ == "__main__":
    ft.app(target=main)
