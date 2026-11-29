"""Organize the unified local Sound Library at D:\\Clip\\Edit\\Sound.

1. Preserves raw VoiceFan archive safely under _raw_archive/ without deleting any original bytes.
2. Transcodes legacy MP3-in-WAV (format 0x0055) VoiceFan clips into standard 48 kHz 16-bit PCM WAV
   with clean Romaji + English context filenames sorted into 4 anime sub-contexts.
3. Mirrors all existing workspace audio packs (CC0 SFX, Pixabay UI, ghost-editor foley, Multiply
   Sound tonal WAVs, creator meme pack) into numbered context folders 01..06 using NTFS hardlinks
   on drive D: (zero wasted disk space, 100% native files in Windows Explorer and every NLE).
4. Creates drop-in folders for future BGM tracks (01_Music_BGM/*) so the user can drop new music
   or SFX anytime and run studio_kit/build_sound_index.py to auto-index them.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = str(ROOT / "bin" / "ffmpeg.exe")
SOUND_LIB = pathlib.Path(os.environ.get("AGY_SOUND_LIBRARY_DIR", r"D:\Clip\Edit\Sound"))

# Complete 61-track mapping for Rie Kugimiya VoiceFan (wave00..wave60)
# Format: index -> (subbucket, clean_slug, jp_text, en_meaning, extra_tags)
VOICEFAN_MAP: dict[int, tuple[str, str, str, str, list[str]]] = {
    0: ("04_anime_dialogue_lines", "00_voicefan_intro_greeting_23s", "ボイスファン紹介", "VoiceFan 23s intro greeting", ["intro", "long", "dialogue"]),
    1: ("01_sfx_chimes_alerts", "01_chachaan_reveal_chime", "チャチャーン", "Ta-da / reveal vocal SFX", ["reveal", "chime", "tada", "sfx"]),
    2: ("01_sfx_chimes_alerts", "02_poon_pop_chime", "ポーン", "Pop / ding vocal SFX", ["pop", "ding", "chime", "sfx"]),
    3: ("01_sfx_chimes_alerts", "03_pirorirorin_sparkle_notif", "ピロリロリン", "Sparkle notification vocal SFX", ["notif", "sparkle", "chime", "sfx"]),
    4: ("03_pc_system_voice", "04_windows_startup", "ウィンドウズを起動しました", "Windows has started", ["pc", "system", "startup"]),
    5: ("03_pc_system_voice", "05_windows_shutdown", "ウィンドウズを終了します", "Shutting down Windows", ["pc", "system", "shutdown"]),
    6: ("01_sfx_chimes_alerts", "06_keikoku_warning", "警告します", "Warning!", ["warning", "alert", "danger"]),
    7: ("01_sfx_chimes_alerts", "07_application_error", "アプリケーションエラーです", "Application error", ["error", "fail", "alert"]),
    8: ("01_sfx_chimes_alerts", "08_system_error", "システムエラーです", "System error", ["error", "fail", "alert"]),
    9: ("03_pc_system_voice", "09_select_menu", "メニューを選んでください", "Please select a menu", ["pc", "ui", "menu"]),
    10: ("03_pc_system_voice", "10_executed_confirm", "実行しました", "Executed", ["pc", "ui", "confirm"]),
    11: ("03_pc_system_voice", "11_mediaplayer_open", "メディアプレーヤーを起動しました", "Started Media Player", ["pc", "app"]),
    12: ("03_pc_system_voice", "12_mediaplayer_close", "メディアプレーヤーを終了します", "Closing Media Player", ["pc", "app"]),
    13: ("03_pc_system_voice", "13_soundrecorder_open", "サウンドレコーダーを起動しました", "Started Sound Recorder", ["pc", "app"]),
    14: ("03_pc_system_voice", "14_soundrecorder_close", "サウンドレコーダーを終了します", "Closing Sound Recorder", ["pc", "app"]),
    15: ("03_pc_system_voice", "15_run_application", "アプリケーションを実行します", "Running application", ["pc", "app"]),
    16: ("03_pc_system_voice", "16_mail_arrived", "メールが届いています", "You have mail", ["pc", "mail", "notif"]),
    17: ("03_pc_system_voice", "17_empty_recycle_bin", "ゴミ箱をカラにしました", "Emptied Recycle Bin", ["pc", "trash", "delete"]),
    18: ("03_pc_system_voice", "18_maximize_window", "最大化します", "Maximizing", ["pc", "ui", "zoom"]),
    19: ("03_pc_system_voice", "19_minimize_window", "最小化します", "Minimizing", ["pc", "ui", "zoom"]),
    20: ("03_pc_system_voice", "20_zoom_in", "拡大します", "Zooming in", ["pc", "ui", "zoom"]),
    21: ("03_pc_system_voice", "21_zoom_out", "縮小します", "Zooming out", ["pc", "ui", "zoom"]),
    22: ("01_sfx_chimes_alerts", "22_okay_question", "オーケー？", "Okay?", ["ok", "confirm", "reaction"]),
    23: ("03_pc_system_voice", "23_selection_confirm", "選択項目は以上でよろしいでしょうか？", "Are these selections okay?", ["pc", "confirm"]),
    24: ("01_sfx_chimes_alerts", "24_windows_warning_notice", "ウィンドウズからの警告事項をお伝えします", "Windows warning notice", ["warning", "alert", "pc"]),
    25: ("03_pc_system_voice", "25_scandisk_recommend", "スキャンディスクの実行をオススメします", "Recommend running ScanDisk", ["pc", "retro"]),
    26: ("03_pc_system_voice", "26_internet_connect", "インターネットに接続します", "Connecting to internet", ["pc", "online"]),
    27: ("03_pc_system_voice", "27_internet_disconnect", "インターネットの接続を解除します", "Disconnecting from internet", ["pc", "offline"]),
    28: ("04_anime_dialogue_lines", "28_hayaku_okinasai_wake_up", "早く起きなさ～い！", "Wake up already!", ["wake", "tsundere", "yell"]),
    29: ("04_anime_dialogue_lines", "29_mou_nemui_sleepy", "もう……眠いれす……", "I am so sleepy...", ["sleepy", "tired", "cute"]),
    30: ("02_reactions_short_cute", "30_aseru_na_dont_panic", "焦っちゃダメですよぅ", "Do not panic!", ["panic", "calm", "reaction"]),
    31: ("02_reactions_short_cute", "31_mou_chotto_dake", "もう！ちょっとだけダゾ", "Jeez, just a little bit!", ["tsundere", "reaction"]),
    32: ("04_anime_dialogue_lines", "32_senpai_walk_home", "先輩！いっしょに帰りませんか？", "Senpai, walk home together?", ["senpai", "dialogue"]),
    33: ("04_anime_dialogue_lines", "33_danna_sama", "ダンナさま～！", "Master / Husband!", ["dialogue", "cute"]),
    34: ("04_anime_dialogue_lines", "34_oniichan_daisuki", "お兄ちゃん、だーい好き！", "Onii-chan, love you!", ["oniichan", "cute"]),
    35: ("04_anime_dialogue_lines", "35_oniisama_alone_together", "お兄さまと、ふたりっきりですね", "Just the two of us", ["oniichan", "dialogue"]),
    36: ("04_anime_dialogue_lines", "36_oniichama_hold_arm", "お兄ちゃま、ウデ組んでもいい？", "Can I link arms?", ["oniichan", "dialogue"]),
    37: ("04_anime_dialogue_lines", "37_kataomoi_crush", "あなたに、ずっと片思い中", "Unrequited crush on you", ["romance", "dialogue"]),
    38: ("02_reactions_short_cute", "38_naichauzo_gonna_cry", "う～泣いちゃうゾ～！", "Ugh, I am gonna cry!", ["cry", "fail", "reaction"]),
    39: ("04_anime_dialogue_lines", "39_nekomimi_cat_ears", "ネコ耳、付けたほうがカワイイ？", "Cuter with cat ears?", ["neko", "cute"]),
    40: ("02_reactions_short_cute", "40_hafun_sigh", "はふ～ん", "Hafuun (cute sigh)", ["sigh", "relief", "short"]),
    41: ("02_reactions_short_cute", "41_unyu_confused", "うにゅ？", "Unyu? (confused)", ["confused", "huh", "short"]),
    42: ("02_reactions_short_cute", "42_hoi_pop", "ほい！", "Hoi! (quick hop/pop)", ["pop", "quick", "short"]),
    43: ("02_reactions_short_cute", "43_mufufu_smug_laugh", "ムッフッフ～", "Mufufu (smug giggle)", ["laugh", "smug", "short"]),
    44: ("02_reactions_short_cute", "44_kyunkyun_heart_throb", "キュンキュン", "Kyun-kyun (heart throb)", ["cute", "heart", "short"]),
    45: ("04_anime_dialogue_lines", "45_apple_pie", "アップルパイはいかが？", "How about apple pie?", ["food", "dialogue"]),
    46: ("04_anime_dialogue_lines", "46_ride_a_cow", "牛に乗ったことって、あります？", "Ever ridden a cow?", ["random", "dialogue"]),
    47: ("02_reactions_short_cute", "47_gyu_hug_me", "ギュ～ッってしてね？", "Give me a tight hug?", ["hug", "cute"]),
    48: ("04_anime_dialogue_lines", "48_call_me_oneechan", "たまには、おネエちゃんって呼ばれたいな", "Call me Onee-chan sometimes", ["dialogue", "cute"]),
    49: ("03_pc_system_voice", "49_mail_delivery_cute", "は～い、メール持ってきてあげたよ", "Here, I brought your mail", ["mail", "notif", "cute"]),
    50: ("01_sfx_chimes_alerts", "50_nyanya_virus_alert", "にゃにゃ！これってウィルスぅ～!?", "Nya-nya! Is this a virus?!", ["virus", "panic", "alert", "glitch"]),
    51: ("04_anime_dialogue_lines", "51_eat_plenty", "さぁ、た～んと召し上がれ", "Go ahead and eat plenty", ["food", "dialogue"]),
    52: ("04_anime_dialogue_lines", "52_cute_strawberry", "かわいいイチゴはいかがですか？", "How about cute strawberries?", ["food", "dialogue"]),
    53: ("02_reactions_short_cute", "53_ganbaro_lets_do_our_best", "め～いっぱいガンバロォ！", "Let's try our hardest!", ["hype", "cheer", "reaction"]),
    54: ("02_reactions_short_cute", "54_ijiiji_shy_fidget", "う～イジイジ……", "Ugh, fidgeting shyly...", ["shy", "awkward", "reaction"]),
    55: ("04_anime_dialogue_lines", "55_kawaigatte_ne", "かわいがって、ね？", "Pamper me, okay?", ["cute", "dialogue"]),
    56: ("02_reactions_short_cute", "56_dont_click_weird_place", "もぉ～、ヘンなところクリックしないでよぉ～", "Jeez, do not click weird places!", ["click", "tsundere", "reaction"]),
    57: ("04_anime_dialogue_lines", "57_kiss_feels_good", "キスって気持ちイイ？", "Does kissing feel good?", ["romance", "dialogue"]),
    58: ("04_anime_dialogue_lines", "58_amaechaou_kana", "もっと、甘えちゃおうかな？", "Maybe I should act spoiled more?", ["cute", "dialogue"]),
    59: ("02_reactions_short_cute", "59_ganbacchaimasu_ill_do_my_best", "はい、ガンバっちゃいまーす！", "Yes, I will do my best!", ["cheer", "hype", "reaction"]),
    60: ("03_pc_system_voice", "60_answering_machine_msg", "留守電メッセージ", "Answering machine message (7s)", ["voicemail", "phone", "long"]),
}


def _slugify(name: str) -> str:
    clean = re.sub(r"\s*\(\d+\)\s*$", "", name)
    clean = re.sub(r"^y2mate\.com\s*-\s*", "", clean, flags=re.I)
    clean = re.sub(r"\s*[-_]?\s*sound\s*effect.*$", "", clean, flags=re.I)
    clean = re.sub(r"\s*\(getmp3\.pro\)\s*$", "", clean, flags=re.I)
    clean = re.sub(r"\s*\(320\s*kbps\)\s*$", "", clean, flags=re.I)
    clean = re.sub(r"\s*\(HD\)\s*$", "", clean, flags=re.I)
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", clean).strip("_").lower()
    return clean or "audio"


def _link_or_copy(src: pathlib.Path, dst: pathlib.Path) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        try:
            if os.path.samefile(src, dst):
                return "exists_same"
        except OSError:
            pass
        return "exists_skip"
    try:
        os.link(src, dst)
        return "hardlink"
    except OSError:
        shutil.copy2(src, dst)
        return "copy"


def _classify_meme_file(stem: str) -> str:
    low = stem.lower()
    # 1. Short musical stings -> 01_Music_BGM/meme_short_stings
    if any(k in low for k in (
        "all-my-fellaz", "among_us_trap", "bad-to-the-bone", "candyland-cat",
        "chinese-rap", "deja-vu", "enemy-introduction-one-piece", "gta-san-andreas",
        "epic-sax", "naruto-sad-music", "o-bom-o-mal", "one-piece-ost",
        "outro pumpme", "sigma", "spiderman-meme-song", "spongebob-sad-song",
        "valorant loading screen", "valorant-theme", "music2",
    )):
        return "01_Music_BGM/meme_short_stings"
    # 2. Ambience / beds
    if any(k in low for k in ("angels-singing", "cave1", "dream-sound")):
        return "02_Ambience_RoomTone"
    # 3. Transitions / whoosh / whip / teleport
    if any(k in low for k in ("whoosh", "crack_the_whip", "dragon_ball_z_tele", "flashback-one-piece", "voando-em-velocidade", "throwing-sound")):
        return "03_Transitions_Whoosh_Riser/whoosh_whip"
    if "distortion" in low:
        return "03_Transitions_Whoosh_Riser/glitch_digital"
    # 4. Punch / combat / gaming impacts
    if any(k in low for k in (
        "hitmarker", "punch", "bonk", "nuke-bomb", "don-onepiece", "katon",
        "espada-som", "mongraal-shing", "fall damage", "taco bell",
        "warning siren", "basicbeam_fire", "sonic-spring",
    )):
        return "04_Impacts_Hits_Sub/punch_combat_gaming"
    # 5. UI / Notifications / Clicks / Foley
    if any(k in low for k in ("camera shutter", "minecraft_click", "mario coin", "slot-machine", "buy_1", "water-droplet")):
        return "05_UI_Foley_Tactile/clicks_pops_ticks"
    if any(k in low for k in ("minecraft door", "minecraft eating", "munch-sound", "he walk")):
        return "05_UI_Foley_Tactile/typing_paper_foley"
    if any(k in low for k in ("discord", "iphone", "poco-x3", "samsung", "one_piece_ringtone", "transponder_snail")):
        return "05_UI_Foley_Tactile/notifications_chimes_error"
    # 6. Indonesian creator memes
    if any(k in low for k in (
        "acumalaka", "bernyanyi-bernyayi", "chuaks", "hiyakkk", "kerja-bagus",
        "kobo-chamber", "upin & ipin", "maju3", "warkop", "kentut",
    )):
        return "06_Memes_Comedy_Gaming/indo_memes"
    # 7. Reactions / fail / awkward / comedic punchlines
    if any(k in low for k in (
        "awkward", "aw-hell-nah", "bo-womp", "brain-aneurysm", "bruh", "ceeday-huh",
        "emotional-damage", "exploding-toilet", "fart-with-reverb", "wet_fart",
        "gah dayum", "kids cheering", "laughter-short", "nope (", "oh-shit",
        "ooo maga", "sheesh", "shocked", "snore-mimimi", "spongebob-disappointed",
        "spongebob sad face", "talking-bennnn", "wait-wait-wait", "what-bottom-text",
        "what-the-hell", "what a dog doing", "boy what the hell", "wtf-sound",
        "yessir",
    )) or low == "uh":
        return "06_Memes_Comedy_Gaming/reactions_fail_awkward"
    # 8. Game & pop-culture / anime stingers
    return "06_Memes_Comedy_Gaming/game_popculture_stingers"


def _classify_se_category(cat: str, fname: str) -> str:
    low = f"{cat} {fname}".lower()
    if cat == "ambience":
        return "02_Ambience_RoomTone"
    if cat == "whoosh":
        return "03_Transitions_Whoosh_Riser/whoosh_whip"
    if cat == "riser":
        return "03_Transitions_Whoosh_Riser/riser_swell"
    if cat == "glitch":
        return "03_Transitions_Whoosh_Riser/glitch_digital"
    if cat == "transition":
        if "glitch" in low:
            return "03_Transitions_Whoosh_Riser/glitch_digital"
        return "03_Transitions_Whoosh_Riser/whoosh_whip"
    if cat == "impact":
        return "04_Impacts_Hits_Sub/cinematic_boom_hit"
    if cat in ("click", "pop", "tick"):
        return "05_UI_Foley_Tactile/clicks_pops_ticks"
    if cat in ("typing", "kit"):
        return "05_UI_Foley_Tactile/typing_paper_foley"
    if cat in ("ding", "ui-blip"):
        return "05_UI_Foley_Tactile/notifications_chimes_error"
    return "05_UI_Foley_Tactile/clicks_pops_ticks"


def _classify_ge_file(key: str, role: str, tags: list[str]) -> str:
    low = f"{key} {role} {' '.join(tags)}".lower()
    if "cricket" in low or "ambience" in low or "room" in low:
        return "02_Ambience_RoomTone"
    if role == "riser" or "riser" in low or "swell" in low or "reverse" in low:
        return "03_Transitions_Whoosh_Riser/riser_swell"
    if role == "glitch" or "glitch" in low:
        return "03_Transitions_Whoosh_Riser/glitch_digital"
    if role == "whoosh" or "whoosh" in low or "whip" in low or "zip" in low:
        return "03_Transitions_Whoosh_Riser/whoosh_whip"
    if role == "impact" or "impact" in low or "boom" in low or "gong" in low or "thud" in low:
        return "04_Impacts_Hits_Sub/cinematic_boom_hit"
    if any(k in low for k in ("honk", "horn", "tada", "ooh", "huh", "oof", "wow", "oh-no")):
        return "06_Memes_Comedy_Gaming/reactions_fail_awkward"
    if any(k in low for k in ("paper", "wood", "glass", "metal", "vinyl", "type", "key", "scratch")):
        return "05_UI_Foley_Tactile/typing_paper_foley"
    if any(k in low for k in ("ding", "chime", "bell", "error", "notif")):
        return "05_UI_Foley_Tactile/notifications_chimes_error"
    return "05_UI_Foley_Tactile/clicks_pops_ticks"


def _classify_mu_file(key: str) -> str:
    low = key.lower()
    if "whoosh" in low:
        return "03_Transitions_Whoosh_Riser/whoosh_whip"
    if "riser" in low:
        return "03_Transitions_Whoosh_Riser/riser_swell"
    if "glitch" in low:
        return "03_Transitions_Whoosh_Riser/glitch_digital"
    if "impact" in low:
        return "04_Impacts_Hits_Sub/cinematic_boom_hit"
    if "typing" in low:
        return "05_UI_Foley_Tactile/typing_paper_foley"
    if any(k in low for k in ("click", "pop")):
        return "05_UI_Foley_Tactile/clicks_pops_ticks"
    return "05_UI_Foley_Tactile/notifications_chimes_error"


def organize() -> dict[str, Any]:
    # 1. Create clean drop-in folder skeleton
    skeleton = [
        "01_Music_BGM/cinematic_editorial",
        "01_Music_BGM/gaming_hype_phonk",
        "01_Music_BGM/comedic_chill_lofi",
        "01_Music_BGM/meme_short_stings",
        "02_Ambience_RoomTone",
        "03_Transitions_Whoosh_Riser/whoosh_whip",
        "03_Transitions_Whoosh_Riser/riser_swell",
        "03_Transitions_Whoosh_Riser/glitch_digital",
        "04_Impacts_Hits_Sub/cinematic_boom_hit",
        "04_Impacts_Hits_Sub/punch_combat_gaming",
        "04_Impacts_Hits_Sub/tonal_key_matched/hits_ping_boom",
        "04_Impacts_Hits_Sub/tonal_key_matched/drones_atlantic",
        "05_UI_Foley_Tactile/clicks_pops_ticks",
        "05_UI_Foley_Tactile/typing_paper_foley",
        "05_UI_Foley_Tactile/notifications_chimes_error",
        "06_Memes_Comedy_Gaming/indo_memes",
        "06_Memes_Comedy_Gaming/reactions_fail_awkward",
        "06_Memes_Comedy_Gaming/game_popculture_stingers",
        "07_Anime_Voice_SFX/Rie_Kugimiya_VoiceFan/01_sfx_chimes_alerts",
        "07_Anime_Voice_SFX/Rie_Kugimiya_VoiceFan/02_reactions_short_cute",
        "07_Anime_Voice_SFX/Rie_Kugimiya_VoiceFan/03_pc_system_voice",
        "07_Anime_Voice_SFX/Rie_Kugimiya_VoiceFan/04_anime_dialogue_lines",
        "_raw_archive",
    ]
    for rel in skeleton:
        (SOUND_LIB / rel).mkdir(parents=True, exist_ok=True)

    stats: dict[str, Any] = {
        "voicefan_transcoded": 0,
        "voicefan_skipped": 0,
        "hardlinks_created": 0,
        "copies_created": 0,
        "already_present": 0,
        "by_folder": {},
    }

    # 2. Safely archive raw VoiceFan folder (if still at old path) and locate WAVEDATA
    old_anime_dir = SOUND_LIB / "Anime Sound Pack"
    archived_anime_dir = SOUND_LIB / "_raw_archive" / "Anime Sound Pack"
    if old_anime_dir.exists() and not archived_anime_dir.exists():
        shutil.move(str(old_anime_dir), str(archived_anime_dir))

    vf_wavedata: pathlib.Path | None = None
    if archived_anime_dir.exists():
        for cand in archived_anime_dir.rglob("WAVEDATA"):
            if cand.is_dir():
                vf_wavedata = cand
                break

    # 3. Transcode VoiceFan MP3-in-WAV (format 0x0055) -> clean 48 kHz 16-bit PCM WAV
    voicefan_manifest: list[dict[str, Any]] = []
    if vf_wavedata is not None:
        vf_out_root = SOUND_LIB / "07_Anime_Voice_SFX" / "Rie_Kugimiya_VoiceFan"
        for idx, (subbucket, slug, jp_text, en_meaning, extra_tags) in sorted(VOICEFAN_MAP.items()):
            src_wav = vf_wavedata / f"wave{idx:02d}.wav"
            if not src_wav.exists():
                continue
            dst_wav = vf_out_root / subbucket / f"{slug}.wav"
            if dst_wav.exists() and dst_wav.stat().st_size > 1000:
                stats["voicefan_skipped"] += 1
            else:
                subprocess.run(
                    [
                        FFMPEG, "-y", "-v", "error",
                        "-i", str(src_wav),
                        "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
                        str(dst_wav),
                    ],
                    check=True,
                )
                stats["voicefan_transcoded"] += 1
            voicefan_manifest.append({
                "index": idx,
                "src": src_wav.name,
                "rel_in_pack": f"{subbucket}/{slug}.wav",
                "slug": slug,
                "jp_text": jp_text,
                "en_meaning": en_meaning,
                "tags": extra_tags,
            })
        (vf_out_root / "manifest.json").write_text(
            json.dumps(
                {
                    "actor_jp": "釘宮理恵",
                    "actor_romaji": "Rie Kugimiya",
                    "source": "VoiceFan (PC-98/Windows Japanese Voice Pack, transcoded to 48 kHz 16-bit PCM WAV)",
                    "total_clips": len(voicefan_manifest),
                    "clips": voicefan_manifest,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def _record_link(src: pathlib.Path, target_rel_dir: str, out_name: str) -> None:
        dst = SOUND_LIB / target_rel_dir / out_name
        res = _link_or_copy(src, dst)
        if res == "hardlink":
            stats["hardlinks_created"] += 1
        elif res == "copy":
            stats["copies_created"] += 1
        else:
            stats["already_present"] += 1

    # 4. Link Pack 1: sound-effects CC0 (.ogg)
    se_dir = ROOT / ".agents" / "skills" / "sound-effects" / "sfx"
    if (se_dir / "manifest.json").exists():
        se_man = json.loads((se_dir / "manifest.json").read_text(encoding="utf-8"))
        for entry in se_man.get("bundled", []):
            rel_file = entry.get("file")
            if not rel_file:
                continue
            p = se_dir / rel_file
            if not p.exists():
                continue
            cat = entry.get("category", "misc")
            dest_dir = _classify_se_category(cat, rel_file)
            out_name = f"cc0_{cat}_{_slugify(p.stem)}{p.suffix.lower()}"
            _record_link(p, dest_dir, out_name)

    # 5. Link Pack 2: media-use Pixabay (.mp3)
    mu_dir = ROOT / ".agents" / "skills" / "media-use" / "audio" / "assets" / "sfx"
    if (mu_dir / "manifest.json").exists():
        mu_man = json.loads((mu_dir / "manifest.json").read_text(encoding="utf-8"))
        for key, entry in mu_man.items():
            fname = entry.get("file")
            if not fname:
                continue
            p = mu_dir / fname
            if not p.exists():
                continue
            dest_dir = _classify_mu_file(key)
            out_name = f"px_{_slugify(key)}{p.suffix.lower()}"
            _record_link(p, dest_dir, out_name)

    # 6. Link Pack 3: ghost-editor CC0 WAV foley
    ge_dir = ROOT / ".agents" / "skills" / "ghost-editor" / "library" / "sfx"
    if (ge_dir / "manifest.json").exists():
        ge_man = json.loads((ge_dir / "manifest.json").read_text(encoding="utf-8"))
        for key, entry in ge_man.items():
            fname = entry.get("file")
            if not fname:
                continue
            p = ge_dir / fname
            if not p.exists():
                continue
            dest_dir = _classify_ge_file(key, entry.get("role", "sfx"), entry.get("tags", []))
            out_name = f"foley_{_slugify(key)}{p.suffix.lower()}"
            _record_link(p, dest_dir, out_name)

    # 7. Link Pack 4: Multiply Sound 24 Key-Matched Tonal WAVs (438 MB -> 0 extra bytes via hardlink!)
    tonal_dir = ROOT / "studio_kit" / "sfx" / "tonal_pack"
    if tonal_dir.exists():
        for p in sorted(tonal_dir.rglob("*.wav")):
            rel_low = str(p.relative_to(tonal_dir)).lower()
            is_drone = "atlantic" in rel_low and "ping" not in rel_low
            dest_dir = (
                "04_Impacts_Hits_Sub/tonal_key_matched/drones_atlantic"
                if is_drone
                else "04_Impacts_Hits_Sub/tonal_key_matched/hits_ping_boom"
            )
            _record_link(p, dest_dir, p.name)

    # 8. Link Pack 5: Creator Meme Pack (deduped, skip corrupt/tiny unreadable files)
    meme_dir = ROOT / "studio_kit" / "sfx" / "meme_pack" / "creator_game_memes"
    if meme_dir.exists():
        seen_hashes: set[str] = set()
        used_names: set[str] = set()
        for p in sorted(meme_dir.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in {".mp3", ".wav", ".ogg", ".m4a", ".flac"}:
                continue
            if p.stat().st_size < 1024:
                continue
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            if h in seen_hashes:
                continue
            seen_hashes.add(h)
            dest_dir = _classify_meme_file(p.stem)
            slug = _slugify(p.stem)
            cand_name = f"{slug}{p.suffix.lower()}"
            key_name = f"{dest_dir}/{cand_name}"
            if key_name in used_names:
                cand_name = f"{slug}_{h[:4]}{p.suffix.lower()}"
            used_names.add(f"{dest_dir}/{cand_name}")
            _record_link(p, dest_dir, cand_name)

    # 9. Tally audio files per top-level context folder (excluding _raw_archive)
    audio_exts = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}
    for d in sorted(SOUND_LIB.iterdir()):
        if d.is_dir() and not d.name.startswith("_"):
            cnt = sum(1 for f in d.rglob("*") if f.is_file() and f.suffix.lower() in audio_exts)
            stats["by_folder"][d.name] = cnt

    return stats


if __name__ == "__main__":
    res = organize()
    print(json.dumps(res, indent=2))
