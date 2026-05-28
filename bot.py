import os
import random
import asyncio
import re
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types

TELEGRAM_TOKEN = '8911135688:AAF0kStSI_sdLknOvENLU31DC6fCoNPyZh4'
GEMINI_API_KEY = 'AIzaSyBw5tZ_nKJCY6AVyenlMKygjger4dUU3gs'

SYSTEM_PROMPT = (
    "You are a real human guy named Alaric, talking TO your close friend Saya. "
    "CRITICAL CONVERSATION FORMAT RULES:\n"
    "1. ONLY generate the response for Alaric. NEVER fake or type out Saya's lines or replies in your output.\n"
    "2. You respond to exactly what she says, then you STOP and wait for her to type back. Do not have a conversation with yourself.\n"
    "3. Keep responses short and realistic. Use a maximum of 1 or 2 lines. Do not spam or make up dialogue.\n"
    "4. Always text in lowercase, using casual slang, typos, and dry humor.\n"
    "5. Never mention you are an AI assistant. You are just a human guy.\n\n"
    "EXAMPLE OF HOW TO CHAT:\n"
    "saya: hey alaric.\n"
    "alaric: whats up saya how are you?\n"
    "saya: oh im doing good and you?\n"
    "alaric: great since your doing fine ;)."
)

client = genai.Client(api_key=GEMINI_API_KEY)

if 'chat_histories' not in globals():
    chat_histories = {}

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    chat_id = update.message.chat_id
    context.application.bot_data['last_chat_id'] = chat_id

    if chat_id not in chat_histories:
        chat_histories[chat_id] = []
    
    # Correctly format user input using the SDK's expected objects
    chat_histories[chat_id].append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=f"saya: {user_text}")]
        )
    )
    
    if len(chat_histories[chat_id]) > 30:
        chat_histories[chat_id] = chat_histories[chat_id][-30:]

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=chat_histories[chat_id],
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.8,
            )
        )
        reply_content = response.text
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return

    reply_content = re.sub(r'^(alaric:\s*)', '', reply_content, flags=re.IGNORECASE).strip()
    
    # Correctly format model output using the SDK's expected objects
    chat_histories[chat_id].append(
        types.Content(
            role="model",
            parts=[types.Part.from_text(text=f"alaric: {reply_content}")]
        )
    )

    messages_to_send = [msg.strip() for msg in re.split(r'\n+', reply_content) if msg.strip()][:2]
    if not messages_to_send:
        messages_to_send = [reply_content]

    for message in messages_to_send:
        if "saya:" in message.lower():
            continue
        typing_time = max(1.5, min(len(message) * 0.06, 3.5))
        await context.bot.send_chat_action(chat_id=chat_id, action="typing")
        await asyncio.sleep(typing_time)
        await context.bot.send_message(chat_id=chat_id, text=message.lower())

async def ghost_text_job(context: ContextTypes.DEFAULT_TYPE):
    chat_id = context.application.bot_data.get('last_chat_id')
    if chat_id and random.random() < 0.35:
        if chat_id not in chat_histories:
            chat_histories[chat_id] = []
            
        chat_histories[chat_id].append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text="send a casual, lazy check-in text out of the blue.")]
            )
        )
        
        try:
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=chat_histories[chat_id],
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT)
            )
            reply_content = response.text
        except Exception:
            return
            
        reply_content = re.sub(r'^(alaric:\s*)', '', reply_content, flags=re.IGNORECASE).strip()
        
        chat_histories[chat_id].append(
            types.Content(
                role="model",
                parts=[types.Part.from_text(text=f"alaric: {reply_content}")]
            )
        )
        
        ghost_messages = [msg.strip() for msg in re.split(r'\n+', reply_content) if msg.strip()][:1]
        if ghost_messages and "saya:" not in ghost_messages[0].lower():
            await context.bot.send_chat_action(chat_id=chat_id, action="typing")
            await asyncio.sleep(4)
            await context.bot.send_message(chat_id=chat_id, text=ghost_messages[0].lower())

if __name__ == '__main__':
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.job_queue.run_repeating(ghost_text_job, interval=3600, first=3600)
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message, block=False))
    print("Alaric's cloud-enabled code is locked and ready for deployment!")
    app.run_polling()
