import asyncio
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext

import database as db

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- СОСТОЯНИЯ ---
class AddProduct(StatesGroup):
    name = State()
    price = State()
    stock = State()
    photo = State()

class EditStock(StatesGroup):
    amount = State()

class OrderProduct(StatesGroup):
    quantity = State()

# --- СТАРТ ---

# --- ОБНОВЛЕННЫЙ СТАРТ (БЕЗ ВЫВОДА ID) ---
@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    db.add_user(message.from_user.id, message.from_user.full_name)
    
    kb = InlineKeyboardBuilder()
    kb.row(types.InlineKeyboardButton(text="🛍 Перейти к товарам", callback_data="catalog"))
    
    if message.from_user.id == ADMIN_ID:
        kb.row(types.InlineKeyboardButton(text="⚙️ Добавить товар", callback_data="admin_add"))
    
    # Мы убрали строку с выводом ID, теперь только приветствие
    await message.answer(f"Привет, {message.from_user.first_name}! Добро пожаловать в Muras Time. Выберите действие:", 
                         reply_markup=kb.as_markup())

# --- ОБНОВЛЕННЫЙ ЗАКАЗ (БЕЗ ВЫВОДА ID КЛИЕНТА) ---
@dp.message(OrderProduct.quantity)
async def process_order_quantity(message: types.Message, state: FSMContext):
    try:
        quantity = int(message.text)
        if quantity <= 0:
            await message.answer("Введите число больше 0!")
            return
            
        data = await state.get_data()
        if quantity > data['p_stock']:
            await message.answer(f"Недостаточно товара! В наличии только {data['p_stock']} шт.")
            return

        db.update_stock(data['p_id'], -quantity)
        
        await message.answer(f"✅ Успешно! Вы забронировали <b>{quantity} шт.</b> товара <b>{data['p_name']}</b>.\nМенеджер свяжется с вами.", parse_mode="HTML")
        
        # Уведомление админу без лишних ID
        user = message.from_user
        username = f"@{user.username}" if user.username else "нет никнейма"
        admin_text = (
            f"🔔 <b>НОВЫЙ ЗАКАЗ!</b>\n\n"
            f"📦 Товар: {data['p_name']}\n"
            f"🔢 Количество: {quantity} шт.\n"
            f"👤 Клиент: {user.full_name} ({username})"
        )
        await bot.send_message(ADMIN_ID, admin_text, parse_mode="HTML")
        await state.clear()

    except ValueError:
        await message.answer("Пожалуйста, введите число!")

# --- КАТАЛОГ ---
@dp.callback_query(F.data == "catalog")
async def show_catalog(callback: types.CallbackQuery):
    products = db.get_products()
    kb = InlineKeyboardBuilder()
    if not products:
        text = "Список товаров пуст."
    else:
        text = "Выберите интересующий товар:"
        for p in products:
            kb.row(types.InlineKeyboardButton(text=f"📦 {p[1]}", callback_data=f"view_{p[0]}"))
    kb.row(types.InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="start_menu"))

    if callback.message.photo:
        await callback.message.delete()
        await callback.message.answer(text, reply_markup=kb.as_markup())
    else:
        await callback.message.edit_text(text, reply_markup=kb.as_markup())

# --- КАРТОЧКА ТОВАРА ---
@dp.callback_query(F.data.startswith("view_"))
async def view_product(callback: types.CallbackQuery):
    p_id = callback.data.split("_")[1]
    p = db.get_product_details(p_id)

    text = (
        f"🏷 <b>Название:</b> {p[1]}\n"
        f"💰 <b>Цена:</b> {p[2]}\n"
        f"🔢 <b>В наличии:</b> {p[3]} шт."
    )
    
    kb = InlineKeyboardBuilder()
    if p[3] > 0:
        kb.row(types.InlineKeyboardButton(text="✅ Забронировать", callback_data=f"order_{p[0]}"))
    else:
        text += "\n\n❌ <i>Нет в наличии</i>"
    
    if callback.from_user.id == ADMIN_ID:
        kb.row(
            types.InlineKeyboardButton(text="➕ Добавить", callback_data=f"stock_plus_{p[0]}"),
            types.InlineKeyboardButton(text="➖ Отнять", callback_data=f"stock_minus_{p[0]}")
        )
        kb.row(types.InlineKeyboardButton(text="🗑 Удалить товар", callback_data=f"delete_{p[0]}"))
    
    kb.row(types.InlineKeyboardButton(text="⬅️ К списку", callback_data="catalog"))

    await callback.message.delete() 
    await callback.message.answer_photo(p[4], caption=text, reply_markup=kb.as_markup(), parse_mode="HTML")

# --- ЛОГИКА БРОНИРОВАНИЯ (С ВЫБОРОМ КОЛИЧЕСТВА) ---
@dp.callback_query(F.data.startswith("order_"))
async def start_order(callback: types.CallbackQuery, state: FSMContext):
    p_id = callback.data.split("_")[1]
    p = db.get_product_details(p_id)
    
    await state.update_data(p_id=p_id, p_name=p[1], p_stock=p[3])
    await callback.message.answer(f"Сколько штук <b>{p[1]}</b> вы хотите забронировать?\n(Доступно: {p[3]} шт.)", parse_mode="HTML")
    await state.set_state(OrderProduct.quantity)

@dp.message(OrderProduct.quantity)
async def process_order_quantity(message: types.Message, state: FSMContext):
    try:
        quantity = int(message.text)
        if quantity <= 0:
            await message.answer("Введите число больше 0!")
            return
            
        data = await state.get_data()
        if quantity > data['p_stock']:
            await message.answer(f"Недостаточно товара! В наличии только {data['p_stock']} шт.")
            return

        # 1. Отнимаем из базы
        db.update_stock(data['p_id'], -quantity)
        
        # 2. Уведомляем пользователя
        await message.answer(f"✅ Успешно! Вы забронировали <b>{quantity} шт.</b> товара <b>{data['p_name']}</b>.\nМенеджер свяжется с вами.", parse_mode="HTML")
        
        # 3. Уведомляем админа
        user = message.from_user
        username = f"@{user.username}" if user.username else "нет никнейма"
        admin_text = (
            f"🔔 <b>НОВЫЙ ЗАКАЗ!</b>\n\n"
            f"📦 Товар: {data['p_name']}\n"
            f"🔢 Количество: {quantity} шт.\n"
            f"👤 Клиент: {user.full_name} ({username})\n"
            f"🆔 ID: <code>{user.id}</code>"
        )
        await bot.send_message(ADMIN_ID, admin_text, parse_mode="HTML")
        await state.clear()

    except ValueError:
        await message.answer("Пожалуйста, введите число!")

# --- ЛОГИКА ИЗМЕНЕНИЯ ОСТАТКА (АДМИН) ---
@dp.callback_query(F.data.startswith("stock_"))
async def stock_edit_start(callback: types.CallbackQuery, state: FSMContext):
    action = callback.data.split("_")[1]
    p_id = callback.data.split("_")[2]
    await state.update_data(p_id=p_id, action=action)
    msg = "Сколько штук добавить?" if action == "plus" else "Сколько штук отнять?"
    await callback.message.answer(msg)
    await state.set_state(EditStock.amount)

@dp.message(EditStock.amount)
async def stock_edit_finish(message: types.Message, state: FSMContext):
    try:
        amount = int(message.text)
        data = await state.get_data()
        if data['action'] == "minus": amount = -amount
        db.update_stock(data['p_id'], amount)
        await message.answer("✅ База обновлена!")
        await state.clear()
    except ValueError:
        await message.answer("Введите число!")

# --- УДАЛЕНИЕ, МЕНЮ И ДОБАВЛЕНИЕ (БЕЗ ИЗМЕНЕНИЙ) ---
@dp.callback_query(F.data.startswith("delete_"))
async def delete_item(callback: types.CallbackQuery):
    db.delete_product(callback.data.split("_")[1])
    await callback.answer("Удалено!"); await show_catalog(callback)

@dp.callback_query(F.data == "start_menu")
async def back_to_start(callback: types.CallbackQuery):
    await callback.message.delete(); await cmd_start(callback.message)

@dp.callback_query(F.data == "admin_add")
async def admin_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Название:"); await state.set_state(AddProduct.name)

@dp.message(AddProduct.name)
async def add_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text); await message.answer("Цена:"); await state.set_state(AddProduct.price)

@dp.message(AddProduct.price)
async def add_price(message: types.Message, state: FSMContext):
    await state.update_data(price=message.text); await message.answer("Остаток:"); await state.set_state(AddProduct.stock)

@dp.message(AddProduct.stock)
async def add_stock(message: types.Message, state: FSMContext):
    await state.update_data(stock=int(message.text)); await message.answer("Фото:"); await state.set_state(AddProduct.photo)

@dp.message(AddProduct.photo, F.photo)
async def add_photo(message: types.Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    data = await state.get_data()
    db.add_product(data['name'], data['price'], data['stock'], photo_id)
    await message.answer("✅ Товар добавлен!"); await state.clear()

async def main():
    db.init_db(); print("Бот запущен!"); await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())