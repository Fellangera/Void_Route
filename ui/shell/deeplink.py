from __future__ import annotations

from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from common.protocols import LINK_SERVER_NAME


class DeepLinkMixin:

    def _listen_for_links(self):
        self._link_server = QLocalServer(self)
        self._link_server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not self._link_server.listen(LINK_SERVER_NAME):
            raise OSError(self._link_server.errorString())
        self._link_server.newConnection.connect(self._on_link_connection)

    def _on_link_connection(self):
        socket = self._link_server.nextPendingConnection()
        socket.disconnected.connect(lambda: self._on_link_received(socket))

    def _on_link_received(self, socket: QLocalSocket):
        link = bytes(socket.readAll()).decode("utf-8").strip()
        socket.deleteLater()
        self.open_link(link)

    def open_link(self, link: str):
        if not any(sub.get("url") == link for sub in self.state.subscriptions):
            self._add_subscription(link)
        self._bring_to_front()
