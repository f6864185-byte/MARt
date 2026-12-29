# @KiraDevX
# @zox_z7
# @YO4RU

from packets.packet_framing import GeneRaTePk
from packets.proto_builder import CrEaTe_ProTo

# @KiraDevX | @zox_z7 | @YO4RU
async def Emote_k(TarGeT , idT, K, V,region):
    # @KiraDevX | @zox_z7 | @YO4RU
    fields = {
        1: 21,
        2: {
            1: 804266360,
            2: 909000001,
            5: {
                1: TarGeT,
                3: idT,
            }
        }
    }
    if region.lower() == "ind":
        packet = '0514'
    elif region.lower() == "bd":
        packet = "0519"
    else:
        packet = "0515"
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex() , packet , K , V)

# @KiraDevX | @zox_z7 | @YO4RU

async def BuildSquadEmote(bot_uid, target_uid, emote_id, K, V, region="ME"):
    """Build the same OB56 squad-emote packet used by the b trges source.

    Unlike the legacy Emote_k helper above, the acting bot UID is supplied
    explicitly instead of being hard-coded.
    """
    fields = {
        1: 21,
        2: {
            1: int(bot_uid),
            2: 909000001,
            5: {
                1: int(target_uid),
                3: int(emote_id),
            },
        },
    }
    region_code = (region or "ME").strip().lower()
    if region_code == "ind":
        opcode = "0514"
    elif region_code == "bd":
        opcode = "0519"
    else:
        opcode = "0515"
    proto = await CrEaTe_ProTo(fields)
    return await GeneRaTePk(proto.hex(), opcode, K, V)

