import os
import asyncio
import httpx
from aiogram import Bot, Dispatcher
from aiogram.types import Update

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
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


async def process(msg):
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
    if q.startswith("/start"):
        await msg.answer("📚 Отправь ИНН или домен.")
        return
    await msg.answer(f"🔍 Ничего не понял: {q}")


@dp.message()
async def on_message(msg):
    await process(msg)


async def _handle(data: dict):
    update = Update.model_validate(data)
    await dp.feed_update(bot, update)


def handler(request):
    try:
        data = asyncio.run(request.json())
        asyncio.run(_handle(data))
    except Exception as e:
        print("handler error:", e)
    return {"ok": True}
