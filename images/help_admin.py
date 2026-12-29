# @KiraDevX
# @zox_z7
# @YO4RU

import asyncio
import unicodedata
from design import admin_message, help_messages, welcome_message
from messaging import SEndMsG, SEndPacKeT
from state import state

# @KiraDevX | @zox_z7 | @YO4RU
def _is_emoji_only(message):
    text = str(message or '').strip()
    if not text:
        return False
    if text.upper().startswith('T_40_L_AROUNDGAMECHAT_'):
        return True
    found_emoji = False
    for char in text:
        codepoint = ord(char)
        if char.isspace() or codepoint in (0xFE0E, 0xFE0F, 0x200D, 0x20E3):
            continue
        if 0x1F3FB <= codepoint <= 0x1F3FF or 0xE0020 <= codepoint <= 0xE007F:
            continue
        category = unicodedata.category(char)
        if category in ('So', 'Sk') or 0x1F000 <= codepoint <= 0x1FAFF or 0x2600 <= codepoint <= 0x27BF or 0x2B00 <= codepoint <= 0x2BFF:
            found_emoji = True
            continue
        return False
    return found_emoji


async def handle_welcome(response, uid, chat_id, XX, inPuTMsG, inPuTMsGRaw, key, iv, region):
    # Do not answer empty server notifications. Reply to actual game stickers
    # and Unicode-only emoji messages.
    if not _is_emoji_only(inPuTMsGRaw):
        return False
    uid = response.Data.uid
    chat_id = response.Data.Chat_ID
    message = '[08D9D6]هلا فيك! SK7 BoT حاضر معك. أرسل /help لعرض الأوامر.'
    packet = await SEndMsG(response.Data.chat_type, message, uid, chat_id, key, iv)
    await SEndPacKeT(state.whisper_writer, state.online_writer, 'ChaT', packet)
    return True

# @KiraDevX | @zox_z7 | @YO4RU
async def handle_admin(response, uid, chat_id, XX, inPuTMsG, inPuTMsGRaw, key, iv, region):
    # @KiraDevX | @zox_z7 | @YO4RU
    if inPuTMsG.strip() == "/admin":
        uid = response.Data.uid
        chat_id = response.Data.Chat_ID
        msg = admin_message()
        P = await SEndMsG(response.Data.chat_type, msg, uid, chat_id, key, iv)
        await SEndPacKeT(state.whisper_writer, state.online_writer, 'ChaT', P)
        return True
    return False

# @KiraDevX | @zox_z7 | @YO4RU
def _split_chat_text(message, max_bytes=500, max_chars=480):
    """Split help into pages below the game-chat size limit, keeping each command together."""
    import re

    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", str(message).strip()) if part.strip()]
    # Each help entry is stored as a title paragraph followed by its command
    # paragraph. Keep those two paragraphs together on the same page.
    sections = ["\n\n".join(paragraphs[i:i + 2]) for i in range(0, len(paragraphs), 2)]
    pages = []
    current = []
    current_size = 0
    current_chars = 0

    for paragraph in sections:
        paragraph_size = len(paragraph.encode("utf-8"))
        paragraph_chars = len(paragraph)
        separator_size = 2 if current else 0

        over_limit = (
            current and (
                current_size + separator_size + paragraph_size > max_bytes
                or current_chars + separator_size + paragraph_chars > max_chars
            )
        )
        if over_limit:
            pages.append("\n\n".join(current))
            current = [paragraph]
            current_size = paragraph_size
            current_chars = paragraph_chars
        elif paragraph_size <= max_bytes and paragraph_chars <= max_chars:
            current.append(paragraph)
            current_size += separator_size + paragraph_size
            current_chars += separator_size + paragraph_chars
        else:
            # Defensive fallback if a single paragraph ever exceeds the limit.
            if current:
                pages.append("\n\n".join(current))
                current = []
                current_size = 0
                current_chars = 0
            piece = ""
            for char in paragraph:
                candidate = piece + char
                if (len(candidate.encode("utf-8")) > max_bytes or len(candidate) > max_chars) and piece:
                    pages.append(piece)
                    piece = char
                else:
                    piece = candidate
            if piece:
                current = [piece]
                current_size = len(piece.encode("utf-8"))
                current_chars = len(piece)

    if current:
        pages.append("\n\n".join(current))
    return pages


async def handle_help(response, uid, chat_id, XX, inPuTMsG, inPuTMsGRaw, key, iv, region):
    # @KiraDevX | @zox_z7 | @YO4RU
    help_aliases = {"/help", "@help", "help", "/هيلب", "هيلب"}
    if (inPuTMsG or '').strip().lower() in help_aliases:
        uid = response.Data.uid
        chat_id = response.Data.Chat_ID
        pages = []
        for message in help_messages():
            pages.extend(_split_chat_text(message, max_bytes=500, max_chars=480))

        for index, page in enumerate(pages):
            try:
                packet = await SEndMsG(response.Data.chat_type, page, uid, chat_id, key, iv)
                await SEndPacKeT(state.whisper_writer, state.online_writer, 'ChaT', packet)
            except Exception as exc:
                print(f"Help page {index + 1}/{len(pages)} failed: {type(exc).__name__}: {exc}")
                break
            # Avoid the game chat rate limiter dropping the next page.
            if index + 1 < len(pages):
                await asyncio.sleep(0.8)
        return True
    return False

# @KiraDevX | @zox_z7 | @YO4RU
