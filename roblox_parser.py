#!/usr/bin/env python3
"""
Оптимизированный парсер Roblox групп - ТОЛЬКО ОТКРЫТЫЕ ГРУППЫ
Парсит группы без владельца, которые открыты для вступления
"""

import aiohttp
import asyncio
import json
import os
import random
from datetime import datetime
from collections import defaultdict

# ================= НАСТРОЙКИ =================
# Настройки по умолчанию (можно переопределить извне)
try:
    import config
    YOUR_TELEGRAM_ID = getattr(config, 'TELEGRAM_CHAT_ID', "6095029094")
    BOT_TOKEN = getattr(config, 'TELEGRAM_BOT_TOKEN', "8588547011:AAHTVBUGRsOW-8OYlU5Vo6CxOPhq3jUc4oV")
    START_ID = getattr(config, 'START_ID', 1)
    END_ID = getattr(config, 'END_ID', None)
    SCAN_STRATEGY = getattr(config, 'SCAN_STRATEGY', "smart")
    PROXY_MODE = getattr(config, 'PROXY_MODE', "rotate")
    BATCH_SIZE = getattr(config, 'BATCH_SIZE', 30)
    CHECK_DELAY = getattr(config, 'CHECK_DELAY', 0.15)
    ONLY_OPEN_GROUPS = getattr(config, 'ONLY_OPEN_GROUPS', True)
    ONLY_UNOWNED = getattr(config, 'ONLY_UNOWNED', True)
    MIN_MEMBERS = getattr(config, 'MIN_MEMBERS', 0)
except:
    # Значения по умолчанию
    YOUR_TELEGRAM_ID = "6095029094"
    BOT_TOKEN = "8588547011:AAHTVBUGRsOW-8OYlU5Vo6CxOPhq3jUc4oV"
    START_ID = 1
    END_ID = None
    SCAN_STRATEGY = "smart"
    PROXY_MODE = "rotate"
    BATCH_SIZE = 30
    CHECK_DELAY = 0.15
    ONLY_OPEN_GROUPS = True
    ONLY_UNOWNED = True
    MIN_MEMBERS = 0
# ===========================================
class OptimizedRobloxParser:
    def __init__(self):
        self.proxies = self.load_proxies()
        self.session = None
        self.active_zones = set()  # Зоны, где найдены группы
        self.checked_zones = set() # Проверенные зоны
        self.results_file = "open_groups_found.json"
        self.stats_file = "scan_stats_open.json"
        
        self.stats = {
            'total_checked': 0,
            'groups_found': 0,
            'open_groups_found': 0,
            'unowned_groups_found': 0,
            'zones_scanned': 0,
            'active_zones': 0,
            'start_time': None,
            'current_strategy': SCAN_STRATEGY,
            'last_zone_start': START_ID,
            'zone_size': self.get_zone_size(),
            'filters': {
                'only_open': ONLY_OPEN_GROUPS,
                'only_unowned': ONLY_UNOWNED,
                'min_members': MIN_MEMBERS
            }
        }
        
        self.running = True
        self.proxy_index = 0
    
    def get_zone_size(self):
        """Определяет размер зоны в зависимости от стратегии"""
        strategies = {
            'fast': 100,    # Быстрое сканирование
            'smart': 50,    # Умное сканирование  
            'deep': 25      # Глубокое сканирование
        }
        return strategies.get(SCAN_STRATEGY, 50)
    
    def load_proxies(self):
        """Загружает прокси"""
        proxies = []
        try:
            with open('proxy.txt', 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and ':' in line:
                        parts = line.split(':')
                        if len(parts) == 4:
                            ip, port, user, password = parts
                            proxy_url = f"http://{user}:{password}@{ip}:{port}"
                            proxies.append(proxy_url)
            print(f"✅ Загружено {len(proxies)} прокси")
            return proxies
        except:
            return []
    
    def get_next_proxy(self):
        """Получает следующий прокси"""
        if not self.proxies or PROXY_MODE == "none":
            return None
        
        if PROXY_MODE == "rotate":
            proxy = self.proxies[self.proxy_index]
            self.proxy_index = (self.proxy_index + 1) % len(self.proxies)
            return proxy
        else:
            return random.choice(self.proxies)
    
    async def send_telegram(self, text):
        """Отправляет сообщение в Telegram"""
        if not self.session:
            return False
            
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        data = {
            'chat_id': YOUR_TELEGRAM_ID,
            'text': text,
            'parse_mode': 'HTML',
            'disable_web_page_preview': True
        }
        
        try:
            async with self.session.post(url, json=data, timeout=5) as response:
                return response.status == 200
        except:
            return False
    
    async def check_group(self, group_id):
        """Проверка группы с фильтрацией"""
        url = f"https://groups.roblox.com/v1/groups/{group_id}"
        proxy = self.get_next_proxy()
        
        try:
            timeout = aiohttp.ClientTimeout(total=8)
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/json'
            }
            
            async with self.session.get(
                url,
                proxy=proxy,
                timeout=timeout,
                headers=headers
            ) as response:
                
                if response.status != 200:
                    return {'status': response.status, 'data': None}
                
                data = await response.json()
                
                # Проверяем условия фильтрации
                passes_filters = True
                filter_details = []
                
                # Проверка на открытость группы
                is_open = data.get('publicEntryAllowed', False)
                if ONLY_OPEN_GROUPS and not is_open:
                    passes_filters = False
                    filter_details.append("закрытая")
                
                # Проверка на наличие владельца
                owner = data.get('owner')
                is_unowned = False
                
                if not owner or owner is None:
                    is_unowned = True
                elif isinstance(owner, dict):
                    username = owner.get('username', '')
                    display_name = owner.get('displayName', '')
                    if 'No one' in username or 'No one' in display_name:
                        is_unowned = True
                
                if ONLY_UNOWNED and not is_unowned:
                    passes_filters = False
                    filter_details.append("есть владелец")
                
                # Проверка минимального количества участников
                members = data.get('memberCount', 0)
                if members < MIN_MEMBERS:
                    passes_filters = False
                    filter_details.append(f"мало участников ({members} < {MIN_MEMBERS})")
                
                # Если группа проходит все фильтры
                if passes_filters:
                    group_info = {
                        'id': group_id,
                        'name': data.get('name', f'Group_{group_id}'),
                        'description': data.get('description', '')[:150],
                        'members': members,
                        'created': data.get('created', ''),
                        'premium': data.get('isPremium', False),
                        'open': is_open,
                        'unowned': is_unowned,
                        'owner': owner if not is_unowned else "No one",
                        'shout': data.get('shout', None),
                        'group_uri': f"https://roblox.com/groups/{group_id}",
                        'api_data': data  # Полные данные для анализа
                    }
                    
                    # Статистика по фильтрам
                    stats_updates = {}
                    if is_open:
                        stats_updates['open'] = True
                    if is_unowned:
                        stats_updates['unowned'] = True
                    
                    return {
                        'status': 200,
                        'passes_filters': True,
                        'filter_details': filter_details,
                        'data': group_info,
                        'stats': stats_updates
                    }
                else:
                    return {
                        'status': 200,
                        'passes_filters': False,
                        'filter_details': filter_details,
                        'data': data
                    }
                    
        except Exception as e:
            return {'status': 'error', 'error': str(e), 'passes_filters': False}
    
    async def scan_zone_fast(self, zone_start, zone_end):
        """Быстрое сканирование зоны - проверяем каждые N групп"""
        step = 10  # Проверяем каждую 10-ю группу
        sample_ids = list(range(zone_start, min(zone_end, zone_start + 500), step))
        
        if not sample_ids:
            return False, []
        
        tasks = []
        for group_id in sample_ids:
            tasks.append(self.check_group(group_id))
        
        results = await asyncio.gather(*tasks)
        
        found_groups = []
        zone_has_valid_groups = False
        
        for i, result in enumerate(results):
            group_id = sample_ids[i]
            
            if result.get('status') == 200 and result.get('passes_filters'):
                zone_has_valid_groups = True
                found_groups.append(result['data'])
                
                # Обновляем статистику
                if result['data']['open']:
                    self.stats['open_groups_found'] += 1
                if result['data']['unowned']:
                    self.stats['unowned_groups_found'] += 1
                
                # Сохраняем сразу
                await self.save_found_group(result['data'])
                
                # Отправляем уведомление
                group = result['data']
                message = (
                    f"⚡ <b>Найдена открытая группа #{group_id}</b>\n\n"
                    f"🏷️ {group['name']}\n"
                    f"👥 {group['members']} участников\n"
                    f"🔓 {'Открытая' if group['open'] else 'Закрытая'}\n"
                    f"👑 {'Без владельца' if group['unowned'] else 'Есть владелец'}\n"
                    f"🔗 https://roblox.com/groups/{group_id}"
                )
                await self.send_telegram(message)
        
        return zone_has_valid_groups, found_groups
    
    async def scan_zone_deep(self, zone_start, zone_end):
        """Глубокое сканирование зоны - проверяем ВСЕ группы"""
        zone_size = zone_end - zone_start
        all_ids = list(range(zone_start, zone_end))
        
        found_groups = []
        
        # Разбиваем на батчи
        for batch_start in range(0, zone_size, BATCH_SIZE):
            if not self.running:
                break
                
            batch_end = min(batch_start + BATCH_SIZE, zone_size)
            batch_ids = all_ids[batch_start:batch_end]
            
            tasks = []
            for group_id in batch_ids:
                tasks.append(self.check_group(group_id))
            
            batch_results = await asyncio.gather(*tasks)
            
            for i, result in enumerate(batch_results):
                group_id = batch_ids[i]
                
                if result.get('status') == 200 and result.get('passes_filters'):
                    found_groups.append(result['data'])
                    
                    # Обновляем статистику
                    if result['data']['open']:
                        self.stats['open_groups_found'] += 1
                    if result['data']['unowned']:
                        self.stats['unowned_groups_found'] += 1
                    
                    # Сохраняем
                    await self.save_found_group(result['data'])
                    
                    # Отправляем уведомление
                    group = result['data']
                    message = (
                        f"🔍 <b>Глубокая проверка: #{group_id}</b>\n\n"
                        f"🏷️ {group['name']}\n"
                        f"👥 {group['members']} участников\n"
                        f"🔓 {'Открытая' if group['open'] else 'Закрытая'}\n"
                        f"👑 {'Без владельца' if group['unowned'] else 'Есть владелец'}\n"
                        f"🔗 https://roblox.com/groups/{group_id}"
                    )
                    await self.send_telegram(message)
            
            # Небольшая задержка между батчами
            await asyncio.sleep(CHECK_DELAY)
        
        return len(found_groups) > 0, found_groups
    
    async def scan_zone_smart(self, zone_start, zone_end):
        """Умное сканирование зоны - адаптивный подход"""
        # Сначала быстрая проверка
        has_groups, fast_found = await self.scan_zone_fast(zone_start, zone_end)
        
        # Если в зоне есть подходящие группы - делаем глубокую проверку
        if has_groups:
            print(f"🎯 Зона {zone_start}-{zone_end} активна, углубляюсь...")
            _, deep_found = await self.scan_zone_deep(zone_start, zone_end)
            return True, fast_found + deep_found
        
        return False, fast_found
    
    async def save_found_group(self, group_data):
        """Сохраняет найденную группу"""
        try:
            groups = []
            if os.path.exists(self.results_file):
                with open(self.results_file, 'r') as f:
                    groups = json.load(f)
            
            # Добавляем метаданные
            group_data['found_at'] = datetime.now().isoformat()
            group_data['scan_strategy'] = SCAN_STRATEGY
            group_data['filters_applied'] = {
                'only_open': ONLY_OPEN_GROUPS,
                'only_unowned': ONLY_UNOWNED,
                'min_members': MIN_MEMBERS
            }
            
            # Проверяем дубликаты
            if not any(g['id'] == group_data['id'] for g in groups):
                groups.append(group_data)
            
            # Сохраняем
            with open(self.results_file, 'w') as f:
                json.dump(groups, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            print(f"⚠️ Ошибка сохранения: {e}")
    
    async def run_scanner(self):
        """Основной цикл сканирования"""
        print("=" * 60)
        print("🚀 ПАРСЕР ОТКРЫТЫХ ГРУПП ROBLOX")
        print("=" * 60)
        print(f"📊 Стратегия: {SCAN_STRATEGY}")
        print(f"📊 Размер зоны: {self.stats['zone_size']}")
        print(f"📊 Прокси: {len(self.proxies)} ({PROXY_MODE})")
        print(f"🔧 Фильтры:")
        print(f"   • Только открытые: {ONLY_OPEN_GROUPS}")
        print(f"   • Только без владельца: {ONLY_UNOWNED}")
        print(f"   • Минимум участников: {MIN_MEMBERS}")
        print("=" * 60)
        
        # Инициализируем сессию
        connector = aiohttp.TCPConnector(limit=30, ssl=False)
        timeout = aiohttp.ClientTimeout(total=15)
        
        async with aiohttp.ClientSession(
            connector=connector,
            timeout=timeout
        ) as session:
            self.session = session
            
            # Стартовое сообщение
            filter_text = ""
            if ONLY_OPEN_GROUPS:
                filter_text += "🔓 Только открытые\n"
            if ONLY_UNOWNED:
                filter_text += "👑 Только без владельца\n"
            if MIN_MEMBERS > 0:
                filter_text += f"👥 Минимум {MIN_MEMBERS} участников\n"
            
            await self.send_telegram(
                f"🚀 <b>Парсер открытых групп запущен</b>\n\n"
                f"Стратегия: <code>{SCAN_STRATEGY}</code>\n"
                f"Прокси: {len(self.proxies)}\n"
                f"Фильтры:\n{filter_text}"
                f"Начало: {datetime.now().strftime('%H:%M:%S')}"
            )
            
            self.stats['start_time'] = datetime.now()
            current_zone = START_ID
            
            try:
                while self.running:
                    # Определяем границы зоны
                    zone_start = current_zone
                    zone_end = zone_start + self.stats['zone_size']
                    
                    if END_ID and zone_start > END_ID:
                        print("🏁 Достигнут конечный ID")
                        break
                    
                    print(f"\n📡 Сканирую зону: {zone_start:,} - {zone_end:,}")
                    self.stats['zones_scanned'] += 1
                    
                    # Выбираем метод сканирования
                    if SCAN_STRATEGY == 'fast':
                        zone_active, found = await self.scan_zone_fast(zone_start, zone_end)
                    elif SCAN_STRATEGY == 'deep':
                        zone_active, found = await self.scan_zone_deep(zone_start, zone_end)
                    else:  # smart
                        zone_active, found = await self.scan_zone_smart(zone_start, zone_end)
                    
                    # Обновляем статистику
                    if zone_active:
                        self.stats['active_zones'] += 1
                        self.active_zones.add((zone_start, zone_end))
                        print(f"✅ Зона активна! Найдено подходящих групп: {len(found)}")
                    
                    self.stats['total_checked'] += self.stats['zone_size']
                    self.stats['groups_found'] += len(found)
                    
                    # Статистика каждые 10 зон
                    if self.stats['zones_scanned'] % 10 == 0:
                        await self.print_stats()
                    
                    # Переходим к следующей зоне
                    current_zone = zone_end
                    
                    # Короткая пауза между зонами
                    await asyncio.sleep(0.5)
                    
            except KeyboardInterrupt:
                print("\n⏹️ Остановка...")
            finally:
                await self.finalize()
    
    async def print_stats(self):
        """Выводит статистику"""
        elapsed = datetime.now() - self.stats['start_time']
        hours = elapsed.total_seconds() / 3600
        
        speed = self.stats['total_checked'] / hours if hours > 0 else 0
        efficiency = (self.stats['groups_found'] / max(1, self.stats['total_checked'])) * 100
        
        stats_text = (
            f"\n📈 <b>СТАТИСТИКА СКАНИРОВАНИЯ</b>\n\n"
            f"• Проверено: {self.stats['total_checked']:,} групп\n"
            f"• Найдено: {self.stats['groups_found']} групп\n"
            f"• Из них открытых: {self.stats['open_groups_found']}\n"
            f"• Из них без владельца: {self.stats['unowned_groups_found']}\n"
            f"• Активных зон: {self.stats['active_zones']}/{self.stats['zones_scanned']}\n"
            f"• Эффективность: {efficiency:.2f}%\n"
            f"• Скорость: {speed:,.0f} групп/час\n"
            f"• Время: {str(elapsed).split('.')[0]}\n\n"
            f"<i>Фильтры: {'Открытые' if ONLY_OPEN_GROUPS else 'Все'} | "
            f"{'Без владельца' if ONLY_UNOWNED else 'Все'} | "
            f"Мин. {MIN_MEMBERS} участ.</i>"
        )
        
        print(stats_text.replace('<b>', '').replace('</b>', '').replace('<i>', '').replace('</i>', ''))
        await self.send_telegram(stats_text)
    
    async def finalize(self):
        """Завершение работы"""
        elapsed = datetime.now() - self.stats['start_time']
        
        # Сохраняем статистику
        final_stats = {
            **self.stats,
            'end_time': datetime.now().isoformat(),
            'total_duration': str(elapsed),
            'active_zones_list': list(self.active_zones)
        }
        
        with open(self.stats_file, 'w') as f:
            json.dump(final_stats, f, indent=2)
        
        # Финальное сообщение
        final_msg = (
            f"🏁 <b>СКАНИРОВАНИЕ ЗАВЕРШЕНО</b>\n\n"
            f"📊 <b>Итоги:</b>\n"
            f"• Проверено: {self.stats['total_checked']:,} групп\n"
            f"• Найдено подходящих: {self.stats['groups_found']} групп\n"
            f"• Открытых: {self.stats['open_groups_found']}\n"
            f"• Без владельца: {self.stats['unowned_groups_found']}\n"
            f"• Активных зон: {self.stats['active_zones']}\n"
            f"• Время работы: {str(elapsed).split('.')[0]}\n\n"
            f"🔧 <b>Фильтры:</b>\n"
            f"• Только открытые: {ONLY_OPEN_GROUPS}\n"
            f"• Только без владельца: {ONLY_UNOWNED}\n"
            f"• Минимум участников: {MIN_MEMBERS}\n\n"
            f"📁 <b>Результаты:</b>\n"
            f"• {self.results_file} - найденные группы\n"
            f"• {self.stats_file} - статистика сканирования"
        )
        
        print("\n" + "=" * 60)
        print("🏁 РАБОТА ЗАВЕРШЕНА")
        print("=" * 60)
        print(f"✓ Групп найдено: {self.stats['groups_found']}")
        print(f"✓ Открытых групп: {self.stats['open_groups_found']}")
        print(f"✓ Групп без владельца: {self.stats['unowned_groups_found']}")
        print(f"✓ Файл с группами: {self.results_file}")
        print(f"✓ Статистика: {self.stats_file}")
        print("=" * 60)
        
        await self.send_telegram(final_msg)

async def main():
    parser = OptimizedRobloxParser()
    await parser.run_scanner()

if __name__ == "__main__":
    print("🤖 Парсер открытых групп Roblox")
    print("🔓 Ищет только открытые группы для вступления")
    print("⏸️ Ctrl+C для остановки\n")
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Завершение работы")