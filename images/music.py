import asyncio
import time

from messaging import SEndMsG, SEndPacKeT, safe_send_message
from music_player import search_track
from packets import ExiT
from squad_actions import JoinSq_original
from state import state


async def _send_team_message(message, key, iv):
    """Send through the squad channel, never to the DM that issued the command."""
    owner_id = state.team_owner_uid
    if owner_id is None or state.whisper_writer is None:
        return False
    packet = await SEndMsG(0, message, int(owner_id), int(owner_id), key, iv)
    await SEndPacKeT(state.whisper_writer, state.online_writer, 'ChaT', packet)
    return True


async def _leave_squad(key, iv):
    try:
        if state.online_writer is not None:
            packet = await ExiT(None, key, iv)
            await SEndPacKeT(state.whisper_writer, state.online_writer, 'OnLine', packet)
    except Exception as exc:
        print(f'Music leave error: {exc}')

    player = state.music_player
    if player is not None:
        try:
            await player.StopAndWait()
        except Exception as exc:
            print(f'Music voice cleanup error: {exc}')

    state.team_owner_uid = None
    state.team_chat_code = None
    state.team_squad_code = None
    state.voice_region_id = None
    state.team_event.clear()


async def _play_song_session(team_code, query, key, iv, reply_context):
    response, uid, chat_id, chat_type = reply_context
    search_task = None
    player = state.music_player
    state.music_stopping = False
    session_started = time.monotonic()

    try:
        if player is None:
            await safe_send_message(chat_type, '[FF0000]مشغل الموسيقى غير مهيأ، أعد تشغيل البوت.', uid, chat_id, key, iv)
            return

        # Leave an old squad first so that the new command has one unambiguous target.
        if state.team_owner_uid is not None:
            await _leave_squad(key, iv)
            await asyncio.sleep(0.4)

        state.team_event.clear()
        state.team_owner_uid = None
        state.team_chat_code = None
        state.team_squad_code = None
        state.voice_region_id = None

        # Search while the bot is joining, reducing perceived startup latency.
        search_started = time.monotonic()
        search_task = asyncio.create_task(asyncio.to_thread(search_track, query, 1))
        join_packet = await JoinSq_original(team_code, key, iv)
        await SEndPacKeT(state.whisper_writer, state.online_writer, 'OnLine', join_packet)

        try:
            await asyncio.wait_for(state.team_event.wait(), timeout=15.0)
            print(f"[MUSIC] Squad confirmed in {time.monotonic() - session_started:.1f}s")
        except asyncio.TimeoutError:
            if search_task and not search_task.done():
                search_task.cancel()
            await safe_send_message(chat_type, '[FF0000]تعذر تأكيد دخول السكواد. تحقق من Team Code وحاول مجدداً.', uid, chat_id, key, iv)
            await _leave_squad(key, iv)
            return

        try:
            results = await asyncio.wait_for(search_task, timeout=20.0)
            print(f"[MUSIC] Search finished in {time.monotonic() - search_started:.1f}s")
        except asyncio.TimeoutError:
            search_task.cancel()
            await safe_send_message(chat_type, '[FF0000]البحث عن الأغنية استغرق وقتاً طويلاً. حاول باسم أقصر.', uid, chat_id, key, iv)
            await _leave_squad(key, iv)
            return

        if not results:
            await safe_send_message(chat_type, '[FF0000]لم يتم العثور على الأغنية.', uid, chat_id, key, iv)
            await _leave_squad(key, iv)
            return

        item = results[0]
        player.TrAcKtItLe = item.get('title') or query
        player.TrAcKcHaNnEl = item.get('channel') or ''

        duration = int(item.get('duration') or 0)
        duration_text = f'{duration // 60}:{duration % 60:02d}' if duration else 'غير محددة'
        await _send_team_message(
            f'[27EBF5]جارٍ تجهيز الصوت: [FFFFFF]{player.TrAcKtItLe[:55]}\n[27EBF5]المدة: [FFFFFF]{duration_text}',
            key,
            iv,
        )

        print(f"[MUSIC] Preparing audio after {time.monotonic() - session_started:.1f}s total session time")
        await player.PlAy(item['url'])
        playback_task = player.UdPtAsK
        if playback_task is None or playback_task.done():
            await safe_send_message(chat_type, '[FF0000]لم يبدأ بث الصوت. راجع سجل التشغيل ومتطلبات FFmpeg.', uid, chat_id, key, iv)
            await _leave_squad(key, iv)
            return

        print(f"[MUSIC] Playback started after {time.monotonic() - session_started:.1f}s")
        # The UDP sender now transmits the OGG/Opus frames once, then completes.
        await playback_task
        if state.music_stopping:
            return

        await _send_team_message('[27EBF5]انتهت الأغنية بالكامل. سيخرج البوت من السكواد الآن.', key, iv)
        await _leave_squad(key, iv)

    except asyncio.CancelledError:
        # /stop owns the leave sequence. Cancellation must not restart playback.
        raise
    except Exception as exc:
        print(f'Music session error: {type(exc).__name__}: {exc}')
        await safe_send_message(chat_type, f'[FF0000]تعذر تشغيل الموسيقى: {str(exc)[:100]}', uid, chat_id, key, iv)
        await _leave_squad(key, iv)
    finally:
        if search_task and not search_task.done():
            search_task.cancel()
        if state.music_task is asyncio.current_task():
            state.music_task = None


async def _stop_music(uid, chat_id, chat_type, key, iv):
    state.music_stopping = True
    task = state.music_task
    if task and task is not asyncio.current_task() and not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            print(f'Music task stop error: {type(exc).__name__}: {exc}')

    # Send the stop notice into the squad before leaving it.
    await _send_team_message('[FF0000]تم إيقاف الموسيقى. سيخرج البوت من السكواد الآن.', key, iv)
    await _leave_squad(key, iv)
    state.music_task = None

    await safe_send_message(chat_type, '[00E5A0]تم إيقاف الموسيقى والخروج من السكواد.', uid, chat_id, key, iv)
    state.music_stopping = False


async def handle_music(response, uid, chat_id, XX, inPuTMsG, inPuTMsGRaw, key, iv, region):
    command = (inPuTMsGRaw or '').strip()
    command_lower = command.lower()

    if command_lower == '/stop' or command_lower.startswith('/stop '):
        await _stop_music(uid, chat_id, XX, key, iv)
        return True

    if command_lower != '/song' and not command_lower.startswith('/song '):
        return False

    parts = command.split(None, 2)
    if len(parts) < 3 or not parts[1].isdigit() or not parts[2].strip():
        await safe_send_message(
            XX,
            '[F6416C]الاستخدام الصحيح:\n/song (Team Code) (اسم الأغنية)',
            uid,
            chat_id,
            key,
            iv,
        )
        return True

    if state.music_task and not state.music_task.done():
        await _stop_music(uid, chat_id, XX, key, iv)

    team_code, query = parts[1].strip(), parts[2].strip()
    await safe_send_message(XX, '[08D9D6]جارٍ الانضمام للسكواد والبحث عن الأغنية...', uid, chat_id, key, iv)

    task = asyncio.create_task(
        _play_song_session(team_code, query, key, iv, (response, uid, chat_id, XX))
    )
    state.music_task = task
    return True
