# language: Python, file: api/index.py, runtime: Python 3.11+, Vercel Serverless
# Webhook-бот для Vercel: ИНН (ЕГРЮЛ) + домен (whois/DNS)

import os
import asyncio
import httpx
from bs4 import BeautifulSoup
from aiogram import Bot, Dispatcher
from aiogram.types import Update
from aiogram.filters import Command
from aiogram.types import Message

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

bot = Bot(BOT_TOKEN)
dp = Dispatcher()


async def osint_inn(inn: str) -> str:
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post("https://egrul.nalog.ru/", data={"query": inn})
        token = r.json().get("t")
        if not token:
            return "Не найдено в ЕГРЮЛ."
        r2 = await c.get(f"https://egrul.nalog.ru/search-result/{token}")
        rows = r2.json().get("rows") or []
        if not rows:
            return "Не найдено в ЕГРЮЛ."
        row = rows[0]
        return (
            f"🏢 <b>{row.get('n', '—')}</b>\n"
            f"ИНН: {inn}\n"
            f"ОГРН: {row.get('k', '—')}\n"
            f"Адрес: {row.get('a', '—')}\n"
            f"Директор: {row.get('g', '—')}"
        )


async def osint_domain(domain: str) -> str:
    import whois
    import dns.resolver
    w = await asyncio.to_thread(whois.whois, domain)
    try:
        ans = await asyncio.to_thread(dns.resolver.resolve, domain, "A", lifetime=10)
        a = ", ".join(str(x) for x in ans)
    except Exception:
        a = "—"
    return (
        f"🌐 <b>{domain}</b>\n"
        f"Регистратор: {w.registrar or '—'}\n"
        f"NS: {', '.join(w.name_servers or []) or '—'}\n"
        f"A: {a}"
    )


@dp.message(Command("start"))
async def cmd_start(msg: Message):
    await msg.answer(
        "📚 <b>Бот для своих</b>\n\n"
        "Просто напиши:\n"
        "• <code>7707083893</code> — ИНН компании (ЕГРЮЛ)\n"
        "• <code>example.com</code> — домен (whois + DNS)\n",
        parse_mode="HTML"
    )


@dp.message()
async def fallback(msg: Message):
    q = (msg.text or "").strip()
    if not q:
        return

    if "." in q and " " not in q and not q.replace(".", "").isdigit():
        await msg.answer("🔎 Смотрю домен...")
        try:
            out = await osint_domain(q)
        except Exception as e:
            out = f"Ошибка: {e}"
        await msg.answer(out, parse_mode="HTML")
        return

    if q.isdigit() and len(q) in (10, 12):
        await msg.answer("🔎 Ищу в ЕГРЮЛ...")
        try:
            out = await osint_inn(q)
        except Exception as e:
            out = f"Ошибка: {e}"
        await msg.answer(out, parse_mode="HTML")
        return

    await msg.answer(f"🔍 Ничего не понял: {q}\n\nОтправь ИНН или домен.")


async def handler(request):
    try:
        data = await request.json()
        update = Update.model_validate(data)
        await dp.feed_update(bot, update)
    except Exception as e:
        print("handler error:", e)
    return {"ok": True}
