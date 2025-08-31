# realtime_monitor.py - Real-time мониторинг для быстрой реакции на дипы
import asyncio
import websockets
import json
import logging
import time
import aiohttp
from typing import Dict, Callable, List, Optional
from collections import defaultdict, deque
from datetime import datetime
from config import FILTERS, TRADE_SETTINGS, SOLANA_WS_URL

class RealtimeMonitor:
    def __init__(self):
        self.price_callbacks = defaultdict(list)
        self.connections = {}
        self.price_cache = {}
        self.price_history = defaultdict(lambda: deque(maxlen=100))  # Последние 100 цен
        self.last_update = {}
        self.dip_queue = asyncio.Queue()
        self.running = False
        self.session = None
        
        # Статистика
        self.stats = {
            'messages_processed': 0,
            'dips_detected': 0,
            'price_updates': 0,
            'connection_errors': 0,
            'last_activity': None
        }
        
    async def initialize(self):
        """Инициализация мониторинга"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
        logging.info("🚀 Real-time monitor initialized")
        
    async def start_monitoring(self):
        """Запуск всех WebSocket соединений"""
        if self.running:
            logging.warning("Monitor already running")
            return
            
        self.running = True
        logging.info("📡 Starting real-time monitoring...")
        
        # Запускаем все мониторы параллельно
        tasks = [
            self.monitor_solana_ws(),
            self.monitor_dexscreener_ws(),
            self.monitor_birdeye_ws(),
            self.monitor_pumpfun_ws(),
            self.dip_processor(),
            self.health_checker()
        ]
        
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as e:
            logging.error(f"Error in monitoring tasks: {e}")
        finally:
            self.running = False
    
    async def monitor_solana_ws(self):
        """Мониторинг Solana WebSocket для account updates"""
        while self.running:
            try:
                async with websockets.connect(
                    SOLANA_WS_URL,
                    ping_interval=20,
                    ping_timeout=10,
                    close_timeout=10
                ) as websocket:
                    
                    logging.info("🔗 Connected to Solana WebSocket")
                    
                    # Подписка на изменения аккаунтов токенов
                    subscription_id = 1
                    for token in FILTERS["tokens_to_monitor"]:
                        subscribe_msg = {
                            "jsonrpc": "2.0",
                            "id": subscription_id,
                            "method": "accountSubscribe",
                            "params": [
                                token,
                                {
                                    "encoding": "jsonParsed", 
                                    "commitment": "processed"
                                }
                            ]
                        }
                        await websocket.send(json.dumps(subscribe_msg))
                        subscription_id += 1
                    
                    # Обработка сообщений
                    async for message in websocket:
                        try:
                            data = json.loads(message)
                            if 'params' in data:
                                await self.process_account_update(data['params'])
                                self.stats['messages_processed'] += 1
                                self.stats['last_activity'] = datetime.now()
                        except json.JSONDecodeError:
                            continue
                        except Exception as e:
                            logging.error(f"Error processing Solana message: {e}")
                            
            except Exception as e:
                logging.error(f"Solana WebSocket error: {e}")
                self.stats['connection_errors'] += 1
                if self.running:
                    await asyncio.sleep(5)  # Переподключение через 5 секунд
    
    async def monitor_dexscreener_ws(self):
        """Мониторинг DexScreener WebSocket"""
        while self.running:
            try:
                uri = "wss://io.dexscreener.com/dex/ks/pair/updates/solana"
                async with websockets.connect(
                    uri,
                    ping_interval=20,
                    ping_timeout=10
                ) as websocket:
                    
                    logging.info("🔗 Connected to DexScreener WebSocket")
                    
                    async for message in websocket:
                        try:
                            data = json.loads(message)
                            await self.process_price_update(data, "dexscreener")
                            self.stats['messages_processed'] += 1
                            self.stats['last_activity'] = datetime.now()
                        except:
                            continue
                            
            except Exception as e:
                logging.error(f"DexScreener WebSocket error: {e}")
                self.stats['connection_errors'] += 1
                if self.running:
                    await asyncio.sleep(5)
    
    async def monitor_birdeye_ws(self):
        """Мониторинг Birdeye WebSocket"""
        while self.running:
            try:
                uri = "wss://public-api.birdeye.so/socket"
                async with websockets.connect(
                    uri,
                    ping_interval=20,
                    ping_timeout=10
                ) as websocket:
                    
                    logging.info("🔗 Connected to Birdeye WebSocket")
                    
                    # Подписка на обновления цен
                    subscribe_msg = {
                        "type": "SUBSCRIBE_PRICE",
                        "data": {
                            "chainId": "solana",
                            "addresses": FILTERS["tokens_to_monitor"]
                        }
                    }
                    await websocket.send(json.dumps(subscribe_msg))
                    
                    async for message in websocket:
                        try:
                            data = json.loads(message)
                            if data.get('type') == 'PRICE_DATA':
                                await self.process_birdeye_update(data['data'])
                                self.stats['messages_processed'] += 1
                                self.stats['last_activity'] = datetime.now()
                        except:
                            continue
                            
            except Exception as e:
                logging.error(f"Birdeye WebSocket error: {e}")
                self.stats['connection_errors'] += 1
                if self.running:
                    await asyncio.sleep(5)
    
    async def monitor_pumpfun_ws(self):
        """Мониторинг Pump.fun WebSocket"""
        while self.running:
            try:
                uri = "wss://pumpportal.fun/api/data"
                async with websockets.connect(
                    uri,
                    ping_interval=20,
                    ping_timeout=10
                ) as websocket:
                    
                    logging.info("🔗 Connected to Pump.fun WebSocket")
                    
                    # Подписка на торговые события
                    subscribe_msg = {"method": "subscribeTokenTrade"}
                    await websocket.send(json.dumps(subscribe_msg))
                    
                    async for message in websocket:
                        try:
                            data = json.loads(message)
                            if data.get('type') == 'trade':
                                await self.process_trade_update(data)
                                self.stats['messages_processed'] += 1
                                self.stats['last_activity'] = datetime.now()
                        except:
                            continue
                            
            except Exception as e:
                logging.error(f"Pump.fun WebSocket error: {e}")
                self.stats['connection_errors'] += 1
                if self.running:
                    await asyncio.sleep(5)
    
    async def process_account_update(self, params: Dict):
        """Обработка обновления аккаунта Solana"""
        try:
            result = params.get('result')
            if not result:
                return
                
            # Извлекаем информацию об аккаунте
            account_data = result.get('value', {})
            # Здесь можно добавить логику парсинга данных аккаунта
            # для извлечения информации о цене токена
            
        except Exception as e:
            logging.error(f"Error processing account update: {e}")
    
    async def process_price_update(self, data: Dict, source: str):
        """Обработка обновления цены"""
        try:
            # Извлекаем адрес токена в зависимости от источника
            token_address = None
            new_price = 0
            
            if source == "dexscreener":
                token_address = data.get('tokenAddress') or data.get('baseToken', {}).get('address')
                new_price = float(data.get('priceUsd', 0))
            elif source == "birdeye":
                token_address = data.get('address')
                new_price = float(data.get('price', 0))
            
            if not token_address or new_price <= 0:
                return
            
            # Проверяем, отслеживаем ли мы этот токен
            if token_address not in FILTERS["tokens_to_monitor"]:
                return
            
            # Получаем предыдущую цену
            old_price = self.price_cache.get(token_address, new_price)
            
            # Обновляем кэш и историю
            self.price_cache[token_address] = new_price
            self.price_history[token_address].append({
                'price': new_price,
                'timestamp': time.time(),
                'source': source
            })
            self.last_update[token_address] = time.time()
            self.stats['price_updates'] += 1
            
            # Вычисляем изменение цены
            if old_price > 0:
                price_change = (new_price - old_price) / old_price
                
                # Проверяем на дип
                if price_change <= -TRADE_SETTINGS["dip_threshold"]:
                    await self.trigger_dip_alert(token_address, price_change, new_price, source)
                
                # Вызываем зарегистрированные callbacks
                for callback in self.price_callbacks[token_address]:
                    try:
                        asyncio.create_task(callback(token_address, new_price, price_change))
                    except Exception as e:
                        logging.error(f"Error in price callback: {e}")
            
        except Exception as e:
            logging.error(f"Error processing price update: {e}")
    
    async def process_birdeye_update(self, data: Dict):
        """Обработка обновления от Birdeye"""
        await self.process_price_update(data, "birdeye")
    
    async def process_trade_update(self, data: Dict):
        """Обработка торгового обновления от Pump.fun"""
        try:
            token_address = data.get('mint')
            if not token_address or token_address not in FILTERS["tokens_to_monitor"]:
                return
            
            # Извлекаем информацию о сделке
            is_buy = data.get('is_buy', True)
            sol_amount = float(data.get('sol_amount', 0))
            token_amount = float(data.get('token_amount', 0))
            
            # Рассчитываем цену из сделки
            if token_amount > 0:
                trade_price = sol_amount * 150 / token_amount  # Примерный курс SOL
                
                # Обрабатываем как обновление цены
                price_data = {
                    'address': token_address,
                    'price': trade_price
                }
                await self.process_price_update(price_data, "pumpfun")
            
        except Exception as e:
            logging.error(f"Error processing trade update: {e}")
    
    async def trigger_dip_alert(self, token_address: str, price_change: float, current_price: float, source: str):
        """Триггер алерта о дипе"""
        dip_data = {
            'token_address': token_address,
            'price_change': price_change,
            'current_price': current_price,
            'source': source,
            'timestamp': time.time(),
            'priority': 'high' if abs(price_change) > 0.15 else 'normal'  # Большие дипы = высокий приоритет
        }
        
        # Отправляем в очередь для быстрой обработки
        await self.dip_queue.put(dip_data)
        self.stats['dips_detected'] += 1
        
        logging.info(f"🔥 DIP DETECTED: {token_address} {price_change:.2%} from {source}")
    
    async def dip_processor(self):
        """Обработчик очереди дипов"""
        while self.running:
            try:
                # Ждем дип с таймаутом
                dip_data = await asyncio.wait_for(self.dip_queue.get(), timeout=1.0)
                
                # Быстрая обработка дипа
                await self.handle_dip(dip_data)
                self.dip_queue.task_done()
                
            except asyncio.TimeoutError:
                continue  # Нет дипов, продолжаем
            except Exception as e:
                logging.error(f"Error in dip processor: {e}")
                await asyncio.sleep(0.1)
    
    async def handle_dip(self, dip_data: Dict):
        """Обработка обнаруженного дипа"""
        try:
            token_address = dip_data['token_address']
            price_change = dip_data['price_change']
            
            # Дополнительная проверка - не слишком ли старый дип?
            age = time.time() - dip_data['timestamp']
            if age > 5:  # Дип старше 5 секунд - игнорируем
                logging.warning(f"Ignoring old dip: {token_address} (age: {age:.1f}s)")
                return
            
            # Проверяем, не купили ли мы уже этот токен недавно
            if await self.recently_traded(token_address):
                logging.info(f"Recently traded {token_address}, skipping")
                return
            
            # Отправляем сигнал о дипе всем подписчикам
            for callback in self.price_callbacks.get('dip_detected', []):
                try:
                    asyncio.create_task(callback(dip_data))
                except Exception as e:
                    logging.error(f"Error in dip callback: {e}")
            
            logging.info(f"⚡ Processed dip: {token_address} {price_change:.2%}")
            
        except Exception as e:
            logging.error(f"Error handling dip: {e}")
    
    async def recently_traded(self, token_address: str) -> bool:
        """Проверка, торговали ли мы этим токеном недавно"""
        # Здесь можно добавить логику проверки недавних сделок
        # Пока возвращаем False
        return False
    
    async def health_checker(self):
        """Проверка здоровья системы мониторинга"""
        while self.running:
            try:
                await asyncio.sleep(30)  # Проверяем каждые 30 секунд
                
                current_time = time.time()
                
                # Проверяем активность
                if self.stats['last_activity']:
                    last_activity_age = current_time - self.stats['last_activity'].timestamp()
                    if last_activity_age > 60:  # Нет активности больше минуты
                        logging.warning(f"⚠️ No activity for {last_activity_age:.0f} seconds")
                
                # Логируем статистику
                logging.info(f"📊 Monitor stats: {self.stats}")
                
            except Exception as e:
                logging.error(f"Error in health checker: {e}")
    
    def subscribe_to_token(self, token_address: str, callback: Callable):
        """Подписка на обновления токена"""
        self.price_callbacks[token_address].append(callback)
        logging.info(f"📝 Subscribed to {token_address}")
    
    def subscribe_to_dips(self, callback: Callable):
        """Подписка на обнаружение дипов"""
        self.price_callbacks['dip_detected'].append(callback)
        logging.info("📝 Subscribed to dip detection")
    
    async def get_current_price(self, token_address: str) -> float:
        """Получение текущей цены из кэша"""
        return self.price_cache.get(token_address, 0.0)
    
    async def get_price_history(self, token_address: str, limit: int = 10) -> List[Dict]:
        """Получение истории цен"""
        history = list(self.price_history.get(token_address, []))
        return history[-limit:] if history else []
    
    async def get_stats(self) -> Dict:
        """Получение статистики мониторинга"""
        return {
            **self.stats,
            'tokens_monitored': len(FILTERS["tokens_to_monitor"]),
            'price_cache_size': len(self.price_cache),
            'dip_queue_size': self.dip_queue.qsize(),
            'running': self.running
        }
    
    async def stop(self):
        """Остановка мониторинга"""
        self.running = False
        if self.session:
            await self.session.close()
        logging.info("🛑 Real-time monitor stopped")

# Глобальный экземпляр для использования в других модулях
realtime_monitor = RealtimeMonitor()

# Функции для интеграции
async def start_realtime_monitoring():
    """Запуск real-time мониторинга"""
    await realtime_monitor.initialize()
    await realtime_monitor.start_monitoring()

async def subscribe_to_token_updates(token_address: str, callback: Callable):
    """Подписка на обновления токена"""
    realtime_monitor.subscribe_to_token(token_address, callback)

async def subscribe_to_dip_alerts(callback: Callable):
    """Подписка на алерты о дипах"""
    realtime_monitor.subscribe_to_dips(callback)

async def get_current_token_price(token_address: str) -> float:
    """Получение текущей цены токена"""
    return await realtime_monitor.get_current_price(token_address)

if __name__ == "__main__":
    # Тестирование модуля
    async def test_monitor():
        await realtime_monitor.initialize()
        
        # Тест подписки на дипы
        async def dip_handler(dip_data):
            print(f"DIP: {dip_data}")
        
        realtime_monitor.subscribe_to_dips(dip_handler)
        
        # Запуск мониторинга на 30 секунд
        try:
            await asyncio.wait_for(realtime_monitor.start_monitoring(), timeout=30)
        except asyncio.TimeoutError:
            print("Test completed")
        
        await realtime_monitor.stop()
    
    asyncio.run(test_monitor())
