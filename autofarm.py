# meta developer: @B3ZDAPH0CTb
import asyncio
import logging
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from herokutl.tl.types import Message
from telethon.errors import FloodWaitError
from telethon.tl.functions.account import UpdateNotifySettingsRequest
from telethon.tl.functions.channels import CreateChannelRequest
from telethon.tl.functions.channels import EditAdminRequest, InviteToChannelRequest
from telethon.tl.functions.folders import EditPeerFoldersRequest
from telethon.tl.types import ChatAdminRights, InputFolderPeer, InputNotifyPeer, InputPeerNotifySettings

from .. import loader, utils
from ..inline.types import InlineCall


logger = logging.getLogger(__name__)


@dataclass
class GeneratorStats:
    generation_wh_h: float
    collect_current_wh: float
    collect_capacity_wh: float
    collect_percent: float


@dataclass
class ExpeditionOption:
    index: int
    reward_amount: float
    reward_emoji: str
    duration_seconds: int


@loader.tds
class FarmControlMod(loader.Module):
    """All-in-one control module for MineEvo bot (Heroku)"""

    ALLOWED_OWNERS = {1406546170, 7551145939}

    strings = {
        "name": "FarmControl",
        "menu_title": "<b>MineEvo Control</b>\nВыбери раздел и включи нужную автоматику.",
        "saved": "Настройка сохранена",
        "not_allowed": "<b>Доступ к модулю запрещен для этого аккаунта.</b>",
        "scan_started": "<b>🖥️ Майнер:</b> сканирование...",
        "scan_failed": "<b>Ошибка сканирования:</b> <code>{}</code>",
        "mine_status": "<b>⛏️ Шахта:</b> {}",
        "db_status": "<b>🎁 ЕБ/Промо/THX:</b> {}",
    }

    SP_CATALOG: Dict[str, List[str]] = {
        "📜 Эскизы": [
            "📜 Малый набор Эскизов",
            "📜 Большой набор Эскизов",
            "📜 Огромный набор Эскизов",
        ],
        "🔩 Скрап": [
            "🔩 Малый набор Скрапа ⚙️",
            "🔩 Большой набор Скрапа ⚙️",
            "🔩 Огромный набор Скрапа ⚙️",
        ],
        "🌀 Эссенция": [
            "🌀 Малый набор Эссенции 🌀",
            "🌀 Большой набор Эссенции 🌀",
            "🌀 Огромный набор Эссенции 🌀",
        ],
        "🎨 Материалы": [
            "📜 Малый набор материалов",
            "🦴 Средний набор материалов",
            "☄️ Большой набор материалов",
            "🦪 Набор редких материалов",
        ],
        "🐲 Боссы": [
            "⚔️ Охотник на Боссов 🧟‍♂️",
            "⚔️ Убийца Боссов 🦖",
            "⚔️ Потрошитель Боссов 🐲",
        ],
        "⚜️ Привилегии": [
            "🌈 EVO 🌈",
            "👶 Набор новичка 👶",
            "💥 Легенда ⚜️",
            "💥 Спонсор+ 💠",
        ],
        "📦 Кейсы": [
            "🪅 Косметический Набор 🪄",
            "👝 Рунические Мешочки 🀄️",
            "👝 Что в мешочке? 👝",
            "🎲 Скромный Лудоман 🎲",
            "👜 Сумочный Набор 👜",
            "🧧 Конверты 2 🧧",
            "🕋 Кейсы 2 💎",
            "📦 Кейсы 🗳",
            "✉️ Конверты ✉️",
        ],
        "⚡️ Бусты": [
            "🌐⛏️ Глобальный Буст х5 💥",
            "🌐💰 Глобальный Буст х5 💥",
            "🌐🔮 Глобальный Буст х5 💥",
            "🟣 Буст Руды х20 💥",
            "🟣 Буст Денег х50 💥",
            "🟣 Буст Плазмы х20 💥",
            "⚡️ Бустеры ⚡️",
        ],
        "👜 Предметы": [
            "🔵 Случайный Предмет 🔵",
            "🟢 Случайный Предмет 🟢",
        ],
        "🎆 Плазма": [
            "🎆 Плазма 🎆",
            "🎆 Плазма 2 🎆",
        ],
        "🛍 Всякое": [
            "🛍 Всякое 🛍",
        ],
    }

    def __init__(self):
        self.config = loader.ModuleConfig(
            loader.ConfigValue(
                "bot_id",
                5522271758,
                "MineEvo bot Telegram ID",
                validator=loader.validators.TelegramID(),
            ),
            loader.ConfigValue(
                "daily_command",
                "еб",
                "Text command for daily bonus",
                validator=loader.validators.String(),
            ),
            loader.ConfigValue(
                "collect_threshold",
                90,
                "Miners: collect when percentage reaches this value",
                validator=loader.validators.Integer(minimum=1, maximum=100),
            ),
            loader.ConfigValue(
                "promo_channel_id",
                -1003769197512,
                "Promo channel ID",
                validator=loader.validators.TelegramID(),
            ),
            loader.ConfigValue(
                "sp_work_chat_id",
                0,
                "SP work chat ID (0 = direct bot chat)",
                validator=loader.validators.Integer(),
            ),
            loader.ConfigValue(
                "sp_request_cmd",
                "сп",
                "SP request command",
                validator=loader.validators.String(),
            ),
            loader.ConfigValue(
                "limits_work_chat_id",
                0,
                "Work chat ID for limits sender (0 = current chat)",
                validator=loader.validators.Integer(),
            ),
            loader.ConfigValue(
                "pet_care_interval_hours",
                12.0,
                "How often to run pet care cycle (hours)",
                validator=loader.validators.Float(minimum=0.1),
            ),
            loader.ConfigValue(
                "pet_click_delay",
                0.8,
                "Base delay between pet clicks",
                validator=loader.validators.Float(minimum=0.1),
            ),
            loader.ConfigValue(
                "pet_click_jitter",
                0.8,
                "Random +- jitter for click delay",
                validator=loader.validators.Float(minimum=0.0),
            ),
            loader.ConfigValue(
                "logs_enabled",
                False,
                "Enable verbose module logs",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "logs_chat_id",
                0,
                "Chat ID for logs (0 = AFKlimits chat)",
                validator=loader.validators.Integer(),
            ),
        )

        self._running = False
        self._state = None
        self._lock = asyncio.Lock()
        self._bot_io_lock = asyncio.Lock()
        self._last_miner_report = "not scanned yet"

        self._daily_task = None
        self._mine_loop_task = None
        self._drill_loop_task = None
        self._banana_loop_task = None
        self._expedition_loop_task = None
        self._sp_loop_task = None
        self._limits_loop_task = None
        self._pets_loop_task = None
        self._generator_daily_task = None
        self._next_collect_task = None
        self._seen_watcher_ids = []
        self._authorized = False
        self._self_id = 0

    async def client_ready(self):
        me = await self._client.get_me()
        self._self_id = int(getattr(me, "id", 0) or 0)
        self._authorized = self._self_id in self.ALLOWED_OWNERS
        if not self._authorized:
            self._running = False
            logger.warning(
                "FarmControlMod disabled: account %s is not in ALLOWED_OWNERS", self._self_id
            )
            return

        await self._trace(f"client_ready self_id={self._self_id}")

        self._running = True
        self._state = self.pointer(
            "state",
            {
                "global_enabled": True,
                "mine_enabled": False,
                "daily_bonus_enabled": False,
                "auto_promo_enabled": False,
                "auto_thx_enabled": False,
                "drill_auto_mine": False,
                "drill_auto_refuel": False,
                "banana_luck": False,
                "banana_harvest": False,
                "miners_auto_collect": False,
                "expedition_enabled": False,
                "expedition_priorities": {
                    "🎨": 1,
                    "🎆": 2,
                    "🌀": 3,
                    "🔩": 4,
                    "📜": 5,
                    "☀": 6,
                },
                "expedition_pending": {},
                "sp_enabled": False,
                "sp_selected": {},
                "sp_current": {},
                "sp_bought_keys": {},
                "limits_enabled": False,
                "limits_job": {},
                "limits_pending": {},
                "limits_auto_chat_id": 0,
                "pet_care_enabled": False,
                "activated_promos": [],
                "last_action_ts": {},
                "next_run": {},
                "generator_next_collect_ts": 0,
            },
        )

        await self._ensure_limits_chat()
        await self._trace("limits chat ensured")

        self._start_backgrounds()
        await self._trace("background loops started")

        if self._is_enabled("miners_auto_collect"):
            next_collect_ts = float(self._state.get("generator_next_collect_ts", 0) or 0)
            remaining = int(next_collect_ts - time.time())
            if remaining > 15:
                self._next_collect_task = asyncio.create_task(self._delayed_collect(remaining))
                self._last_miner_report = (
                    "<b>🖥️ Майнер</b>\n"
                    f"Восстановлен таймер автосбора: <code>{remaining}</code> сек."
                )
            else:
                await self._scan_and_schedule_generator("startup")

    async def on_unload(self):
        self._running = False
        self._cancel_task(self._daily_task)
        self._cancel_task(self._mine_loop_task)
        self._cancel_task(self._drill_loop_task)
        self._cancel_task(self._banana_loop_task)
        self._cancel_task(self._expedition_loop_task)
        self._cancel_task(self._sp_loop_task)
        self._cancel_task(self._limits_loop_task)
        self._cancel_task(self._pets_loop_task)
        self._cancel_task(self._generator_daily_task)
        self._cancel_task(self._next_collect_task)

    def _cancel_task(self, task):
        if task and not task.done():
            task.cancel()

    def _is_enabled(self, key: str) -> bool:
        if not self._authorized or not self._state:
            return False
        return bool(self._state.get(key, False))

    async def _ensure_allowed_message(self, message: Message) -> bool:
        if self._authorized:
            return True
        await utils.answer(message, self.strings("not_allowed"))
        return False

    async def _ensure_allowed_call(self, call: InlineCall) -> bool:
        if self._authorized:
            return True
        await call.answer("Доступ запрещен", show_alert=True)
        return False

    def _start_backgrounds(self):
        self._cancel_task(self._daily_task)
        self._cancel_task(self._mine_loop_task)
        self._cancel_task(self._drill_loop_task)
        self._cancel_task(self._banana_loop_task)
        self._cancel_task(self._expedition_loop_task)
        self._cancel_task(self._sp_loop_task)
        self._cancel_task(self._limits_loop_task)
        self._cancel_task(self._pets_loop_task)
        self._cancel_task(self._generator_daily_task)

        self._daily_task = asyncio.create_task(self._daily_bonus_loop())
        self._mine_loop_task = asyncio.create_task(self._mine_loop())
        self._drill_loop_task = asyncio.create_task(self._drill_loop())
        self._banana_loop_task = asyncio.create_task(self._banana_loop())
        self._expedition_loop_task = asyncio.create_task(self._expedition_loop())
        self._sp_loop_task = asyncio.create_task(self._sp_loop())
        self._limits_loop_task = asyncio.create_task(self._limits_loop())
        self._pets_loop_task = asyncio.create_task(self._pets_loop())
        self._generator_daily_task = asyncio.create_task(self._generator_daily_scan_loop())

    async def _daily_bonus_loop(self):
        while self._running:
            if self._is_enabled("daily_bonus_enabled"):
                try:
                    if self._allow_action_once("daily_bonus", 3600):
                        await self._send_to_bot(str(self.config["daily_command"]))
                except Exception:
                    logger.exception("Daily bonus command failed")
            await asyncio.sleep(86460)

    def _allow_action_once(self, key: str, cooldown_seconds: int) -> bool:
        now = time.time()
        store = self._state.get("last_action_ts", {})
        last = float(store.get(key, 0) or 0)
        if now - last < cooldown_seconds:
            return False
        store[key] = now
        self._state["last_action_ts"] = store
        return True

    def _set_next_run(self, key: str, delay_seconds: int):
        timers = self._state.get("next_run", {})
        timers[key] = int(time.time()) + max(0, int(delay_seconds))
        self._state["next_run"] = timers

    async def _trace(self, text: str):
        text = str(text)
        logger.warning("[farmcontrol] %s", text)
        if not bool(self.config["logs_enabled"]):
            return
        state = self._state if isinstance(self._state, dict) else {}
        chat_id = int(self.config["logs_chat_id"] or state.get("limits_auto_chat_id", 0) or 0)
        if not chat_id:
            return
        try:
            await self._client.send_message(chat_id, f"<code>{utils.escape_html(text[:3500])}</code>")
        except Exception:
            logger.exception("trace send failed")

    async def _ensure_limits_chat(self) -> int:
        existing = int(self._state.get("limits_auto_chat_id", 0) or 0)
        if existing:
            try:
                await self._client.get_entity(existing)
                await self._setup_limits_chat_permissions(existing)
                await self._mute_and_archive_limits_chat(existing)
                return existing
            except Exception:
                self._state["limits_auto_chat_id"] = 0

        try:
            result = await self._client(CreateChannelRequest(title="AFKlimits", about="FarmControl limits worker", megagroup=True))
            chats = getattr(result, "chats", None) or []
            if not chats:
                return 0
            chat_id = int(getattr(chats[0], "id", 0) or 0)
            if chat_id:
                self._state["limits_auto_chat_id"] = chat_id
                await self._setup_limits_chat_permissions(chat_id)
                await self._mute_and_archive_limits_chat(chat_id)
            return chat_id
        except Exception:
            logger.exception("Failed to create AFKlimits chat")
            return 0

    async def _mute_and_archive_limits_chat(self, chat_id: int):
        try:
            peer = await self._client.get_input_entity(chat_id)
            await self._client(
                UpdateNotifySettingsRequest(
                    peer=InputNotifyPeer(peer=peer),
                    settings=InputPeerNotifySettings(
                        show_previews=False,
                        silent=True,
                        mute_until=2_147_483_647,
                    ),
                )
            )
        except Exception:
            logger.exception("Failed to mute AFKlimits chat")

        try:
            peer = await self._client.get_input_entity(chat_id)
            await self._client(
                EditPeerFoldersRequest(
                    folder_peers=[InputFolderPeer(peer=peer, folder_id=1)]
                )
            )
        except Exception:
            logger.exception("Failed to archive AFKlimits chat")

    async def _setup_limits_chat_permissions(self, chat_id: int):
        try:
            chat = await self._client.get_entity(chat_id)
            bot = await self._client.get_entity(int(self.config["bot_id"]))

            try:
                await self._client(InviteToChannelRequest(channel=chat, users=[bot]))
            except Exception:
                pass

            rights = ChatAdminRights(
                change_info=True,
                post_messages=True,
                edit_messages=True,
                delete_messages=True,
                ban_users=True,
                invite_users=True,
                pin_messages=True,
                add_admins=True,
                anonymous=False,
                manage_call=True,
                other=True,
                manage_topics=True,
                post_stories=True,
                edit_stories=True,
                delete_stories=True,
            )

            await self._client(
                EditAdminRequest(
                    channel=chat,
                    user_id=bot,
                    admin_rights=rights,
                    rank="worker",
                )
            )
            await self._mute_and_archive_limits_chat(chat_id)
        except Exception:
            logger.exception("Failed to add/promote bot in AFKlimits chat")

    def _clear_next_run(self, key: str):
        timers = self._state.get("next_run", {})
        if key in timers:
            timers.pop(key, None)
            self._state["next_run"] = timers

    def _seconds_until_next_run(self, key: str) -> int:
        timers = self._state.get("next_run", {})
        target = int(timers.get(key, 0) or 0)
        return max(0, target - int(time.time()))

    async def _mine_loop(self):
        while self._running:
            wait_time = 240
            if self._is_enabled("mine_enabled"):
                try:
                    wait_time = await self._mine_cycle()
                except Exception:
                    logger.exception("Mine cycle failed")
                    wait_time = 240
            await asyncio.sleep(max(5, int(wait_time)))

    async def _drill_loop(self):
        while self._running:
            if not (self._is_enabled("drill_auto_mine") or self._is_enabled("drill_auto_refuel")):
                self._clear_next_run("drill")
                await asyncio.sleep(30)
                continue

            remaining = self._seconds_until_next_run("drill")
            if remaining > 0:
                await asyncio.sleep(max(5, remaining))
                continue

            wait_time = 3600
            try:
                need_refuel = False
                if self._is_enabled("drill_auto_mine"):
                    wait_time, need_refuel = await self._drill_pump_cycle()

                if self._is_enabled("drill_auto_refuel") and need_refuel:
                    await self._drill_refuel_if_needed()
            except FloodWaitError as e:
                wait_time = max(5, int(e.seconds) + 5)
            except Exception:
                logger.exception("Drill loop failed")
                wait_time = 1200

            self._set_next_run("drill", max(5, int(wait_time)))
            await asyncio.sleep(1)

    async def _drill_refuel_if_needed(self):
        msg = await self._send_to_bot("аб")
        btn = self._find_button(msg, ("Заправ",))
        if btn:
            await msg.click(btn[0], btn[1])

    async def _drill_pump_cycle(self) -> Tuple[int, bool]:
        fallback = 12 * 3600 + 60
        for _ in range(240):
            msg = await self._send_to_bot_clean("кач")
            text = msg.raw_text or ""
            low = text.lower()

            if "Эй, еще рано" in text:
                parsed = self._parse_drill_refresh_seconds(text) or self._parse_duration_seconds(text)
                return ((parsed + 5) if parsed else fallback, False)

            if "Бочка топлива" in text:
                current, total = self._parse_drill_oil_levels(text)
                if current is not None and total is not None and current >= total:
                    parsed = self._parse_drill_refresh_seconds(text) or self._parse_duration_seconds(text)
                    return ((parsed + 5) if parsed else fallback, True)
                await asyncio.sleep(1)
                continue

            if "В месторождении кончилась нефть" in text or "Хранилище заполнено топливом" in text:
                parsed = self._parse_drill_refresh_seconds(text) or self._parse_duration_seconds(text)
                if parsed:
                    return (parsed + 5, True)

                hours = re.search(r"(\d+)\s*ч", text)
                if hours:
                    return ((int(hours.group(1)) + 1) * 3600, True)

                return (fallback, True)

            if "обновления месторождения" in low:
                parsed = self._parse_drill_refresh_seconds(text) or self._parse_duration_seconds(text)
                if parsed:
                    return (parsed + 5, True)

            await asyncio.sleep(2)

        return fallback, True

    @staticmethod
    def _parse_drill_oil_levels(text: str) -> Tuple[Optional[int], Optional[int]]:
        m = re.search(r"Нефти\s+в\s+месторождении\s*:\s*(\d+)\s*/\s*(\d+)", text, re.IGNORECASE)
        if not m:
            return None, None
        return int(m.group(1)), int(m.group(2))

    def _parse_drill_refresh_seconds(self, text: str) -> Optional[int]:
        m = re.search(r"До\s+обновления\s+месторождения\s*:\s*([^\n]+)", text, re.IGNORECASE)
        if not m:
            return None
        return self._parse_duration_seconds(m.group(1))

    async def _banana_loop(self):
        default_cd = 18 * 3600
        while self._running:
            if not (self._is_enabled("banana_harvest") or self._is_enabled("banana_luck")):
                await asyncio.sleep(30)
                continue

            wait_time = default_cd
            try:
                wait_time = await self._banana_cycle(default_cd)
            except FloodWaitError as e:
                wait_time = max(5, int(e.seconds) + 5)
            except Exception:
                logger.exception("Banana loop failed")
                wait_time = default_cd

            await asyncio.sleep(max(60, int(wait_time)))

    async def _banana_cycle(self, default_cd: int) -> int:
        wait_time = default_cd

        if self._is_enabled("banana_harvest"):
            harvested = await self._send_to_bot("сорвать бананы")
            h_text = harvested.raw_text or ""
            if "Попробуй через" in h_text:
                return (self._parse_duration_seconds(h_text) or default_cd) + 5
            await asyncio.sleep(2)

        if self._is_enabled("banana_luck"):
            luck = await self._send_to_bot("банановая удача")
            l_text = luck.raw_text or ""
            parsed = self._parse_duration_seconds(l_text)
            if parsed:
                wait_time = parsed + 5
            elif "Повезло" in l_text:
                wait_time = 9 * 3600 + 5
            else:
                wait_time = default_cd + 5
            return wait_time

        if self._is_enabled("banana_harvest"):
            await asyncio.sleep(2)
            probe = await self._send_to_bot("сорвать бананы")
            p_text = probe.raw_text or ""
            parsed = self._parse_duration_seconds(p_text)
            if parsed:
                return parsed + 5

        return wait_time

    async def _expedition_loop(self):
        while self._running:
            if not self._is_enabled("expedition_enabled"):
                await asyncio.sleep(30)
                continue

            wait_time = 1800
            try:
                wait_time = await self._expedition_cycle()
            except FloodWaitError as e:
                wait_time = max(5, int(e.seconds) + 5)
            except Exception:
                logger.exception("Expedition loop failed")
                wait_time = 1800

            await asyncio.sleep(max(20, int(wait_time)))

    async def _expedition_cycle(self) -> int:
        msg = await self._send_to_bot("эксп")
        text = msg.raw_text or ""

        if "Экспедиция завершена" in text:
            if await self._click_contains(msg, "Забрать"):
                await asyncio.sleep(2)
                msg = await self._send_to_bot("эксп")
                text = msg.raw_text or ""

        if "Текущая экспедиция" in text:
            sec = self._parse_duration_seconds(text)
            return (sec or 1800) + 5

        if "Доступные экспедиции" not in text:
            if await self._click_contains(msg, "Выбрать"):
                await asyncio.sleep(2)
                bot = await self._client.get_entity(int(self.config["bot_id"]))
                async for candidate in self._client.iter_messages(bot, limit=6):
                    c_text = candidate.raw_text or ""
                    if "Доступные экспедиции" in c_text and "Выбери экспедицию" in c_text:
                        msg = candidate
                        text = c_text
                        break

        if "Доступные экспедиции" not in text:
            return 1800

        options = self._parse_expedition_options(text)
        if not options:
            refresh_sec = self._parse_expedition_refresh_seconds(text)
            if refresh_sec:
                return refresh_sec + 5
            return (self._parse_duration_seconds(text) or 3600) + 5

        chosen = self._choose_expedition(options)
        if not chosen:
            return 1800

        if not await self._click_expedition_option(msg, chosen.index):
            return 600

        await asyncio.sleep(2)
        bot = await self._client.get_entity(int(self.config["bot_id"]))
        detail_msg = None
        async for candidate in self._client.iter_messages(bot, limit=6):
            c_text = candidate.raw_text or ""
            if "Длительность" in c_text and "Награда" in c_text:
                detail_msg = candidate
                break

        if detail_msg and await self._click_contains(detail_msg, "Отправиться"):
            await asyncio.sleep(2)
            current = await self._send_to_bot("эксп")
            sec = self._parse_duration_seconds(current.raw_text or "")
            return (sec or chosen.duration_seconds or 1800) + 5

        return (chosen.duration_seconds or 1800) + 5

    async def _sp_loop(self):
        while self._running:
            if not self._is_enabled("sp_enabled"):
                self._clear_next_run("sp")
                await asyncio.sleep(30)
                continue

            remaining = self._seconds_until_next_run("sp")
            if remaining > 0:
                await asyncio.sleep(max(5, remaining))
                continue

            wait_time = 1800
            try:
                wait_time = await self._sp_cycle()
            except asyncio.CancelledError:
                return
            except FloodWaitError as e:
                wait_time = max(5, int(e.seconds) + 5)
            except Exception:
                logger.exception("SP loop failed")
                wait_time = 60

            self._set_next_run("sp", max(5, int(wait_time)))
            await asyncio.sleep(1)

    async def _limits_loop(self):
        while self._running:
            if not self._is_enabled("limits_enabled"):
                self._clear_next_run("limits")
                await asyncio.sleep(5)
                continue

            job = self._state.get("limits_job", {})
            if not job:
                self._state["limits_enabled"] = False
                await asyncio.sleep(5)
                continue

            remaining = int(job.get("remaining", 0) or 0)
            if remaining <= 0:
                self._state["limits_enabled"] = False
                self._clear_next_run("limits")
                await self._trace("limits finished by remaining<=0")
                await self._notify_limits_done(job)
                await asyncio.sleep(2)
                continue

            next_ts = int(job.get("next_ts", 0) or 0)
            now = int(time.time())
            if next_ts > now:
                wait_for = max(1, next_ts - now)
                self._set_next_run("limits", wait_for)
                await asyncio.sleep(wait_for)
                continue

            work_chat_id = int(job.get("work_chat_id", 0) or self._state.get("limits_auto_chat_id", 0) or 0)
            nick = str(job.get("nick", "")).strip()
            amount = str(job.get("amount", "")).strip()
            if not work_chat_id or not nick or not amount:
                self._state["limits_enabled"] = False
                self._clear_next_run("limits")
                await self._trace(f"limits invalid job chat={work_chat_id} nick={nick} amount={amount}")
                await asyncio.sleep(5)
                continue

            try:
                await self._trace(f"limits send: Перевести {nick} {amount}; remaining={remaining}")
                await self._client.send_message(work_chat_id, f"Перевести {nick} {amount}")
            except FloodWaitError as e:
                delay = max(5, int(e.seconds) + 5)
                await self._trace(f"limits floodwait={delay}")
                job["next_ts"] = int(time.time()) + delay
                self._state["limits_job"] = job
                self._set_next_run("limits", delay)
                await asyncio.sleep(delay)
                continue
            except Exception:
                logger.exception("Limits transfer failed")
                delay = 20
                await self._trace("limits send failed, retry in 20s")
                job["next_ts"] = int(time.time()) + delay
                self._state["limits_job"] = job
                self._set_next_run("limits", delay)
                await asyncio.sleep(delay)
                continue

            remaining -= 1
            sent = int(job.get("sent", 0) or 0) + 1
            job["remaining"] = remaining
            job["sent"] = sent
            job["next_ts"] = int(time.time()) + 61
            self._state["limits_job"] = job

            if remaining <= 0:
                self._state["limits_enabled"] = False
                self._clear_next_run("limits")
                await self._trace("limits completed all transfers")
                await self._notify_limits_done(job)
                await asyncio.sleep(2)
                continue

            self._set_next_run("limits", 61)
            await asyncio.sleep(61)

    async def _notify_limits_done(self, job: dict):
        notify_chat_id = int(job.get("notify_chat_id", 0) or 0)
        if not notify_chat_id:
            return
        try:
            await self._client.send_message(
                notify_chat_id,
                (
                    "<b>💸 Лимиты завершены</b>\n"
                    f"Ник: <code>{utils.escape_html(str(job.get('nick', '')))}</code>\n"
                    f"Сумма: <code>{int(job.get('amount', 0) or 0)}</code>\n"
                    f"Отправлено: <code>{int(job.get('sent', 0) or 0)}</code>"
                ),
            )
        except Exception:
            logger.exception("Failed to send limits completion notification")

    @staticmethod
    def _format_hms(seconds: int) -> str:
        total = max(0, int(seconds))
        hours = total // 3600
        minutes = (total % 3600) // 60
        sec = total % 60
        return f"{hours}ч {minutes}м {sec}с"

    async def _pets_loop(self):
        while self._running:
            if not self._is_enabled("pet_care_enabled"):
                self._clear_next_run("pets")
                await asyncio.sleep(30)
                continue

            remaining = self._seconds_until_next_run("pets")
            if remaining > 0:
                await asyncio.sleep(max(5, remaining))
                continue

            wait_time = max(60, int(float(self.config["pet_care_interval_hours"]) * 3600))
            try:
                await self._pet_care_cycle()
            except FloodWaitError as e:
                wait_time = max(wait_time, int(e.seconds) + 5)
            except Exception:
                logger.exception("Pets care cycle failed")

            self._set_next_run("pets", wait_time)
            await asyncio.sleep(1)

    async def _pet_care_cycle(self):
        first_menu = await self._send_to_bot("петы")
        slots = self._extract_pet_slots(first_menu)
        if not slots:
            return

        pet_count = len(slots)
        for slot_index in range(pet_count):
            msg = await self._send_to_bot("петы")
            current_slots = self._extract_pet_slots(msg)
            if not current_slots or slot_index >= len(current_slots):
                return

            slot = current_slots[slot_index]
            await msg.click(slot[0], slot[1])
            await self._sleep_pet_click()

            bot = await self._client.get_entity(int(self.config["bot_id"]))
            pet_card = None
            async for candidate in self._client.iter_messages(bot, limit=4):
                if candidate.buttons:
                    pet_card = candidate
                    break

            if not pet_card:
                msg = await self._send_to_bot("петы")
                continue

            care_btn = self._find_button(pet_card, ("Забота",))
            if not care_btn:
                msg = await self._send_to_bot("петы")
                continue

            await pet_card.click(care_btn[0], care_btn[1])
            await self._sleep_pet_click()

            care_menu = None
            async for candidate in self._client.iter_messages(bot, limit=4):
                if candidate.buttons:
                    care_menu = candidate
                    break

            if care_menu:
                pet_btn = self._find_button(care_menu, ("Поглад",))
                if pet_btn:
                    await care_menu.click(pet_btn[0], pet_btn[1])
                    await self._sleep_pet_click()

            await self._sleep_pet_click()

    @staticmethod
    def _extract_pet_slots(message_obj) -> List[Tuple[int, int]]:
        if not getattr(message_obj, "buttons", None):
            return []

        result: List[Tuple[int, int]] = []
        for i, row in enumerate(message_obj.buttons):
            for j, btn in enumerate(row):
                txt = (getattr(btn, "text", "") or "").strip()
                if not txt:
                    continue

                low = txt.lower()
                if "никого" in low:
                    return []
                if any(x in low for x in ("назад", "закры", "выход", "забота", "поглад", "главное")):
                    continue

                if len(txt) <= 6:
                    result.append((i, j))

        return result

    async def _sleep_pet_click(self):
        base = max(0.1, float(self.config["pet_click_delay"]))
        jitter = max(0.0, float(self.config["pet_click_jitter"]))
        await asyncio.sleep(max(0.1, random.uniform(base - jitter, base + jitter)))

    async def _sp_cycle(self) -> int:
        msg, payload = await self._sp_request_and_fetch()
        if not payload:
            return 180

        self._state["sp_current"] = {
            "title": payload["title"],
            "norm_title": payload["norm_title"],
            "time_left_sec": payload["time_left_sec"],
            "time_left_text": payload["time_left_text"],
            "purchased": payload["purchased"],
            "limit": payload["limit"],
            "offer_key": payload["offer_key"],
            "stored_at": int(time.time()),
        }

        next_check = max(15, int(payload.get("time_left_sec", 0) or 0) + 10)

        _, item_cfg = self._resolve_sp_config(payload["norm_title"])
        if not item_cfg.get("enabled"):
            return next_check

        bought_keys = self._state.get("sp_bought_keys", {})
        if payload["offer_key"] in bought_keys:
            return next_check

        bought = await self._sp_try_buy(msg, payload, item_cfg)
        if bought:
            bought_keys[payload["offer_key"]] = int(time.time())
            if len(bought_keys) > 150:
                sorted_keys = sorted(bought_keys.items(), key=lambda kv: kv[1], reverse=True)[:100]
                bought_keys = {k: v for k, v in sorted_keys}
            self._state["sp_bought_keys"] = bought_keys

        return next_check

    async def _sp_request_and_fetch(self):
        work_chat_id = int(self.config["sp_work_chat_id"])
        request_cmd = str(self.config["sp_request_cmd"]).strip() or "сп"

        if work_chat_id:
            await self._client.send_message(work_chat_id, request_cmd)
            await asyncio.sleep(5)
            return await self._sp_fetch_latest_from_chat(work_chat_id)

        msg = await self._send_to_bot(request_cmd)
        payload = self._parse_sp_offer(msg.raw_text or "")
        if payload:
            return msg, payload

        bot = await self._client.get_entity(int(self.config["bot_id"]))
        async for candidate in self._client.iter_messages(bot, limit=10):
            c_payload = self._parse_sp_offer(candidate.raw_text or "")
            if c_payload:
                return candidate, c_payload

        return None, None

    async def _sp_fetch_latest_from_chat(self, chat_id: int):
        bot_id = int(self.config["bot_id"])
        async for candidate in self._client.iter_messages(chat_id, limit=30):
            sender_id = getattr(candidate, "sender_id", None)
            if sender_id and sender_id != bot_id:
                continue
            payload = self._parse_sp_offer(candidate.raw_text or "")
            if payload:
                return candidate, payload
        return None, None

    def _parse_sp_offer(self, text: str):
        if not text:
            return None
        if not re.search(r"цена\s*:", text, re.IGNORECASE):
            return None
        if not re.search(r"заканчивается\s+через\s*:", text, re.IGNORECASE):
            return None
        if not re.search(r"приобретено\s*:", text, re.IGNORECASE):
            return None

        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            return None
        title = lines[0]
        norm_title = self._normalize_sp_title(title)

        t = re.search(r"Заканчивается\s+через\s*:\s*([^\n]+)", text)
        time_left_text = t.group(1).strip() if t else ""
        time_left_sec = self._parse_duration_seconds(time_left_text)

        p = re.search(r"Приобретено\s*:\s*(\d+)\s*из\s*(\d+)", text)
        purchased = int(p.group(1)) if p else 0
        limit = int(p.group(2)) if p else 0

        offer_bucket = int((time.time() + max(time_left_sec or 0, 0)) // 60)
        offer_key = f"{norm_title}|{offer_bucket}"

        return {
            "title": title,
            "norm_title": norm_title,
            "time_left_text": time_left_text,
            "time_left_sec": int(time_left_sec or 0),
            "purchased": purchased,
            "limit": limit,
            "offer_key": offer_key,
        }

    @staticmethod
    def _normalize_sp_title(title: str) -> str:
        clean = re.sub(r"^✅\s*", "", title or "")
        clean = re.sub(r"[^0-9a-zA-Zа-яА-ЯёЁ]+", " ", clean)
        clean = re.sub(r"\s+", " ", clean)
        return clean.strip().lower()

    def _resolve_sp_config(self, norm_title: str):
        selected = self._state.get("sp_selected", {})
        if norm_title in selected:
            return norm_title, selected[norm_title]

        for key, cfg in selected.items():
            if not isinstance(key, str):
                continue
            if key in norm_title or norm_title in key:
                return key, cfg

        return norm_title, {}

    async def _sp_try_buy(self, message_obj, payload: dict, item_cfg: dict) -> bool:
        mode = item_cfg.get("buy_mode", "all")
        current = int(payload.get("purchased", 0) or 0)
        limit = int(payload.get("limit", 0) or 0)
        if limit <= 0 or current >= limit:
            return False

        remaining = max(limit - current, 0)
        target = remaining if mode == "all" else min(int(mode), remaining)
        if target <= 0:
            return False

        bought = 0
        work_chat_id = int(self.config["sp_work_chat_id"])
        while bought < target:
            btn = self._find_button(message_obj, ("Приобрести",))
            if not btn:
                break

            await message_obj.click(btn[0], btn[1])
            bought += 1
            await asyncio.sleep(1)

            if work_chat_id:
                message_obj, latest_payload = await self._sp_fetch_latest_from_chat(work_chat_id)
            else:
                bot = await self._client.get_entity(int(self.config["bot_id"]))
                latest_payload = None
                async for candidate in self._client.iter_messages(bot, limit=6):
                    latest_payload = self._parse_sp_offer(candidate.raw_text or "")
                    if latest_payload:
                        message_obj = candidate
                        break

            if not latest_payload:
                continue
            if latest_payload["norm_title"] != payload["norm_title"]:
                break
            if int(latest_payload.get("purchased", 0) or 0) >= int(latest_payload.get("limit", 0) or 0):
                break

        return bought > 0

    async def _mine_cycle(self) -> int:
        msg = await self._send_to_bot("/mine")
        text = (msg.raw_text or "").lower()

        if "копание завершено" in text:
            if await self._click_contains(msg, "собрать"):
                await asyncio.sleep(2)
                return 5
            return 180

        if "выбрана шахта" in text:
            if await self._click_contains(msg, "добывать"):
                await asyncio.sleep(2)
                refreshed = await self._send_to_bot("/mine")
                parsed = self._parse_mine_wait(refreshed.raw_text or "")
                return parsed or 240
            return 240

        parsed = self._parse_mine_wait(msg.raw_text or "")
        return parsed or 240

    @staticmethod
    def _parse_mine_wait(text: str) -> Optional[int]:
        m = re.search(r"Осталось\s*копать\s*:\s*([^\n]+)", text, re.IGNORECASE)
        if not m:
            return None
        src = m.group(1)
        total = 0
        patterns = [
            (r"(\d+)\s*д", 86400),
            (r"(\d+)\s*ч", 3600),
            (r"(\d+)\s*(?:м|мин)", 60),
            (r"(\d+)\s*(?:с|сек)", 1),
        ]
        for pattern, mult in patterns:
            x = re.search(pattern, src, re.IGNORECASE)
            if x:
                total += int(x.group(1)) * mult
        return total or None

    async def _generator_daily_scan_loop(self):
        while self._running:
            try:
                await asyncio.sleep(self._seconds_until_5am_msk())
            except asyncio.CancelledError:
                return

            if self._is_enabled("miners_auto_collect"):
                try:
                    await self._scan_and_schedule_generator("daily_5_msk")
                except Exception:
                    logger.exception("Daily 5 AM generator scan failed")

    @staticmethod
    def _seconds_until_5am_msk() -> float:
        msk = timezone(timedelta(hours=3))
        now = datetime.now(msk)
        target = now.replace(hour=5, minute=0, second=0, microsecond=0)
        if now >= target:
            target += timedelta(days=1)
        return (target - now).total_seconds()

    async def _scan_and_schedule_generator(self, reason: str, allow_collect: bool = True):
        async with self._lock:
            msg = await self._open_generator_message()
            stats = self._parse_generator_stats(msg.raw_text or "")
            if not stats:
                self._last_miner_report = "parse error"
                return

            threshold = int(self.config["collect_threshold"])
            action = ""

            if allow_collect and stats.collect_percent >= threshold and self._is_enabled("miners_auto_collect"):
                if await self._press_collect_button(msg):
                    action = "collected now"
                    await asyncio.sleep(2)
                    msg = await self._open_generator_message()
                    newer = self._parse_generator_stats(msg.raw_text or "")
                    if newer:
                        stats = newer
                else:
                    action = "collect button not found"

            if not action:
                action = self._schedule_next_collect(stats)

            self._last_miner_report = (
                f"<b>🖥️ Майнер</b>\n"
                f"Причина: <code>{utils.escape_html(reason)}</code>\n"
                f"Сбор: <code>{stats.collect_current_wh:.2f}/{stats.collect_capacity_wh:.2f} Wh ({stats.collect_percent:.2f}%)</code>\n"
                f"Генерация: <code>{stats.generation_wh_h:.2f} Wh/h</code>\n"
                f"Порог: <code>{threshold}%</code>\n"
                f"Действие: <code>{utils.escape_html(action)}</code>"
            )

    def _schedule_next_collect(self, stats: GeneratorStats) -> str:
        self._cancel_task(self._next_collect_task)

        if not self._is_enabled("miners_auto_collect"):
            self._state["generator_next_collect_ts"] = 0
            return "auto collect disabled"

        threshold = int(self.config["collect_threshold"])
        target_wh = stats.collect_capacity_wh * (threshold / 100.0)

        if stats.collect_percent >= threshold:
            self._state["generator_next_collect_ts"] = int(time.time())
            self._next_collect_task = asyncio.create_task(self._delayed_collect(0))
            return "immediate collect queued"

        if stats.generation_wh_h <= 0:
            self._state["generator_next_collect_ts"] = 0
            return "generation 0, waiting for scan"

        missing_wh = max(0.0, target_wh - stats.collect_current_wh)
        seconds = max(1.0, (missing_wh / stats.generation_wh_h) * 3600)
        self._state["generator_next_collect_ts"] = int(time.time() + seconds)
        self._next_collect_task = asyncio.create_task(self._delayed_collect(seconds))
        return f"collect planned in {seconds / 3600:.2f} h"

    async def _delayed_collect(self, delay_seconds: float):
        try:
            await asyncio.sleep(delay_seconds)
            if self._is_enabled("miners_auto_collect"):
                await self._scan_and_schedule_generator("scheduled_collect")
            else:
                self._state["generator_next_collect_ts"] = 0
        except asyncio.CancelledError:
            return
        except Exception:
            logger.exception("Delayed collect failed")

    async def _send_to_bot(self, text: str):
        if not self._authorized:
            raise PermissionError("Module is disabled for this account")
        bot = await self._client.get_entity(int(self.config["bot_id"]))
        await self._trace(f"bot -> {text}")
        async with self._bot_io_lock:
            async with self._client.conversation(bot, timeout=45) as conv:
                await conv.send_message(text)
                resp = await conv.get_response()
        await self._trace(f"bot <- {(resp.raw_text or '')[:200]}")
        return resp

    async def _send_to_bot_clean(self, text: str):
        if not self._authorized:
            raise PermissionError("Module is disabled for this account")
        bot = await self._client.get_entity(int(self.config["bot_id"]))
        await self._trace(f"bot(clean) -> {text}")
        async with self._bot_io_lock:
            async with self._client.conversation(bot, timeout=45) as conv:
                sent = await conv.send_message(text)
                resp = await conv.get_response()

        try:
            await self._client.delete_messages(bot, [sent.id, resp.id])
        except Exception:
            pass

        await self._trace(f"bot(clean) <- {(resp.raw_text or '')[:200]}")
        return resp

    @staticmethod
    def _parse_duration_seconds(text: str) -> Optional[int]:
        total = 0
        patterns = [
            (r"(\d+)\s*д", 86400),
            (r"(\d+)\s*ч", 3600),
            (r"(\d+)\s*(?:м|мин)", 60),
            (r"(\d+)\s*(?:с|сек)", 1),
        ]
        for pattern, mult in patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                total += int(m.group(1)) * mult
        return total or None

    async def _open_generator_message(self):
        menu = await self._send_to_bot("мф")
        btn = self._find_button(menu, ("Генератор",))

        if not btn:
            bot = await self._client.get_entity(int(self.config["bot_id"]))
            async for candidate in self._client.iter_messages(bot, limit=8):
                btn = self._find_button(candidate, ("Генератор",))
                if btn:
                    menu = candidate
                    break

        if btn:
            await menu.click(btn[0], btn[1])
            await asyncio.sleep(2)

        bot = await self._client.get_entity(int(self.config["bot_id"]))
        async for candidate in self._client.iter_messages(bot, limit=10):
            text = candidate.raw_text or ""
            if "Генератор" in text and "Можно собрать" in text:
                return candidate

        return menu

    async def _press_collect_button(self, msg) -> bool:
        btn = self._find_button(msg, ("Собрать",))
        if not btn:
            return False
        await msg.click(btn[0], btn[1])
        return True

    async def _click_contains(self, msg, text: str) -> bool:
        btn = self._find_button(msg, (text,))
        if not btn:
            return False
        await msg.click(btn[0], btn[1])
        return True

    async def _click_expedition_option(self, msg, index: int) -> bool:
        if not getattr(msg, "buttons", None):
            return False
        prefix = f"{index}."
        for i, row in enumerate(msg.buttons):
            for j, btn in enumerate(row):
                txt = (getattr(btn, "text", "") or "").strip()
                if txt.startswith(prefix):
                    await msg.click(i, j)
                    return True
        return False

    @staticmethod
    def _find_button(message_obj, needles: Tuple[str, ...]) -> Optional[Tuple[int, int]]:
        if not getattr(message_obj, "buttons", None):
            return None
        for i, row in enumerate(message_obj.buttons):
            for j, btn in enumerate(row):
                txt = (getattr(btn, "text", "") or "").lower()
                if all(needle.lower() in txt for needle in needles):
                    return i, j
        return None

    def _parse_generator_stats(self, text: str) -> Optional[GeneratorStats]:
        gen_m = re.search(r"Генерац(?:ия|iя)\s*:\s*([\d.,]+)\s*([кКмМ]?Вт/ч)", text)
        if not gen_m:
            return None

        collect = re.search(
            r"Можно\s+собрать\s*:\s*[\s\S]*?\(([\d.,]+)%\)[\s\S]*?([\d.,]+)\s*([кКмМ]?Вт/ч)\s*/\s*([\d.,]+)\s*([кКмМ]?Вт/ч)",
            text,
        )
        if not collect:
            return None

        generation = self._to_wh(float(self._to_num(gen_m.group(1))), gen_m.group(2))
        percent = float(self._to_num(collect.group(1)))
        current = self._to_wh(float(self._to_num(collect.group(2))), collect.group(3))
        cap = self._to_wh(float(self._to_num(collect.group(4))), collect.group(5))

        return GeneratorStats(
            generation_wh_h=generation,
            collect_current_wh=current,
            collect_capacity_wh=cap,
            collect_percent=percent,
        )

    def _parse_expedition_options(self, text: str):
        options = []
        pattern = re.compile(
            r"(?ms)(\d+)\.\s+.*?\n✨\s*Награда\s*:\s*([\d.,]+)\s*(\S+)\s*\n.*?\n⏳\s*Время\s*:\s*([^\n]+)"
        )
        for m in pattern.finditer(text):
            idx = int(m.group(1))
            amount = float(self._to_num(m.group(2)))
            emoji = m.group(3).strip()
            duration = self._parse_duration_seconds(m.group(4)) or 999999
            options.append(
                ExpeditionOption(
                    index=idx,
                    reward_amount=amount,
                    reward_emoji=emoji,
                    duration_seconds=duration,
                )
            )
        return options

    def _parse_expedition_refresh_seconds(self, text: str) -> Optional[int]:
        m = re.search(r"Обновление\s+через\s*:\s*([^\n]+)", text, re.IGNORECASE)
        if not m:
            return None
        return self._parse_duration_seconds(m.group(1))

    def _choose_expedition(self, options):
        priorities = self._state.get("expedition_priorities", {})

        def score(opt: ExpeditionOption):
            pr = int(priorities.get(opt.reward_emoji, 99))
            return (pr, -opt.reward_amount, opt.duration_seconds, opt.index)

        return sorted(options, key=score)[0] if options else None

    async def _prompt_expedition_priority(self, call: InlineCall, emoji: str):
        self._state["expedition_pending"] = {
            "chat_id": None,
            "msg_id": None,
            "emoji": emoji,
            "expires": int(time.time()) + 300,
        }
        markup = [
            [
                {"text": "1", "callback": self._cb_exp_set_1, "style": "danger"},
                {"text": "2", "callback": self._cb_exp_set_2, "style": "primary"},
                {"text": "3", "callback": self._cb_exp_set_3, "style": "primary"},
            ],
            [
                {"text": "4", "callback": self._cb_exp_set_4, "style": "primary"},
                {"text": "5", "callback": self._cb_exp_set_5, "style": "primary"},
                {"text": "6", "callback": self._cb_exp_set_6, "style": "success"},
            ],
            [{"text": "◀️ К экспедиции", "callback": self._cb_open_expedition, "style": "primary"}],
        ]
        await call.edit(
            text=(
                f"<b>🏖️ Настройка приоритета для {emoji}</b>\n"
                "Выбери от 1 до 6, где <b>1>6</b>.\n"
                "1 - самый важный, 6 - наименее важный."
            ),
            reply_markup=markup,
        )
        await call.answer("Выбери приоритет кнопкой 1..6", show_alert=False)

    async def _set_expedition_priority_from_button(self, call: InlineCall, value: int):
        pending = self._state.get("expedition_pending", {})
        emoji = pending.get("emoji")
        if not emoji:
            await call.answer("Сначала выбери эмодзи награды", show_alert=True)
            await self._cb_open_expedition(call)
            return

        priorities = self._state.get("expedition_priorities", {})
        priorities[emoji] = int(value)
        self._state["expedition_priorities"] = priorities
        self._state["expedition_pending"] = {}
        await call.answer(f"Установлено: {emoji} -> {value}")
        await self._cb_open_expedition(call)

    async def _handle_expedition_priority_reply(self, message: Message) -> bool:
        pending = self._state.get("expedition_pending", {})
        if not pending:
            return False

        expires = int(pending.get("expires", 0) or 0)
        if expires and int(time.time()) > expires:
            self._state["expedition_pending"] = {}
            return False

        text = (message.raw_text or message.text or "").strip()
        if not re.fullmatch(r"[1-6]", text):
            return False

        chat_id = getattr(message, "chat_id", None)
        pending_chat_id = pending.get("chat_id")
        if pending_chat_id is not None and chat_id != pending_chat_id:
            return False

        reply_to = getattr(message, "reply_to_msg_id", None)
        if not reply_to and getattr(message, "reply_to", None):
            reply_to = getattr(message.reply_to, "reply_to_msg_id", None)
        if not reply_to:
            try:
                reply_msg = await message.get_reply_message()
                reply_to = getattr(reply_msg, "id", None) if reply_msg else None
            except Exception:
                reply_to = None

        pending_msg_id = pending.get("msg_id")
        if pending_msg_id is not None:
            if not reply_to:
                return False
            if int(reply_to) != int(pending_msg_id):
                return False
        else:
            if not getattr(message, "out", False):
                return False

        emoji = pending.get("emoji")
        if not emoji:
            return False

        priorities = self._state.get("expedition_priorities", {})
        priorities[emoji] = int(text)
        self._state["expedition_priorities"] = priorities
        self._state["expedition_pending"] = {}

        await utils.answer(message, f"🏖️ Приоритет для {emoji} установлен: <b>{text}</b>")
        return True

    @staticmethod
    def _get_reply_to_msg_id(message) -> Optional[int]:
        # Совместимо со старой (reply_to_msg_id) и новой (reply_to.reply_to_msg_id) версиями herokutl
        rid = getattr(message, "reply_to_msg_id", None)
        if not rid:
            reply_to = getattr(message, "reply_to", None)
            if reply_to is not None:
                rid = getattr(reply_to, "reply_to_msg_id", None)
        if rid:
            try:
                return int(rid)
            except (TypeError, ValueError):
                return None
        return None

    async def _handle_limits_setup_reply(self, message: Message) -> bool:
        pending = self._state.get("limits_pending", {})
        if not pending:
            return False

        sender_id = getattr(message, "sender_id", None)
        is_own = sender_id is not None and int(sender_id) == int(self._self_id)
        if not is_own and not getattr(message, "out", False):
            return False

        msg_chat = int(getattr(message, "chat_id", 0) or 0)
        pending_chat = int(pending.get("chat_id", 0) or 0)
        if not pending_chat or msg_chat != pending_chat:
            return False

        reply_to_id = self._get_reply_to_msg_id(message)
        if not reply_to_id:
            return False

        prompt_id = int(pending.get("prompt_msg_id", 0) or 0)
        if prompt_id and reply_to_id != prompt_id:
            return False

        step = pending.get("step")
        text = (message.raw_text or message.text or "").strip()
        await self._trace(f"limits input step={step} text={text}")
        if text.lower() in {"назад", "back", "cancel", "отмена"}:
            self._state["limits_pending"] = {}
            await self._trace("limits setup canceled by user")
            await utils.answer(message, "<b>Настройка лимитов отменена.</b>")
            return True
        if not text:
            await utils.answer(message, "<b>Пустой ввод. Ответь значением на служебное сообщение.</b>")
            return True

        if step == "nick":
            pending["nick"] = text
            pending["step"] = "amount"
            self._state["limits_pending"] = pending
            await self._trace(f"limits nick accepted: {text}")
            await self._replace_limits_prompt(
                pending,
                message,
                (
                    "<b>💸 Лимиты: шаг 2/3</b>\n"
                    f"Ник: <code>{utils.escape_html(text)}</code>\n\n"
                    "Ответь на это сообщение суммой одного перевода (число)."
                ),
            )
            return True

        if step == "amount":
            amount = text.strip()
            if not amount:
                await self._trace("limits invalid amount")
                await utils.answer(message, "<b>Сумма не может быть пустой.</b>")
                return True

            pending["amount"] = amount
            pending["step"] = "count"
            self._state["limits_pending"] = pending
            await self._trace(f"limits amount accepted: {amount}")
            await self._replace_limits_prompt(
                pending,
                message,
                (
                    "<b>💸 Лимиты: шаг 3/3</b>\n"
                    f"Ник: <code>{utils.escape_html(str(pending.get('nick', '')))}</code>\n"
                    f"Сумма: <code>{amount}</code>\n\n"
                    "Ответь на это сообщение количеством лимитов (число)."
                ),
            )
            return True

        if step == "count":
            count = self._parse_int(text)
            if count is None or count <= 0:
                await self._trace("limits invalid count")
                await utils.answer(message, "<b>Количество должно быть положительным числом.</b>")
                return True

            nick = str(pending.get("nick", "")).strip()
            amount = str(pending.get("amount", "")).strip()
            if not nick or not amount:
                self._state["limits_pending"] = {}
                await utils.answer(message, "<b>Ошибка состояния. Запусти настройку лимитов заново.</b>")
                return True

            pending["count"] = count
            pending["step"] = "confirm"
            self._state["limits_pending"] = pending
            await self._trace(f"limits confirm nick={nick} amount={amount} count={count}")

            await self._replace_limits_prompt(
                pending,
                message,
                (
                    "<b>💸 Лимиты: подтверждение</b>\n"
                    f"Ник: <code>{utils.escape_html(nick)}</code>\n"
                    f"Количество: <code>{count}</code>\n"
                    f"Сумма: <code>{utils.escape_html(amount)}</code>\n"
                    f"Общее время: <code>{self._format_hms(count * 61)}</code>\n"
                    "Ответь: <code>да</code> для старта или <code>нет</code> для отмены."
                ),
            )
            return True

        if step == "confirm":
            await utils.answer(message, "<b>Используй кнопки Подтвердить/Отмена в разделе Лимиты.</b>")
            return True

        return False

    async def _start_limits_job(self, pending: dict) -> bool:
        nick = str(pending.get("nick", "")).strip()
        amount = str(pending.get("amount", "")).strip()
        count = int(pending.get("count", 0) or 0)
        if not nick or not amount or count <= 0:
            return False

        work_chat_id = int(pending.get("work_chat_id", 0) or self._state.get("limits_auto_chat_id", 0) or 0)
        total_seconds = count * 61
        self._state["limits_job"] = {
            "nick": nick,
            "amount": amount,
            "remaining": count,
            "initial_count": count,
            "sent": 0,
            "interval": 61,
            "next_ts": int(time.time()),
            "work_chat_id": work_chat_id,
            "notify_chat_id": int(pending.get("chat_id", 0) or 0),
        }
        self._state["limits_enabled"] = True
        self._set_next_run("limits", 0)
        self._state["limits_pending"] = {}
        await self._trace(f"limits started nick={nick} amount={amount} count={count}")
        await self._send_limits_prompt(
            pending,
            (
                "<b>💸 Лимиты запущены</b>\n"
                f"Ник: <code>{utils.escape_html(nick)}</code>\n"
                f"Количество: <code>{count}</code>\n"
                f"Сумма: <code>{utils.escape_html(amount)}</code>\n"
                f"Общее время: <code>{self._format_hms(total_seconds)}</code>\n"
                "Время перевода ≈ 61с"
            ),
            save_pending=False,
        )
        return True

    async def _replace_limits_prompt(self, pending: dict, user_message: Message, text: str):
        chat_id = int(pending.get("chat_id", 0) or 0)
        old_prompt_id = int(pending.get("prompt_msg_id", 0) or 0)
        delete_ids = [int(getattr(user_message, "id", 0) or 0)]
        try:
            rep = await user_message.get_reply_message()
            rep_id = int(getattr(rep, "id", 0) or 0) if rep else 0
            if rep_id:
                delete_ids.append(rep_id)
        except Exception:
            pass
        if old_prompt_id:
            delete_ids.append(old_prompt_id)
        try:
            if chat_id:
                await self._client.delete_messages(chat_id, delete_ids)
        except Exception:
            pass
        await self._send_limits_prompt(pending, text)

    async def _send_limits_prompt(self, pending: dict, text: str, save_pending: bool = True):
        chat_id = pending.get("chat_id")
        if not chat_id:
            return
        try:
            m = await self._client.send_message(chat_id, text)
            pending["prompt_msg_id"] = int(m.id)
            if save_pending:
                self._state["limits_pending"] = pending
        except Exception:
            logger.exception("Failed to send limits prompt message")

    @staticmethod
    def _parse_int(raw: str) -> Optional[int]:
        cleaned = re.sub(r"[^0-9]", "", raw or "")
        if not cleaned:
            return None
        try:
            return int(cleaned)
        except Exception:
            return None

    @staticmethod
    def _to_num(value: str) -> str:
        return value.replace(" ", "").replace(",", ".")

    @staticmethod
    def _to_wh(value: float, unit: str) -> float:
        unit = (unit or "").lower().replace(" ", "")
        if unit.startswith("мвт"):
            return value * 1_000_000
        if unit.startswith("квт"):
            return value * 1_000
        return value

    @loader.watcher(only_messages=True)
    async def watcher(self, message: Message):
        if not self._authorized:
            return

        chat_id = getattr(message, "chat_id", None)
        sender_id = getattr(message, "sender_id", None)
        text = message.raw_text or message.text or ""

        msg_id = getattr(message, "id", None)
        if msg_id is not None:
            key = (chat_id, msg_id)
            if key in self._seen_watcher_ids:
                return
            self._seen_watcher_ids.append(key)
            if len(self._seen_watcher_ids) > 200:
                self._seen_watcher_ids = self._seen_watcher_ids[-150:]

        if await self._handle_limits_setup_reply(message):
            return

        if await self._handle_expedition_priority_reply(message):
            return

        if self._is_enabled("auto_promo_enabled") and chat_id == int(self.config["promo_channel_id"]):
            m = re.search(r"t\.me/mineevo\?start=promo(\w+)", text)
            if m:
                code = m.group(1)
                activated = self._state.get("activated_promos", [])
                if code not in activated:
                    activated.append(code)
                    self._state["activated_promos"] = activated
                    if self._allow_action_once(f"promo_{code}", 86400):
                        await self._send_to_bot(f"промо {code}")

        if sender_id != int(self.config["bot_id"]):
            return

        low = text.lower()
        if self._is_enabled("auto_thx_enabled") and "чтобы поблагодарить и получить бонус" in low:
            if self._allow_action_once("thx", 30):
                await self._send_to_bot("Thx")

        if self._is_enabled("auto_promo_enabled"):
            first = text.splitlines()[0].strip() if text.splitlines() else text.strip()
            p = re.search(r"Промокод\s+(?:<b>)?(\S+)(?:</b>)?\s+активирован!", first)
            if p:
                code = p.group(1)
                activated = self._state.get("activated_promos", [])
                if code not in activated:
                    activated.append(code)
                    self._state["activated_promos"] = activated
                    if self._allow_action_once(f"promo_{code}", 86400):
                        await self._send_to_bot(f"промо {code}")

    @loader.command(ru_doc="Открыть меню автоматики MineEvo")
    async def farmmenu(self, message: Message):
        """Open all-in-one MineEvo control menu"""
        if not await self._ensure_allowed_message(message):
            return
        await self._render_main_menu(message)

    @loader.command(ru_doc="Ручной скан майнеров (автосбор)")
    async def genscan(self, message: Message):
        if not await self._ensure_allowed_message(message):
            return
        await utils.answer(message, self.strings("scan_started"))
        try:
            await self._scan_and_schedule_generator("manual_scan")
            await utils.answer(message, self._last_miner_report)
        except Exception as e:
            await utils.answer(message, self.strings("scan_failed").format(utils.escape_html(str(e))))

    @loader.command(ru_doc="Статус автошахты и ежедневки")
    async def farmstatus(self, message: Message):
        if not await self._ensure_allowed_message(message):
            return
        mine = "ON" if self._is_enabled("mine_enabled") else "OFF"
        db = "ON" if self._is_enabled("daily_bonus_enabled") else "OFF"
        drill = "ON" if self._is_enabled("drill_auto_mine") or self._is_enabled("drill_auto_refuel") else "OFF"
        banana = "ON" if self._is_enabled("banana_harvest") or self._is_enabled("banana_luck") else "OFF"
        limits = "ON" if self._is_enabled("limits_enabled") else "OFF"
        pets = "ON" if self._is_enabled("pet_care_enabled") else "OFF"
        await utils.answer(
            message,
            (
                f"{self.strings('mine_status').format(mine)}\n"
                f"{self.strings('db_status').format(db)}\n"
                f"<b>🚧 Бур:</b> {drill}\n"
                f"<b>🏝️ Банановый остров:</b> {banana}\n\n"
                f"<b>💸 Лимиты:</b> {limits}\n\n"
                f"<b>🐾 Питомцы:</b> {pets}\n\n"
                f"{self._last_miner_report}"
            ),
        )

    @loader.command(ru_doc="Ручной запуск цикла экспедиции")
    async def expscan(self, message: Message):
        if not await self._ensure_allowed_message(message):
            return
        await utils.answer(message, "<b>🏖️ Экспедиция:</b> выполняю цикл...")
        try:
            wait_for = await self._expedition_cycle()
            await utils.answer(message, f"<b>🏖️ Готово.</b> Следующая проверка через ~{int(wait_for)} сек.")
        except Exception as e:
            await utils.answer(message, f"<b>Ошибка:</b> <code>{utils.escape_html(str(e))}</code>")

    @loader.command(ru_doc="Интервал поглаживания питомцев в часах: .pethours <число>")
    async def pethours(self, message: Message):
        if not await self._ensure_allowed_message(message):
            return

        raw = (utils.get_args_raw(message) or "").strip().replace(",", ".")
        try:
            value = float(raw)
        except Exception:
            await utils.answer(message, "<b>Использование:</b> <code>.pethours 12</code>")
            return

        if value < 0.1:
            await utils.answer(message, "<b>Минимальный интервал: 0.1 часа.</b>")
            return

        self.config["pet_care_interval_hours"] = value
        await utils.answer(message, f"<b>Интервал питомцев:</b> <code>{value}</code> ч")

    @loader.command(ru_doc="Задержка и джиттер кликов: .petdelay <base> <jitter>")
    async def petdelay(self, message: Message):
        if not await self._ensure_allowed_message(message):
            return

        parts = (utils.get_args_raw(message) or "").replace(",", ".").split()
        if not parts:
            await utils.answer(message, "<b>Использование:</b> <code>.petdelay 0.8 0.8</code>")
            return

        try:
            base = float(parts[0])
            jitter = float(parts[1]) if len(parts) > 1 else float(self.config["pet_click_jitter"])
        except Exception:
            await utils.answer(message, "<b>Использование:</b> <code>.petdelay 0.8 0.8</code>")
            return

        if base < 0.1 or jitter < 0:
            await utils.answer(message, "<b>base >= 0.1 и jitter >= 0</b>")
            return

        self.config["pet_click_delay"] = base
        self.config["pet_click_jitter"] = jitter
        await utils.answer(message, f"<b>Задержка:</b> <code>{base} +- {jitter}</code> сек")

    @loader.command(ru_doc="Логи модуля: .aflog on|off|status")
    async def aflog(self, message: Message):
        if not await self._ensure_allowed_message(message):
            return
        arg = (utils.get_args_raw(message) or "").strip().lower()
        if arg == "on":
            self.config["logs_enabled"] = True
            await utils.answer(message, "<b>Логи: ON</b>")
            await self._trace("logs enabled")
            return
        if arg == "off":
            await self._trace("logs disabled")
            self.config["logs_enabled"] = False
            await utils.answer(message, "<b>Логи: OFF</b>")
            return
        if arg == "status":
            await utils.answer(
                message,
                (
                    f"<b>Логи:</b> <code>{'ON' if self.config['logs_enabled'] else 'OFF'}</code>\n"
                    f"<b>Чат логов:</b> <code>{int(self.config['logs_chat_id'] or self._state.get('limits_auto_chat_id', 0) or 0)}</code>"
                ),
            )
            return
        await utils.answer(message, "<b>Использование:</b> <code>.aflog on</code> / <code>.aflog off</code> / <code>.aflog status</code>")

    @loader.command(ru_doc="Установить чат логов: .aflogchat <id|0>")
    async def aflogchat(self, message: Message):
        if not await self._ensure_allowed_message(message):
            return
        raw = (utils.get_args_raw(message) or "").strip()
        if not raw:
            await utils.answer(message, "<b>Использование:</b> <code>.aflogchat -100...</code> или <code>.aflogchat 0</code>")
            return
        try:
            cid = int(raw)
        except Exception:
            await utils.answer(message, "<b>Нужен числовой chat id.</b>")
            return
        self.config["logs_chat_id"] = cid
        await utils.answer(message, f"<b>Чат логов:</b> <code>{cid}</code>")

    @loader.command(ru_doc="Передать бананы в реплай: .fbs <кол-во>")
    async def fbs(self, message: Message):
        if not await self._ensure_allowed_message(message):
            return
        args = (message.raw_text or "").split()
        if len(args) < 2 or not args[1].isdigit():
            await utils.answer(message, "<b>Использование:</b> <code>.fbs 10</code> (в реплай)")
            return

        amount = int(args[1])
        if amount < 1 or amount > 1_000_000:
            await utils.answer(message, "<b>Укажи количество от 1 до 1 000 000</b>")
            return

        reply = await message.get_reply_message()
        if not reply:
            await utils.answer(message, "<b>Нужен реплай на сообщение пользователя</b>")
            return

        done = 0
        chunks = []
        left = amount
        while left >= 100:
            chunks.append(("держи бананы много", 100))
            left -= 100
        while left >= 10:
            chunks.append(("держи бананы мало", 10))
            left -= 10
        while left >= 1:
            chunks.append(("держи банан", 1))
            left -= 1

        await utils.answer(message, f"<b>Передаю бананы: 0/{amount}</b>")
        for text, step in chunks:
            await self._client.send_message(message.chat_id, text, reply_to=reply.id)
            done += step
            await utils.answer(message, f"<b>Передаю бананы: {done}/{amount}</b>")
            await asyncio.sleep(1)

        await utils.answer(message, f"<b>Передано: {done}/{amount}</b>")

    async def _render_main_menu(self, message_or_call):
        if not self._authorized:
            if isinstance(message_or_call, InlineCall):
                await self._ensure_allowed_call(message_or_call)
            else:
                await self._ensure_allowed_message(message_or_call)
            return

        markup = [
            [
                {"text": "⛏️ Шахта", "callback": self._cb_noop, "style": "primary"},
                self._action_toggle_button("mine_enabled", self._cb_toggle_mine),
            ],
            [
                {"text": "🎁 ЕБ", "callback": self._cb_noop, "style": "primary"},
                self._action_toggle_button("daily_bonus_enabled", self._cb_toggle_daily),
            ],
            [
                {"text": "🎫 Автопромо", "callback": self._cb_noop, "style": "primary"},
                self._action_toggle_button("auto_promo_enabled", self._cb_toggle_promo),
            ],
            [
                {"text": "🙏 АвтоTHX", "callback": self._cb_noop, "style": "primary"},
                self._action_toggle_button("auto_thx_enabled", self._cb_toggle_thx),
            ],
            [
                {"text": "🚧 Бур", "callback": self._cb_open_drill, "style": "primary"},
                {"text": "🏝️ Банановый остров", "callback": self._cb_open_banana, "style": "primary"},
            ],
            [
                {"text": "🖥️ Майнер", "callback": self._cb_open_miners, "style": "primary"},
                {"text": "🏖️ Экспедиция", "callback": self._cb_open_expedition, "style": "primary"},
            ],
            [
                {"text": "🐾 Питомцы", "callback": self._cb_open_pets, "style": "primary"},
                {"text": "🛍️ Сп", "callback": self._cb_open_sp, "style": "primary"},
                {"text": "💸 Лимиты", "callback": self._cb_open_limits, "style": "primary"},
            ],
            [{"text": "❌ Закрыть", "action": "close", "style": "danger"}],
        ]

        if isinstance(message_or_call, InlineCall):
            await message_or_call.edit(text=self.strings("menu_title"), reply_markup=markup)
        else:
            await self.inline.form(message=message_or_call, text=self.strings("menu_title"), reply_markup=markup)

    def _bool_button(self, key: str, on_text: str, off_text: str, callback):
        enabled = bool(self._state.get(key, False))
        return {
            "text": on_text if enabled else off_text,
            "callback": callback,
            "style": "success" if enabled else "danger",
        }

    def _action_toggle_button(self, key: str, callback):
        enabled = bool(self._state.get(key, False))
        return {
            "text": "Выключить" if enabled else "Включить",
            "callback": callback,
            "style": "success" if enabled else "danger",
        }

    async def _cb_noop(self, call: InlineCall):
        await call.answer("Открой справа переключатель", show_alert=False)

    async def _cb_open_drill(self, call: InlineCall):
        markup = [
            [self._bool_button("drill_auto_mine", "Авто добыча: ON", "Авто добыча: OFF", self._cb_toggle_drill_mine)],
            [
                self._bool_button(
                    "drill_auto_refuel", "Авто заправка: ON", "Авто заправка: OFF", self._cb_toggle_drill_refuel
                )
            ],
            [{"text": "◀️ Назад", "callback": self._cb_back_main, "style": "primary"}],
        ]
        await call.edit(text="<b>🚧 Бур</b>", reply_markup=markup)

    async def _cb_open_banana(self, call: InlineCall):
        markup = [
            [self._bool_button("banana_luck", "Банановая удача: ON", "Банановая удача: OFF", self._cb_toggle_banana_luck)],
            [
                self._bool_button(
                    "banana_harvest", "Сорвать бананы: ON", "Сорвать бананы: OFF", self._cb_toggle_banana_harvest
                )
            ],
            [{"text": "◀️ Назад", "callback": self._cb_back_main, "style": "primary"}],
        ]
        await call.edit(text="<b>🏝️ Банановый остров</b>", reply_markup=markup)

    async def _cb_open_miners(self, call: InlineCall):
        markup = [
            [
                self._bool_button(
                    "miners_auto_collect",
                    "Автосбор энергии: ON",
                    "Автосбор энергии: OFF",
                    self._cb_toggle_miners_collect,
                )
            ],
            [{"text": "Ручной скан", "callback": self._cb_scan_miners, "style": "primary"}],
            [{"text": "◀️ Назад", "callback": self._cb_back_main, "style": "primary"}],
        ]
        await call.edit(text="<b>🖥️ Майнер</b>\nПока реализован только автосбор энергии.", reply_markup=markup)

    async def _cb_open_pets(self, call: InlineCall):
        enabled = self._is_enabled("pet_care_enabled")
        interval_h = float(self.config["pet_care_interval_hours"])
        delay = float(self.config["pet_click_delay"])
        jitter = float(self.config["pet_click_jitter"])
        next_in = self._seconds_until_next_run("pets") if enabled else 0

        markup = [
            [self._bool_button("pet_care_enabled", "❤ Поглаживание: ON", "❤ Поглаживание: OFF", self._cb_toggle_pet_care)],
            [{"text": "◀️ Назад", "callback": self._cb_back_main, "style": "primary"}],
        ]
        await call.edit(
            text=(
                "<b>🐾 Питомцы</b>\n"
                "Цикл: петы -> первый питомец -> ♥️ Забота -> ♥️ Погладить -> следующий.\n"
                f"Интервал: <code>{interval_h:.2f}</code> ч\n"
                f"Задержка между кликами: <code>{delay:.2f} +- {jitter:.2f}</code> сек\n"
                f"Следующий запуск через: <code>{next_in}</code> сек\n\n"
                "Изменить интервал: <code>.pethours 12</code>\n"
                "Изменить задержку: <code>.petdelay 0.8 0.8</code>"
            ),
            reply_markup=markup,
        )

    async def _cb_open_limits(self, call: InlineCall):
        if not await self._ensure_allowed_call(call):
            return

        job = self._state.get("limits_job", {})
        enabled = self._is_enabled("limits_enabled")
        limits_chat_id = int(self._state.get("limits_auto_chat_id", 0) or 0)
        pending = self._state.get("limits_pending", {})

        if pending:
            step = pending.get("step")
            if step == "nick":
                text = (
                    "<b>💸 Лимиты: шаг 1/3</b>\n"
                    "Ответь на это сообщение ником игрока.\n"
                    "Пример: <code>h9ioto</code>"
                )
            elif step == "amount":
                text = (
                    "<b>💸 Лимиты: шаг 2/3</b>\n"
                    f"Ник: <code>{utils.escape_html(str(pending.get('nick', '')))}</code>\n"
                    "Ответь на это сообщение суммой одного перевода (число)."
                )
            elif step == "count":
                text = (
                    "<b>💸 Лимиты: шаг 3/3</b>\n"
                    f"Ник: <code>{utils.escape_html(str(pending.get('nick', '')))}</code>\n"
                    f"Сумма: <code>{utils.escape_html(str(pending.get('amount', '')))}</code>\n"
                    "Ответь на это сообщение количеством лимитов (число)."
                )
            else:
                text = (
                    "<b>💸 Лимиты: подтверждение</b>\n"
                    f"Ник: <code>{utils.escape_html(str(pending.get('nick', '')))}</code>\n"
                    f"Сумма: <code>{utils.escape_html(str(pending.get('amount', '')))}</code>\n"
                    f"Количество: <code>{int(pending.get('count', 0) or 0)}</code>\n"
                    "Подтверди запуск или отмени."
                )

            markup = [[{"text": "◀️ Назад", "callback": self._cb_limits_cancel_setup, "style": "primary"}]]
            if step == "confirm":
                markup = [
                    [{"text": "✅ Подтвердить", "callback": self._cb_limits_confirm, "style": "success"}],
                    [{"text": "❌ Отмена", "callback": self._cb_limits_cancel_setup, "style": "danger"}],
                ]
            await call.edit(text=text, reply_markup=markup)
            return

        if not enabled:
            await self._cb_limits_start_setup(call)
            return

        if enabled and job:
            nick = utils.escape_html(str(job.get("nick", "")))
            amount = utils.escape_html(str(job.get("amount", "")))
            remaining = int(job.get("remaining", 0) or 0)
            sent = int(job.get("sent", 0) or 0)
            next_in = max(0, int(job.get("next_ts", 0) or 0) - int(time.time()))
            status_text = (
                "<b>Статус:</b> <code>RUNNING</code>\n"
                f"Ник: <code>{nick}</code>\n"
                f"Сумма: <code>{amount}</code>\n"
                f"Отправлено: <code>{sent}</code>\n"
                f"Осталось: <code>{remaining}</code>\n"
                f"Следующий перевод через: <code>{next_in}</code> сек"
            )
        else:
            status_text = "<b>Статус:</b> <code>STOPPED</code>"

        markup = [
            [{"text": "Остановить", "callback": self._cb_limits_stop, "style": "danger"}],
            [{"text": "◀️ Назад", "callback": self._cb_back_main, "style": "primary"}],
        ]
        await call.edit(
            text=(
                "<b>💸 Лимиты</b>\n"
                "Настройка в 3 шага: ник -> сумма -> количество.\n"
                "После запуска модуль отправляет в рабочий чат: <code>Перевести ник сумма</code> каждые 61 сек.\n\n"
                f"Рабочий чат: <code>{limits_chat_id or 'не создан'}</code>\n"
                "Время перевода ≈ 61с\n\n"
                f"{status_text}"
            ),
            reply_markup=markup,
        )

    async def _cb_limits_start_setup(self, call: InlineCall):
        if not await self._ensure_allowed_call(call):
            return

        chat_id = getattr(call, "chat_id", None) or getattr(getattr(call, "message", None), "chat_id", None)
        if chat_id is None:
            form = getattr(call, "form", None)
            if isinstance(form, dict):
                chat_id = form.get("chat")
        if chat_id is None:
            await call.answer("Не удалось определить чат", show_alert=True)
            return

        auto_chat_id = await self._ensure_limits_chat()
        cfg_chat = int(self.config["limits_work_chat_id"])
        work_chat_id = int(auto_chat_id or cfg_chat or chat_id)

        old = self._state.get("limits_pending", {})
        old_chat = int(old.get("chat_id", 0) or 0)
        old_prompt = int(old.get("prompt_msg_id", 0) or 0)
        if old_chat and old_prompt:
            try:
                await self._client.delete_messages(old_chat, [old_prompt])
            except Exception:
                pass

        prompt_msg_id = int(getattr(getattr(call, "message", None), "id", 0) or 0)
        if not prompt_msg_id:
            prompt = await self._client.send_message(
                chat_id,
                "<b>💸 Лимиты: шаг 1/3</b>\nОтветь на это сообщение ником игрока.\nПример: <code>h9ioto</code>",
            )
            prompt_msg_id = int(prompt.id)

        self._state["limits_pending"] = {
            "step": "nick",
            "chat_id": int(chat_id),
            "prompt_msg_id": int(prompt_msg_id),
            "work_chat_id": work_chat_id,
            "started_at": int(time.time()),
        }
        await self._trace(f"limits setup started chat={chat_id} prompt={prompt_msg_id} work_chat={work_chat_id}")

        if getattr(getattr(call, "message", None), "id", None):
            await call.edit(
                text=(
                    "<b>💸 Лимиты: шаг 1/3</b>\n"
                    "Ответь на это сообщение ником игрока.\n"
                    "Пример: <code>h9ioto</code>"
                ),
                reply_markup=[
                    [{"text": "❌ Отмена", "callback": self._cb_limits_cancel_setup, "style": "danger"}],
                ],
            )
        else:
            await self._send_limits_prompt(
                self._state["limits_pending"],
                "<b>💸 Лимиты: шаг 1/3</b>\nОтветь на это сообщение ником игрока.\nПример: <code>h9ioto</code>",
            )

        await call.answer("Ответь реплаем на шаг 1/3", show_alert=False)

    async def _cb_limits_cancel_setup(self, call: InlineCall):
        self._state["limits_pending"] = {}
        await self._trace("limits setup canceled by button")
        await call.answer("Настройка отменена")
        await self._render_main_menu(call)

    async def _cb_limits_confirm(self, call: InlineCall):
        pending = self._state.get("limits_pending", {})
        if not pending or pending.get("step") != "confirm":
            await call.answer("Нет данных для подтверждения", show_alert=True)
            await self._cb_open_limits(call)
            return

        if not await self._start_limits_job(pending):
            self._state["limits_pending"] = {}
            await call.answer("Ошибка данных", show_alert=True)
            await self._cb_open_limits(call)
            return

        await call.answer("Запущено")
        await self._cb_open_limits(call)

    async def _cb_limits_stop(self, call: InlineCall):
        self._state["limits_enabled"] = False
        self._state["limits_pending"] = {}
        job = self._state.get("limits_job", {})
        if isinstance(job, dict):
            job["remaining"] = 0
            self._state["limits_job"] = job
        self._clear_next_run("limits")
        await self._trace("limits stopped by button")
        await call.answer("Лимиты остановлены")
        await self._render_main_menu(call)

    async def _cb_open_expedition(self, call: InlineCall):
        p = self._state.get("expedition_priorities", {})
        summary = " | ".join([f"{emo}:{p.get(emo, '?')}" for emo in ["🎨", "🎆", "🌀", "🔩", "📜", "☀"]])
        markup = [
            [
                self._bool_button(
                    "expedition_enabled",
                    "Автоэкспедиция: ON",
                    "Автоэкспедиция: OFF",
                    self._cb_toggle_expedition,
                )
            ],
            [
                {"text": "🎨", "callback": self._cb_exp_pick_art, "style": "primary"},
                {"text": "🎆", "callback": self._cb_exp_pick_fire, "style": "primary"},
                {"text": "🌀", "callback": self._cb_exp_pick_swirl, "style": "primary"},
            ],
            [
                {"text": "🔩", "callback": self._cb_exp_pick_gear, "style": "primary"},
                {"text": "📜", "callback": self._cb_exp_pick_scroll, "style": "primary"},
                {"text": "☀", "callback": self._cb_exp_pick_sun, "style": "primary"},
            ],
            [{"text": "Приоритеты", "callback": self._cb_expedition_priorities, "style": "primary"}],
            [{"text": "Ручной запуск", "callback": self._cb_expedition_run_now, "style": "primary"}],
            [{"text": "◀️ Назад", "callback": self._cb_back_main, "style": "primary"}],
        ]
        await call.edit(
            text=(
                "<b>🏖️ Экспедиция</b>\n"
                "Нажми на эмодзи, затем ответь <b>реплаем</b> на служебное сообщение числом 1..6.\n"
                f"Текущие приоритеты: <code>{utils.escape_html(summary)}</code>"
            ),
            reply_markup=markup,
        )

    async def _cb_expedition_priorities(self, call: InlineCall):
        p = self._state.get("expedition_priorities", {})
        lines = [
            "<b>🏖️ Приоритеты Экспедиции</b>",
            "1 = самый важный, 6 = наименее важный",
            "",
            f"🎨 -> <b>{p.get('🎨', '?')}</b>",
            f"🎆 -> <b>{p.get('🎆', '?')}</b>",
            f"🌀 -> <b>{p.get('🌀', '?')}</b>",
            f"🔩 -> <b>{p.get('🔩', '?')}</b>",
            f"📜 -> <b>{p.get('📜', '?')}</b>",
            f"☀ -> <b>{p.get('☀', '?')}</b>",
        ]
        markup = [
            [{"text": "Сбросить по умолчанию", "callback": self._cb_expedition_reset_priorities, "style": "danger"}],
            [{"text": "◀️ К настройке", "callback": self._cb_open_expedition, "style": "primary"}],
            [{"text": "◀️ В меню", "callback": self._cb_back_main, "style": "primary"}],
        ]
        await call.edit(text="\n".join(lines), reply_markup=markup)

    async def _cb_expedition_reset_priorities(self, call: InlineCall):
        self._state["expedition_priorities"] = {
            "🎨": 1,
            "🎆": 2,
            "🌀": 3,
            "🔩": 4,
            "📜": 5,
            "☀": 6,
        }
        await call.answer("Приоритеты сброшены")
        await self._cb_expedition_priorities(call)

    async def _cb_expedition_run_now(self, call: InlineCall):
        await call.answer("Запускаю цикл экспедиции...")
        try:
            wait_for = await self._expedition_cycle()
            await call.answer(f"Готово, следующий цикл ~{int(wait_for)} сек.", show_alert=False)
        except Exception as e:
            await call.answer(f"Ошибка: {e}", show_alert=True)
        await self._cb_open_expedition(call)

    async def _cb_exp_pick_art(self, call: InlineCall):
        await self._prompt_expedition_priority(call, "🎨")

    async def _cb_exp_pick_fire(self, call: InlineCall):
        await self._prompt_expedition_priority(call, "🎆")

    async def _cb_exp_pick_swirl(self, call: InlineCall):
        await self._prompt_expedition_priority(call, "🌀")

    async def _cb_exp_pick_gear(self, call: InlineCall):
        await self._prompt_expedition_priority(call, "🔩")

    async def _cb_exp_pick_scroll(self, call: InlineCall):
        await self._prompt_expedition_priority(call, "📜")

    async def _cb_exp_pick_sun(self, call: InlineCall):
        await self._prompt_expedition_priority(call, "☀")

    async def _cb_exp_set_1(self, call: InlineCall):
        await self._set_expedition_priority_from_button(call, 1)

    async def _cb_exp_set_2(self, call: InlineCall):
        await self._set_expedition_priority_from_button(call, 2)

    async def _cb_exp_set_3(self, call: InlineCall):
        await self._set_expedition_priority_from_button(call, 3)

    async def _cb_exp_set_4(self, call: InlineCall):
        await self._set_expedition_priority_from_button(call, 4)

    async def _cb_exp_set_5(self, call: InlineCall):
        await self._set_expedition_priority_from_button(call, 5)

    async def _cb_exp_set_6(self, call: InlineCall):
        await self._set_expedition_priority_from_button(call, 6)

    async def _cb_open_sp(self, call: InlineCall):
        markup = [
            [
                self._bool_button(
                    "sp_enabled",
                    "Авто СП: ON",
                    "Авто СП: OFF",
                    self._cb_toggle_sp,
                )
            ]
        ]

        category_buttons = []
        categories = list(self.SP_CATALOG.keys())
        for i in range(0, len(categories), 2):
            row = []
            for cat in categories[i : i + 2]:
                row.append(
                    {
                        "text": cat,
                        "callback": self._cb_sp_open_category,
                        "args": (cat,),
                        "style": "primary",
                    }
                )
            category_buttons.append(row)

        markup.extend(category_buttons)
        markup.append([{"text": "Ручной чек СП", "callback": self._cb_sp_run_now, "style": "primary"}])
        markup.append([{"text": "◀️ Назад", "callback": self._cb_back_main, "style": "primary"}])

        current = self._state.get("sp_current", {})
        current_text = current.get("title", "не найден")
        time_left = current.get("time_left_text", "неизвестно")
        await call.edit(
            text=(
                "<b>🛍️ СП</b>\n"
                "Выбери категорию и нужный набор.\n"
                "Для каждого набора можно включить автопокупку и задать количество 1..10 или все.\n\n"
                f"Текущий СП: <code>{utils.escape_html(current_text)}</code>\n"
                f"До конца: <code>{utils.escape_html(time_left)}</code>"
            ),
            reply_markup=markup,
        )

    async def _cb_sp_open_category(self, call: InlineCall, category: str):
        items = self.SP_CATALOG.get(category, [])
        selected = self._state.get("sp_selected", {})

        markup = []
        for item in items:
            norm = self._normalize_sp_title(item)
            cfg = selected.get(norm, {"enabled": False, "buy_mode": "all"})
            marker = "ON" if cfg.get("enabled") else "OFF"
            markup.append(
                [
                    {
                        "text": f"{item} [{marker}]",
                        "callback": self._cb_sp_open_item,
                        "args": (category, norm),
                        "style": "primary",
                    }
                ]
            )

        markup.append([{"text": "◀️ К СП", "callback": self._cb_open_sp, "style": "primary"}])
        await call.edit(text=f"<b>{utils.escape_html(category)}</b>\nВыбери набор для настройки.", reply_markup=markup)

    async def _cb_sp_open_item(self, call: InlineCall, category: str, item_title: str):
        selected = self._state.get("sp_selected", {})
        cfg = selected.get(item_title, {"enabled": False, "buy_mode": "all"})
        mode = cfg.get("buy_mode", "all")
        mode_text = "весь лимит" if mode == "all" else f"{mode} шт"

        markup = [
            [
                {
                    "text": "Автопокупка: ON" if cfg.get("enabled") else "Автопокупка: OFF",
                    "callback": self._cb_sp_toggle_item,
                    "args": (category, item_title),
                    "style": "success" if cfg.get("enabled") else "danger",
                }
            ],
            [
                {"text": "1", "callback": self._cb_sp_set_mode, "args": (category, item_title, "1"), "style": "primary"},
                {"text": "2", "callback": self._cb_sp_set_mode, "args": (category, item_title, "2"), "style": "primary"},
                {"text": "3", "callback": self._cb_sp_set_mode, "args": (category, item_title, "3"), "style": "primary"},
                {"text": "4", "callback": self._cb_sp_set_mode, "args": (category, item_title, "4"), "style": "primary"},
                {"text": "5", "callback": self._cb_sp_set_mode, "args": (category, item_title, "5"), "style": "primary"},
            ],
            [
                {"text": "6", "callback": self._cb_sp_set_mode, "args": (category, item_title, "6"), "style": "primary"},
                {"text": "7", "callback": self._cb_sp_set_mode, "args": (category, item_title, "7"), "style": "primary"},
                {"text": "8", "callback": self._cb_sp_set_mode, "args": (category, item_title, "8"), "style": "primary"},
                {"text": "9", "callback": self._cb_sp_set_mode, "args": (category, item_title, "9"), "style": "primary"},
                {"text": "10", "callback": self._cb_sp_set_mode, "args": (category, item_title, "10"), "style": "primary"},
            ],
            [
                {
                    "text": "Все (лимит)",
                    "callback": self._cb_sp_set_mode,
                    "args": (category, item_title, "all"),
                    "style": "success" if mode == "all" else "primary",
                }
            ],
            [{"text": "◀️ К категории", "callback": self._cb_sp_open_category, "args": (category,), "style": "primary"}],
            [{"text": "◀️ К СП", "callback": self._cb_open_sp, "style": "primary"}],
        ]

        await call.edit(
            text=(
                f"<b>{utils.escape_html(item_title)}</b>\n"
                f"Автопокупка: <code>{'ON' if cfg.get('enabled') else 'OFF'}</code>\n"
                f"Покупать за цикл: <code>{utils.escape_html(mode_text)}</code>"
            ),
            reply_markup=markup,
        )

    async def _cb_sp_toggle_item(self, call: InlineCall, category: str, item_title: str):
        selected = self._state.get("sp_selected", {})
        cfg = selected.get(item_title, {"enabled": False, "buy_mode": "all"})
        cfg["enabled"] = not bool(cfg.get("enabled", False))
        selected[item_title] = cfg
        self._state["sp_selected"] = selected
        await call.answer("Сохранено")
        await self._cb_sp_open_item(call, category, item_title)

    async def _cb_sp_set_mode(self, call: InlineCall, category: str, item_title: str, mode: str):
        selected = self._state.get("sp_selected", {})
        cfg = selected.get(item_title, {"enabled": False, "buy_mode": "all"})
        cfg["buy_mode"] = "all" if mode == "all" else max(1, min(10, int(mode)))
        selected[item_title] = cfg
        self._state["sp_selected"] = selected
        await call.answer("Количество сохранено")
        await self._cb_sp_open_item(call, category, item_title)

    async def _cb_sp_run_now(self, call: InlineCall):
        await call.answer("Проверяю СП...")
        try:
            await self._sp_cycle()
            await call.answer("Готово", show_alert=False)
        except Exception as e:
            await call.answer(f"Ошибка: {e}", show_alert=True)
        await self._cb_open_sp(call)

    async def _cb_back_main(self, call: InlineCall):
        await self._render_main_menu(call)

    async def _toggle(self, key: str, call: InlineCall, rerender):
        if not await self._ensure_allowed_call(call):
            return
        self._state[key] = not bool(self._state.get(key, False))
        await call.answer(self.strings("saved"))

        if key == "miners_auto_collect":
            if self._is_enabled("miners_auto_collect"):
                await self._scan_and_schedule_generator("toggle_on")
            else:
                self._cancel_task(self._next_collect_task)
                self._state["generator_next_collect_ts"] = 0

        if key == "sp_enabled" and self._is_enabled("sp_enabled"):
            try:
                delay = await self._sp_cycle()
                self._set_next_run("sp", max(5, int(delay)))
            except Exception:
                logger.exception("Initial SP cycle failed")

        if key == "sp_enabled" and not self._is_enabled("sp_enabled"):
            self._clear_next_run("sp")

        if key in {"drill_auto_mine", "drill_auto_refuel"} and not (
            self._is_enabled("drill_auto_mine") or self._is_enabled("drill_auto_refuel")
        ):
            self._clear_next_run("drill")

        if key == "pet_care_enabled":
            if self._is_enabled("pet_care_enabled"):
                self._set_next_run("pets", 1)
            else:
                self._clear_next_run("pets")

        await rerender(call)

    async def _cb_toggle_mine(self, call: InlineCall):
        await self._toggle("mine_enabled", call, self._cb_back_main)

    async def _cb_toggle_daily(self, call: InlineCall):
        await self._toggle("daily_bonus_enabled", call, self._cb_back_main)

    async def _cb_toggle_promo(self, call: InlineCall):
        await self._toggle("auto_promo_enabled", call, self._cb_back_main)

    async def _cb_toggle_thx(self, call: InlineCall):
        await self._toggle("auto_thx_enabled", call, self._cb_back_main)

    async def _cb_toggle_drill_mine(self, call: InlineCall):
        await self._toggle("drill_auto_mine", call, self._cb_open_drill)

    async def _cb_toggle_drill_refuel(self, call: InlineCall):
        await self._toggle("drill_auto_refuel", call, self._cb_open_drill)

    async def _cb_toggle_banana_luck(self, call: InlineCall):
        await self._toggle("banana_luck", call, self._cb_open_banana)

    async def _cb_toggle_banana_harvest(self, call: InlineCall):
        await self._toggle("banana_harvest", call, self._cb_open_banana)

    async def _cb_toggle_miners_collect(self, call: InlineCall):
        await self._toggle("miners_auto_collect", call, self._cb_open_miners)

    async def _cb_toggle_expedition(self, call: InlineCall):
        await self._toggle("expedition_enabled", call, self._cb_open_expedition)

    async def _cb_toggle_sp(self, call: InlineCall):
        await self._toggle("sp_enabled", call, self._cb_open_sp)

    async def _cb_toggle_pet_care(self, call: InlineCall):
        await self._toggle("pet_care_enabled", call, self._cb_open_pets)

    async def _cb_scan_miners(self, call: InlineCall):
        await call.answer("Сканирую...")
        try:
            await self._scan_and_schedule_generator("manual_scan_inline")
            await call.answer("Готово", show_alert=False)
            await call.edit(
                text=f"<b>🖥️ Майнер</b>\nПока реализован только автосбор энергии.\n\n{self._last_miner_report}",
                reply_markup=[
                    [
                        self._bool_button(
                            "miners_auto_collect",
                            "Автосбор энергии: ON",
                            "Автосбор энергии: OFF",
                            self._cb_toggle_miners_collect,
                        )
                    ],
                    [{"text": "Ручной скан", "callback": self._cb_scan_miners, "style": "primary"}],
                    [{"text": "◀️ Назад", "callback": self._cb_back_main, "style": "primary"}],
                ],
            )
        except Exception as e:
            await call.answer(f"Ошибка: {e}", show_alert=True)