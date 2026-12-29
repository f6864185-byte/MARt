# @KiraDevX
# @zox_z7
# @YO4RU

import asyncio
from commands.dispatch import dispatch_command
from connections.keepalive import _keep_alive
from messaging import DecodeWhisperMessage
from packets import AuthClan
from spam_loops import spm_loop
from state import state

_CHAT_OPCODE = b"\x12\x00"
_CHAT_HEADER_SIZE = 5
_MAX_CHAT_FRAME = 2 * 1024 * 1024


def _take_chat_frames(buffer):
    """Extract complete 1200 chat frames from a TCP stream.

    TCP reads are arbitrary chunks: one message can be split between reads,
    or multiple messages can arrive together. Keep the existing 5-byte game
    chat header used by this source and separate the payload before protobuf.
    """
    frames = []
    while True:
        marker = buffer.find(_CHAT_OPCODE)
        if marker < 0:
            # Retain a trailing first opcode byte if it was split across reads.
            keep = 1 if buffer.endswith(b"\x12") else 0
            if keep:
                del buffer[:-1]
            else:
                buffer.clear()
            break
        if marker:
            del buffer[:marker]
        if len(buffer) < _CHAT_HEADER_SIZE:
            break
        payload_size = int.from_bytes(buffer[2:5], "big")
        if payload_size <= 0 or payload_size > _MAX_CHAT_FRAME:
            # Skip one byte and resynchronise instead of killing the socket.
            del buffer[0]
            continue
        frame_size = _CHAT_HEADER_SIZE + payload_size
        if len(buffer) < frame_size:
            break
        frames.append(bytes(buffer[_CHAT_HEADER_SIZE:frame_size]))
        del buffer[:frame_size]
    return frames


async def _dispatch_chat_payload(payload, key, iv, region):
    try:
        response = await DecodeWhisperMessage(payload.hex())
        if not response.HasField("Data"):
            print("[CHAT] Ignored packet without chat Data")
            return
        data = response.Data
        uid = data.uid
        chat_id = data.Chat_ID
        chat_type = data.chat_type
        raw_text = data.msg or ""
        message = raw_text.strip().lower()
        print(
            f"[CHAT] RX uid={uid} chat_id={chat_id} type={chat_type} "
            f"bytes={len(payload)} text={raw_text[:100]!r}"
        )
        try:
            handled = await dispatch_command(
                response, uid, chat_id, chat_type, message, raw_text, key, iv, region
            )
            if handled:
                print(f"[CHAT] Command handled: {message[:60]!r}")
            elif message:
                print(f"[CHAT] No handler matched: {message[:60]!r}")
        except Exception as exc:
            print(
                f"[CHAT] Dispatch failed for {message[:60]!r}: "
                f"{type(exc).__name__}: {exc}"
            )
    except Exception as exc:
        print(f"[CHAT] Protobuf decode failed: {type(exc).__name__}: {exc}")


# @KiraDevX | @zox_z7 | @YO4RU
async def TcPChaT(ip, port, AutHToKen, key, iv, LoGinDaTaUncRypTinG, ready_event, region, reconnect_delay=0.5):
    print(region, 'TCP CHAT')
    while True:
        writer = None
        try:
            reader, writer = await asyncio.open_connection(ip, int(port))
            state.whisper_writer = writer
            writer.write(bytes.fromhex(AutHToKen))
            await writer.drain()
            asyncio.create_task(_keep_alive(writer))
            ready_event.set()
            print(f"[CHAT] Connected to {ip}:{port}; waiting for incoming messages")

            if LoGinDaTaUncRypTinG.Clan_ID:
                clan_id = LoGinDaTaUncRypTinG.Clan_ID
                clan_compiled_data = LoGinDaTaUncRypTinG.Clan_Compiled_Data
                print('\n - TarGeT BoT in CLan ! ')
                print(f' - Clan Uid > {clan_id}')
                print(' - BoT ConnEcTed WiTh CLan ChaT SuccEssFuLy ! ')
                packet = await AuthClan(clan_id, clan_compiled_data, key, iv)
                if state.whisper_writer is writer:
                    writer.write(packet)
                    await writer.drain()

            for uid in state.spam_targets:
                if uid not in state.spm_tasks or state.spm_tasks[uid].done():
                    task = asyncio.create_task(spm_loop(uid, key, iv))
                    state.spm_tasks[uid] = task
                    print(f"Resumed spam for {uid}")

            recv_buffer = bytearray()
            ignored_chunks = 0
            while True:
                chunk = await reader.read(9999)
                if not chunk:
                    print("[CHAT] Server closed the chat stream")
                    break
                recv_buffer.extend(chunk)
                frames = _take_chat_frames(recv_buffer)
                if not frames and not recv_buffer and ignored_chunks < 3:
                    ignored_chunks += 1
                    print(
                        f"[CHAT] Non-chat TCP chunk bytes={len(chunk)} "
                        f"prefix={chunk[:12].hex()}"
                    )
                for payload in frames:
                    await _dispatch_chat_payload(payload, key, iv, region)

        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[CHAT] Connection error {ip}:{port}: {type(exc).__name__}: {exc}")
        finally:
            if state.whisper_writer is writer:
                state.whisper_writer = None
            if writer and not writer.is_closing():
                try:
                    writer.close()
                    await writer.wait_closed()
                except Exception:
                    pass
        await asyncio.sleep(reconnect_delay)

# @KiraDevX | @zox_z7 | @YO4RU
