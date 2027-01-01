#!/usr/bin/env python3
"""Lightweight reversible TCP-over-HTTP-CONNECT tunnel for mail.hostland.ru."""
import asyncio
import logging
import signal
import sys

PROXY_HOST = "195.239.140.59"
PROXY_PORT = 3128
TARGET_HOST = "mail.hostland.ru"
LISTEN_HOSTS = ("127.0.0.1", "172.17.0.1")
PORTS = (465, 587, 993, 995)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


async def pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    except Exception:
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


async def handle_client(local_reader: asyncio.StreamReader, local_writer: asyncio.StreamWriter, target_port: int) -> None:
    remote_writer = None
    try:
        remote_reader, remote_writer = await asyncio.wait_for(
            asyncio.open_connection(PROXY_HOST, PROXY_PORT), timeout=10
        )
        req = f"CONNECT {TARGET_HOST}:{target_port} HTTP/1.1\r\nHost: {TARGET_HOST}:{target_port}\r\n\r\n"
        remote_writer.write(req.encode())
        await remote_writer.drain()

        header_buf = b""
        while b"\r\n\r\n" not in header_buf:
            chunk = await asyncio.wait_for(remote_reader.read(4096), timeout=10)
            if not chunk:
                raise ConnectionError("Proxy closed connection during CONNECT")
            header_buf += chunk
            if len(header_buf) > 16384:
                raise ConnectionError("Proxy header too large")

        status_line = header_buf.split(b"\r\n", 1)[0].decode(errors="replace")
        if " 200 " not in status_line:
            raise ConnectionError(f"Proxy CONNECT failed: {status_line}")

        extra = header_buf.split(b"\r\n\r\n", 1)[1]
        if extra:
            local_writer.write(extra)
            await local_writer.drain()

        await asyncio.gather(
            pipe(local_reader, remote_writer),
            pipe(remote_reader, local_writer),
        )
    except Exception as exc:
        logging.warning("Tunnel error port %s: %s", target_port, exc)
    finally:
        for w in (local_writer, remote_writer):
            if w is not None:
                try:
                    w.close()
                except Exception:
                    pass


async def main() -> None:
    servers = []
    for port in PORTS:
        for host in LISTEN_HOSTS:
            srv = await asyncio.start_server(
                lambda r, w, p=port: handle_client(r, w, p), host=host, port=port
            )
            servers.append(srv)
            logging.info("Listening on %s:%s -> %s:%s", host, port, TARGET_HOST, port)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    await stop.wait()
    for srv in servers:
        srv.close()
        await srv.wait_closed()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
