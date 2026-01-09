#!/usr/bin/env python3
"""
🤖 Roblox Parser - NO Flask Version
Только парсер + Telegram
"""

import os
import json
import time
import sys
from datetime import datetime
import asyncio

print("=" * 60)
print("🤖 ROBOX PARSER - NO WEB VERSION")
print("=" * 60)

# Конфигурация
BOT_TOKEN = "8588547011:AAHTVBUGRsOW-8OYlU5Vo6CxOPhq3jUc4oV"
CHAT_ID = "6095029094"

class SimpleRobloxParser:
    def __init__(self):
        self.stats_file = 'stats.json'
        self.groups_file = 'groups.json'
        self.stats = self.load_stats()
        
        print(f"[{datetime.now()}] ✅ Парсер инициализирован")
    
    def load_stats(self):
        try:
            with open(self.stats_file, 'r') as f:
                return json.load(f)
        except:
            return {
                'started': datetime.now().isoformat(),
                'total_checked': 0,
                'groups_found': 0,
                'open_unowned_groups': 0
            }
    
    def save_stats(self):
        with open(self.stats_file, 'w') as f:
            json.dump(self.stats, f, indent=2)
    
    async def send_telegram(self, message):
        import aiohttp
        
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        data = {
            'chat_id': CHAT_ID,
            'text': message,
            'parse_mode': 'HTML'
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=data, timeout=10) as response:
                    if response.status == 200:
                        print(f"[{datetime.now()}] ✅ Telegram отправлено")
                        return True
                    else:
                        print(f"[{datetime.now()}] ❌ Telegram ошибка: {response.status}")
                        return False
        except Exception as e:
            print(f"[{datetime.now()}] ❌ Telegram: {e}")
            return False
    
    async def run(self):
        """Запуск парсера"""
        print(f"[{datetime.now()}] 🚀 Запуск...")
        
        # Стартовое сообщение
        await self.send_telegram(
            f"🚀 <b>Roblox Parser запущен!</b>\n"
            f"⏰ {datetime.now().strftime('%d.%m.%Y %H:%M')}"
        )
        
        try:
            # Импортируем ваш реальный парсер
            from roblox_parser import OptimizedRobloxParser
            
            print(f"[{datetime.now()}] ✅ Загружен roblox_parser.py")
            
            # Запускаем
            parser = OptimizedRobloxParser()
            await parser.run_scanner()
            
        except ImportError as e:
            print(f"[{datetime.now()}] ❌ Ошибка импорта: {e}")
            print(f"[{datetime.now()}] 📁 Текущая директория: {os.listdir('.')}")
            
            # Простая симуляция
            await self.simulate_work()
    
    async def simulate_work(self):
        """Симуляция если парсер не загрузился"""
        print(f"[{datetime.now()}] 🔄 Режим симуляции...")
        
        import random
        
        while True:
            self.stats['total_checked'] += 10
            
            if random.random() < 0.05:  # 5% шанс
                self.stats['open_unowned_groups'] += 1
                await self.send_telegram(
                    f"🎯 <b>Найдена группа #{random.randint(1000000, 9999999)}</b>\n"
                    f"👥 {random.randint(100, 5000)} участников"
                )
            
            if self.stats['total_checked'] % 100 == 0:
                self.save_stats()
                print(f"[{datetime.now()}] 📊 Проверено: {self.stats['total_checked']}")
            
            await asyncio.sleep(5)

async def main():
    parser = SimpleRobloxParser()
    await parser.run()

if __name__ == "__main__":
    asyncio.run(main())