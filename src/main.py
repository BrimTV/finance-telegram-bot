import asyncio
import logging
import sys
import re
from os import getenv

from aiogram import Bot, Dispatcher, F, types
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.client.default import DefaultBotProperties
from dotenv import load_dotenv

from database import init_db, add_user, get_categories, add_transaction, get_stats, add_category

load_dotenv()

TOKEN = getenv("TELEGRAM_BOT_TOKEN")

# States for FSM
class ExpenseStates(StatesGroup):
    waiting_for_category = State()
    waiting_for_category_name = State()

dp = Dispatcher()

def get_main_keyboard():
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="📊 Статистика (30 дней)", callback_data="stats"))
    builder.add(InlineKeyboardButton(text="📁 Новая категория", callback_data="new_category"))
    builder.adjust(1)
    return builder.as_markup()

@dp.message(CommandStart())
async def cmd_start(message: Message):
    add_user(message.from_user.id, message.from_user.username)
    await message.answer(
        f"Привет, {message.from_user.full_name}! Я Finance Bot.\n\n"
        "**Как пользоваться:**\n"
        "Просто напиши мне, на что потратил и сколько, например:\n"
        "`кофе 300` или `такси 1000`",
        reply_markup=get_main_keyboard(),
        parse_mode=ParseMode.MARKDOWN
    )

@dp.message(F.text)
async def process_text_input(message: Message, state: FSMContext):
    # Regex to catch "text 123" or "123 text" or just "123"
    # Pattern: words and numbers, with mandatory numbers at the end or beginning
    match = re.search(r"(.+?)\s+(\d+(?:[.,]\d+)?)$", message.text.strip())
    if not match:
        # Check if it's just a number
        match = re.search(r"^(\d+(?:[.,]\d+)?)$", message.text.strip())
        if match:
            amount = float(match.group(1).replace(',', '.'))
            description = "Расход"
        else:
            # Check if number is at the beginning "300 кофе"
            match = re.search(r"^(\d+(?:[.,]\d+)?)\s+(.+)$", message.text.strip())
            if match:
                amount = float(match.group(1).replace(',', '.'))
                description = match.group(2)
            else:
                return # Ignore other text or show help

    if match and not (message.text.startswith('/') or await state.get_state()):
        if 'amount' not in locals():
            try:
                description = match.group(1).strip()
                amount = float(match.group(2).replace(',', '.'))
            except (ValueError, IndexError):
                return

        await state.update_data(amount=amount, description=description)
        
        # Show categories
        categories = get_categories(message.from_user.id)
        builder = InlineKeyboardBuilder()
        for cat_id, name in categories:
            builder.add(InlineKeyboardButton(text=name, callback_data=f"cat_{cat_id}"))
        builder.adjust(2)
        
        await message.answer(
            f"💰 {amount} руб. на *{description}*\nВыберите категорию:", 
            reply_markup=builder.as_markup(),
            parse_mode=ParseMode.MARKDOWN
        )
        await state.set_state(ExpenseStates.waiting_for_category)

@dp.callback_query(ExpenseStates.waiting_for_category, F.data.startswith("cat_"))
async def process_category(callback: CallbackQuery, state: FSMContext):
    category_id = int(callback.data.split("_")[1])
    data = await state.get_data()
    amount = data['amount']
    description = data.get('description', '')
    
    add_transaction(callback.from_user.id, amount, category_id, description)
    
    await callback.message.edit_text(
        f"✅ Записано: {amount} руб. ({description})",
        reply_markup=get_main_keyboard()
    )
    await state.clear()
    await callback.answer()

@dp.callback_query(F.data == "stats")
async def show_stats(callback: CallbackQuery):
    stats = get_stats(callback.from_user.id)
    if not stats:
        await callback.message.answer("За последние 30 дней расходов не найдено.", reply_markup=get_main_keyboard())
    else:
        text = "📊 Расходы за 30 дней:\n\n"
        total = 0
        for name, amount in stats:
            text += f"{name}: {amount:.2f} руб.\n"
            total += amount
        text += f"\n💰 Итого: {total:.2f} руб."
        await callback.message.answer(text, reply_markup=get_main_keyboard())
    await callback.answer()

@dp.callback_query(F.data == "new_category")
async def start_new_category(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("Введите название новой категории (можно с эмодзи):")
    await state.set_state(ExpenseStates.waiting_for_category_name)
    await callback.answer()

@dp.message(ExpenseStates.waiting_for_category_name)
async def process_new_category(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("Название слишком короткое. Попробуйте еще раз.")
        return
        
    if add_category(message.from_user.id, name):
        await message.answer(f"✅ Категория '{name}' добавлена!", reply_markup=get_main_keyboard())
        await state.clear()
    else:
        await message.answer("Такая категория уже существует.")

async def main() -> None:
    init_db()
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())
