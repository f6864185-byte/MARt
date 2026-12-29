# Squad dance command for OB56.

import asyncio

from messaging import SEndPacKeT, safe_send_message
from packets import ExiT
from packets.emote_packets import BuildSquadEmote
from squad_actions import JoinSq_original
from state import state

# Preset IDs copied from the supplied b trges source (EMOTES_MAP).
EMOTES_MAP = {
    "1": 909000063, "2": 909000068, "3": 909000075, "4": 909000081,
    "5": 909033002, "6": 909033001, "7": 909000098, "8": 909000090,
    "9": 909035007, "10": 909035012, "11": 909037011, "12": 909038010,
    "13": 909039011, "14": 909040010, "15": 909038012, "16": 909042008,
    "17": 909051003, "18": 909055007, "19": 909045001, "20": 909049010,
    "21": 909054004, "22": 909041005, "23": 909000085, "24": 909000012,
    "25": 909000006, "26": 909000011, "27": 909000017, "28": 909000020,
    "29": 909000021, "30": 909000024, "31": 909000027, "32": 909000025,
    "33": 909000048, "34": 909000054, "35": 909042007, "36": 909055004,
}


def _resolve_emote_id(value):
    value = str(value).strip()
    if value in EMOTES_MAP:
        return EMOTES_MAP[value]
    # Direct game IDs are accepted as well, including the user's example
    # 909000001. Short values are treated as preset numbers above.
    if value.isdigit() and 8 <= len(value) <= 12:
        return int(value)
    raise ValueError("رقم الرقصة غير صالح. استخدم رقمًا من 1 إلى 36 أو ID مباشرًا مثل 909000001.")


async def _clear_current_squad(key, iv, force=False):
    if (state.team_owner_uid is not None or force) and state.online_writer is not None:
        leave_packet = await ExiT(None, key, iv)
        await SEndPacKeT(state.whisper_writer, state.online_writer, 'OnLine', leave_packet)
        await asyncio.sleep(0.35)
    state.team_event.clear()
    state.team_owner_uid = None
    state.team_chat_code = None
    state.team_squad_code = None
    state.voice_region_id = None


async def _run_dance(team_code, emote_id, targets, uid, chat_id, chat_type, key, iv, region):
    joined = False
    try:
        if state.online_writer is None:
            raise RuntimeError("اتصال اللعبة غير جاهز.")
        if state.bot_uid is None:
            raise RuntimeError("لم يتم تحديد UID حساب البوت.")

        # Do not interrupt an active music session. Music owns the current squad
        # and voice transport until /stop or the end of the track.
        if state.music_task is not None and not state.music_task.done():
            await safe_send_message(chat_type, '[FF2E63]أوقف الموسيقى أولاً باستخدام /stop قبل تشغيل /dance.', uid, chat_id, key, iv)
            return

        await _clear_current_squad(key, iv)
        join_packet = await JoinSq_original(team_code, key, iv)
        await SEndPacKeT(state.whisper_writer, state.online_writer, 'OnLine', join_packet)

        try:
            await asyncio.wait_for(state.team_event.wait(), timeout=15.0)
        except asyncio.TimeoutError:
            await _clear_current_squad(key, iv, force=True)
            await safe_send_message(chat_type, '[FF2E63]لم يتم تأكيد دخول السكواد. لم تُرسل طلبات الرقص؛ تحقق من Team Code.', uid, chat_id, key, iv)
            return

        if state.team_owner_uid is None:
            await _clear_current_squad(key, iv, force=True)
            await safe_send_message(chat_type, '[FF2E63]وصل رد غير مكتمل من السكواد. لم تُرسل طلبات الرقص.', uid, chat_id, key, iv)
            return
        joined = True

        sent = 0
        failed = []
        for target_uid in targets:
            try:
                packet = await BuildSquadEmote(
                    state.bot_uid, target_uid, emote_id, key, iv, region or state.region or 'ME'
                )
                await SEndPacKeT(state.whisper_writer, state.online_writer, 'OnLine', packet)
                sent += 1
            except Exception as exc:
                failed.append(target_uid)
                print(f'Dance send failed for {target_uid}: {type(exc).__name__}: {exc}')
            await asyncio.sleep(0.15)

        if sent == len(targets):
            await safe_send_message(chat_type, f'[00E676]تم إرسال طلب الرقصة إلى {sent} لاعب/لاعبين. البوت باقٍ داخل السكواد.', uid, chat_id, key, iv)
        else:
            failed_text = ', '.join(str(x) for x in failed)
            await safe_send_message(chat_type, f'[FFB300]أُرسلت {sent} من {len(targets)} طلبات. تعذر إرسال UID: {failed_text}', uid, chat_id, key, iv)

    except asyncio.CancelledError:
        raise
    except Exception as exc:
        print(f'Dance session error: {type(exc).__name__}: {exc}')
        await safe_send_message(chat_type, f'[FF2E63]تعذر تنفيذ /dance: {str(exc)[:100]}', uid, chat_id, key, iv)
        if not joined:
            try:
                await _clear_current_squad(key, iv, force=True)
            except Exception as cleanup_exc:
                print(f'Dance cleanup error: {cleanup_exc}')
    finally:
        if state.dance_task is asyncio.current_task():
            state.dance_task = None


async def handle_dance(response, uid, chat_id, XX, inPuTMsG, inPuTMsGRaw, key, iv, region):
    raw = (inPuTMsGRaw or '').strip()
    if raw.lower() != '/dance' and not raw.lower().startswith('/dance '):
        return False

    parts = raw.split()
    if len(parts) < 4:
        await safe_send_message(
            XX,
            '[F9ED69]الاستخدام: /dance (Team Code) (Dance ID) (UID1) (UID2) [UID3] [UID4]',
            uid, chat_id, key, iv,
        )
        return True

    team_code = parts[1]
    if not team_code.isdigit():
        await safe_send_message(XX, '[FF2E63]Team Code يجب أن يكون أرقامًا فقط.', uid, chat_id, key, iv)
        return True

    try:
        emote_id = _resolve_emote_id(parts[2])
    except ValueError as exc:
        await safe_send_message(XX, f'[FF2E63]{exc}', uid, chat_id, key, iv)
        return True

    raw_targets = parts[3:]
    if not 1 <= len(raw_targets) <= 4 or any(not value.isdigit() for value in raw_targets):
        await safe_send_message(XX, '[FF2E63]أدخل من 1 إلى 4 UID صحيحة. يمكن ترقيص 3 أو 4 لاعبين في طلب واحد.', uid, chat_id, key, iv)
        return True

    targets = list(dict.fromkeys(int(value) for value in raw_targets))
    if not targets or any(value <= 0 for value in targets):
        await safe_send_message(XX, '[FF2E63]UID غير صالح.', uid, chat_id, key, iv)
        return True

    if state.dance_task is not None and not state.dance_task.done():
        await safe_send_message(XX, '[FFB300]هناك طلب رقص قيد التنفيذ بالفعل.', uid, chat_id, key, iv)
        return True

    await safe_send_message(XX, '[08D9D6]جارٍ دخول السكواد وتجهيز طلبات الرقص...', uid, chat_id, key, iv)
    state.dance_task = asyncio.create_task(
        _run_dance(team_code, emote_id, targets, uid, chat_id, XX, key, iv, region)
    )
    return True
