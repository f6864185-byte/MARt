import asyncio

from design import get_random_color
from messaging import SEndMsG, SEndPacKeT, safe_send_message
from commands.music import _stop_music
from packets import ExiT
from squad_actions import JoinSq_original
from state import state


async def handle_msg(response, uid, chat_id, XX, inPuTMsG, inPuTMsGRaw, key, iv, region):
    raw = (inPuTMsGRaw or '').strip()
    if raw.lower() != '/msg' and not raw.lower().startswith('/msg '):
        return False

    parts = raw.split(None, 2)
    if len(parts) < 3 or not parts[1].isdigit() or not parts[2].strip():
        await safe_send_message(XX, '[F6416C]Use: /msg <teamcode> <text>', uid, chat_id, key, iv)
        return True

    team_code = parts[1].strip()
    team_text = parts[2].strip()
    if state.music_task is not None and not state.music_task.done():
        await _stop_music(uid, chat_id, XX, key, iv)
    await safe_send_message(XX, '[00B8A9]جارٍ دخول السكواد لإرسال الرسائل في شات الفريق...', uid, chat_id, key, iv)

    async def run_team_messages():
        joined = False
        try:
            if state.team_owner_uid is not None:
                leave_packet = await ExiT(None, key, iv)
                await SEndPacKeT(state.whisper_writer, state.online_writer, 'OnLine', leave_packet)
                state.team_event.clear()
                state.team_owner_uid = None
                state.team_chat_code = None
                state.team_squad_code = None
                state.voice_region_id = None
                await asyncio.sleep(0.4)

            state.team_event.clear()
            join_packet = await JoinSq_original(team_code, key, iv)
            await SEndPacKeT(state.whisper_writer, state.online_writer, 'OnLine', join_packet)

            try:
                await asyncio.wait_for(state.team_event.wait(), timeout=12.0)
            except asyncio.TimeoutError:
                await safe_send_message(XX, '[FF2E63]لم يتم تأكيد دخول السكواد؛ لم تُرسل الرسائل.', uid, chat_id, key, iv)
                return

            owner_id = state.team_owner_uid
            if owner_id is None:
                await safe_send_message(XX, '[FF2E63]تعذر تحديد قناة شات الفريق.', uid, chat_id, key, iv)
                return
            joined = True

            for _ in range(30):
                message = f'[b][c]{get_random_color()}{team_text}'
                packet = await SEndMsG(0, message, int(owner_id), int(owner_id), key, iv)
                await SEndPacKeT(state.whisper_writer, state.online_writer, 'ChaT', packet)
                await asyncio.sleep(0.3)

            await safe_send_message(XX, '[00E5A0]اكتمل إرسال رسائل شات الفريق.', uid, chat_id, key, iv)

        except Exception as exc:
            print(f'MSG squad send error: {type(exc).__name__}: {exc}')
            await safe_send_message(XX, f'[FF2E63]تعذر إرسال رسائل الفريق: {str(exc)[:80]}', uid, chat_id, key, iv)
        finally:
            if (joined or state.team_owner_uid is not None) and state.online_writer is not None:
                try:
                    leave_packet = await ExiT(None, key, iv)
                    await SEndPacKeT(state.whisper_writer, state.online_writer, 'OnLine', leave_packet)
                except Exception as exc:
                    print(f'MSG squad exit error: {exc}')
                state.team_event.clear()
                state.team_owner_uid = None
                state.team_chat_code = None
                state.team_squad_code = None
                state.voice_region_id = None

    asyncio.create_task(run_team_messages())
    return True
