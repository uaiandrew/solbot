# async_trading_engine.py - Асинхронный торговый движок для максимальной производительности
import asyncio
import aiohttp
import logging
import time
import json
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque

from config import FILTERS, TRADE_SETTINGS, COPY_TRADING_SETTINGS, open_positions, copy_positions
from pumpfun_integration import pumpfun_api
from jito_provider import jito_provider
from realtime_monitor import realtime_monitor

class AsyncTradingEngine:
    def __init__(self):
        self.dip_queue = asyncio.Queue()
        self.trade_queue = asyncio.Queue()
        self.copy_queue = asyncio.Queue()
        self.running = False
        self.session = None
        
        # Статистика производительности
        self.stats = {
            'trades_executed': 0,
            'trades_successful': 0,
            'trades_failed': 0,
            'dips_processed': 0,
            'copy_trades_executed': 0,
            'average_execution_time': 0,
            'last_trade_time': None,
            'uptime_start': None
        }
        
        # Кэш для быстрых проверок
        self.token_cache = {}
        self.recent_trades = deque(maxlen=1000)  # Последние 1000 сделок
        self.execution_times = deque(maxlen=100)  # Время исполнения последних 100 сделок
        
        # Лимиты и защиты
        self.position_limits = {
            'max_positions': TRADE_SETTINGS.get('max_open_positions', 10),
            'max_position_size': TRADE_SETTINGS.get('max_position_sol', 1.0),
            'daily_loss_limit': 5.0,  # Максимальные потери в день (SOL)
            'hourly_trade_limit': 50   # Максимум сделок в час
        }
        
        self.daily_stats = {
            'trades_today': 0,
            'pnl_today': 0.0,
            'last_reset': datetime.now().date()
        }
        
    async def initialize(self):
        """Инициализация торгового движка"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            connector=aiohttp.TCPConnector(limit=100, limit_per_host=20)
        )
        
        # Инициализация компонентов
        await pumpfun_api.initialize()
        await jito_provider.initialize()
        await realtime_monitor.initialize()
        
        # Подписка на дипы
        realtime_monitor.subscribe_to_dips(self.handle_dip_signal)
        
        self.stats['uptime_start'] = datetime.now()
        logging.info("🚀 Async Trading Engine initialized")
        
    async def start(self):
        """Запуск всех асинхронных процессов"""
        if self.running:
            logging.warning("Trading engine already running")
            return
            
        self.running = True
        logging.info("⚡ Starting async trading engine...")
        
        # Запуск всех задач параллельно
        tasks = [
            self.dip_processor(),
            self.trade_executor(), 
            self.copy_trade_processor(),
            self.token_scanner(),
            self.position_manager(),
            self.health_monitor(),
            self.performance_tracker(),
            realtime_monitor.start_monitoring()
        ]
        
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as e:
            logging.error(f"Error in trading engine: {e}")
        finally:
            self.running = False
    
    async def handle_dip_signal(self, dip_data: Dict):
        """Обработчик сигнала о дипе от real-time монитора"""
        await self.dip_queue.put(dip_data)
    
    async def dip_processor(self):
        """Обработчик дипов в реальном времени"""
        while self.running:
            try:
                # Ждем дип с коротким таймаутом для быстрой реакции
                dip_data = await asyncio.wait_for(self.dip_queue.get(), timeout=0.1)
                
                start_time = time.time()
                
                # Быстрая проверка фильтров
                if await self.quick_filter_check(dip_data['token_address']):
                    # Создаем торговый ордер
                    trade_order = {
                        'action': 'buy',
                        'token_address': dip_data['token_address'],
                        'amount_sol': TRADE_SETTINGS['trade_amount_sol'],
                        'priority': 'high' if dip_data.get('priority') == 'high' else 'normal',
                        'source': dip_data['source'],
                        'dip_percentage': dip_data['price_change'],
                        'timestamp': time.time(),
                        'trigger': 'dip_detected'
                    }
                    
                    # Добавляем в очередь на исполнение
                    await self.trade_queue.put(trade_order)
                    
                    processing_time = time.time() - start_time
                    logging.info(f"⚡ Dip processed in {processing_time*1000:.1f}ms: {dip_data['token_address']}")
                
                self.stats['dips_processed'] += 1
                self.dip_queue.task_done()
                
            except asyncio.TimeoutError:
                continue  # Нет дипов, продолжаем
            except Exception as e:
                logging.error(f"Error in dip_processor: {e}")
                await asyncio.sleep(0.01)
    
    async def trade_executor(self):
        """Исполнитель торговых ордеров"""
        while self.running:
            try:
                # Ждем торговый ордер
                trade_order = await asyncio.wait_for(self.trade_queue.get(), timeout=1.0)
                
                start_time = time.time()
                
                # Проверяем лимиты перед исполнением
                if not await self.check_trade_limits(trade_order):
                    logging.warning(f"Trade limits exceeded for {trade_order['token_address']}")
                    continue
                
                # Выбираем лучший способ исполнения
                result = None
                if trade_order['source'] == 'pumpfun':
                    # Прямая покупка через Pump.fun (быстрее)
                    result = await self.execute_pumpfun_trade(trade_order)
                else:
                    # Через Jupiter с Jito bundle
                    result = await self.execute_jupiter_with_jito(trade_order)
                
                execution_time = time.time() - start_time
                self.execution_times.append(execution_time)
                
                if result:
                    await self.record_successful_trade(trade_order, result, execution_time)
                    self.stats['trades_successful'] += 1
                    logging.info(f"✅ Trade executed in {execution_time*1000:.1f}ms: {trade_order['token_address']}")
                else:
                    self.stats['trades_failed'] += 1
                    logging.error(f"❌ Trade failed: {trade_order['token_address']}")
                
                self.stats['trades_executed'] += 1
                self.stats['last_trade_time'] = datetime.now()
                self.trade_queue.task_done()
                
            except asyncio.TimeoutError:
                continue  # Нет ордеров, продолжаем
            except Exception as e:
                logging.error(f"Error in trade_executor: {e}")
                await asyncio.sleep(0.1)
    
    async def execute_pumpfun_trade(self, trade_order: Dict) -> Optional[str]:
        """Исполнение сделки через Pump.fun"""
        try:
            if trade_order['action'] == 'buy':
                result = await pumpfun_api.buy_token_direct(
                    trade_order['token_address'],
                    trade_order['amount_sol'],
                    slippage=int(TRADE_SETTINGS.get('slippage_percent', 0.5) * 100)
                )
            else:  # sell
                # Для продажи нужно знать количество токенов
                token_amount = trade_order.get('token_amount', 0)
                if token_amount > 0:
                    result = await pumpfun_api.sell_token_direct(
                        trade_order['token_address'],
                        token_amount
                    )
                else:
                    return None
            
            return result
            
        except Exception as e:
            logging.error(f"Error executing Pump.fun trade: {e}")
            return None
    
    async def execute_jupiter_with_jito(self, trade_order: Dict) -> Optional[str]:
        """Исполнение через Jupiter + Jito"""
        try:
            # Получаем котировку Jupiter
            quote = await self.get_jupiter_quote(
                "So11111111111111111111111111111111111111112",  # SOL
                trade_order['token_address'],
                int(trade_order['amount_sol'] * 10**9)
            )
            
            if not quote:
                return None
            
            # Создаем транзакцию
            swap_tx = await self.create_jupiter_transaction(quote)
            if not swap_tx:
                return None
            
            # Определяем размер tip в зависимости от приоритета
            tip_amount = 20000 if trade_order['priority'] == 'high' else 10000
            
            # Отправляем через Jito
            bundle_id = await jito_provider.send_bundle([swap_tx], tip_lamports=tip_amount)
            return bundle_id
            
        except Exception as e:
            logging.error(f"Error executing Jupiter+Jito trade: {e}")
            return None
    
    async def get_jupiter_quote(self, input_mint: str, output_mint: str, amount: int) -> Optional[Dict]:
        """Получение котировки от Jupiter"""
        try:
            params = {
                "inputMint": input_mint,
                "outputMint": output_mint,
                "amount": str(amount),
                "slippageBps": int(TRADE_SETTINGS.get('slippage_percent', 0.5) * 100)
            }
            
            async with self.session.get(
                "https://quote-api.jup.ag/v6/quote",
                params=params,
                timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                    
        except Exception as e:
            logging.error(f"Error getting Jupiter quote: {e}")
            
        return None
    
    async def create_jupiter_transaction(self, quote: Dict) -> Optional[object]:
        """Создание транзакции Jupiter"""
        try:
            payload = {
                "quoteResponse": quote,
                "userPublicKey": jito_provider.keypair.public_key,
                "wrapAndUnwrapSol": True
            }
            
            async with self.session.post(
                "https://quote-api.jup.ag/v6/swap",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    swap_data = await resp.json()
                    # Здесь нужно десериализовать транзакцию
                    # Возвращаем заглушку для примера
                    return "transaction_object"
                    
        except Exception as e:
            logging.error(f"Error creating Jupiter transaction: {e}")
            
        return None
    
    async def copy_trade_processor(self):
        """Обработчик копитрейдинга"""
        while self.running:
            try:
                copy_order = await asyncio.wait_for(self.copy_queue.get(), timeout=1.0)
                
                # Обработка копирования сделки
                await self.execute_copy_trade(copy_order)
                self.stats['copy_trades_executed'] += 1
                self.copy_queue.task_done()
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logging.error(f"Error in copy_trade_processor: {e}")
                await asyncio.sleep(0.1)
    
    async def execute_copy_trade(self, copy_order: Dict):
        """Исполнение копирования сделки"""
        try:
            # Логика копирования сделки
            logging.info(f"🔄 Executing copy trade: {copy_order}")
            
        except Exception as e:
            logging.error(f"Error executing copy trade: {e}")
    
    async def token_scanner(self):
        """Сканер новых токенов"""
        while self.running:
            try:
                # Параллельное сканирование всех источников
                tasks = [
                    self.scan_pumpfun_tokens(),
                    self.scan_trending_tokens(),
                    self.scan_dexscreener_tokens()
                ]
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Обработка результатов
                new_tokens_found = 0
                for result in results:
                    if isinstance(result, list):
                        new_tokens_found += await self.process_new_tokens(result)
                
                if new_tokens_found > 0:
                    logging.info(f"🔍 Found {new_tokens_found} new tokens")
                
                await asyncio.sleep(5)  # Сканирование каждые 5 секунд
                
            except Exception as e:
                logging.error(f"Error in token_scanner: {e}")
                await asyncio.sleep(10)
    
    async def scan_pumpfun_tokens(self) -> List[Dict]:
        """Сканирование новых токенов Pump.fun"""
        try:
            return await pumpfun_api.get_trending_tokens(50)
        except Exception as e:
            logging.error(f"Error scanning Pump.fun tokens: {e}")
            return []
    
    async def scan_trending_tokens(self) -> List[Dict]:
        """Сканирование трендовых токенов"""
        try:
            # Здесь можно добавить другие источники трендовых токенов
            return []
        except Exception as e:
            logging.error(f"Error scanning trending tokens: {e}")
            return []
    
    async def scan_dexscreener_tokens(self) -> List[Dict]:
        """Сканирование токенов DexScreener"""
        try:
            async with self.session.get(
                "https://api.dexscreener.com/latest/dex/search?q=solana",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get('pairs', [])
        except Exception as e:
            logging.error(f"Error scanning DexScreener tokens: {e}")
            
        return []
    
    async def process_new_tokens(self, tokens: List[Dict]) -> int:
        """Обработка новых токенов"""
        added_count = 0
        
        for token in tokens:
            try:
                token_address = token.get('address') or token.get('baseToken', {}).get('address')
                if not token_address:
                    continue
                
                # Проверяем, не отслеживаем ли уже
                if token_address in FILTERS["tokens_to_monitor"]:
                    continue
                
                # Проверяем лимит токенов
                if len(FILTERS["tokens_to_monitor"]) >= FILTERS["max_tokens"]:
                    break
                
                # Быстрая проверка фильтров
                if await self.quick_filter_check(token_address, token):
                    FILTERS["tokens_to_monitor"].append(token_address)
                    self.token_cache[token_address] = token
                    added_count += 1
                    
                    logging.info(f"➕ Added token: {token.get('symbol', 'UNK')} ({token_address})")
                
            except Exception as e:
                logging.error(f"Error processing token: {e}")
                continue
        
        return added_count
    
    async def quick_filter_check(self, token_address: str, token_data: Optional[Dict] = None) -> bool:
        """Быстрая проверка основных фильтров"""
        try:
            # Проверяем лимиты
            if len(FILTERS["tokens_to_monitor"]) >= FILTERS["max_tokens"]:
                return False
            
            # Если токен уже отслеживается
            if token_address in FILTERS["tokens_to_monitor"]:
                return True
            
            # Получаем данные токена
            if not token_data:
                token_data = self.token_cache.get(token_address)
                if not token_data:
                    # Получаем из API (кэшируем результат)
                    token_data = await pumpfun_api.get_token_metadata(token_address)
                    if token_data:
                        self.token_cache[token_address] = token_data
            
            if not token_data:
                return False
            
            # Быстрые проверки критических фильтров
            volume = token_data.get("volume", 0)
            market_cap = token_data.get("market_cap", 0)
            age_hours = token_data.get("age_hours", 0)
            
            return (
                FILTERS["min_volume"] <= volume <= FILTERS["max_volume"] and
                FILTERS["min_market_cap"] <= market_cap <= FILTERS["max_market_cap"] and
                age_hours <= FILTERS["max_age_hours"]
            )
            
        except Exception as e:
            logging.error(f"Error in quick_filter_check: {e}")
            return False
    
    async def check_trade_limits(self, trade_order: Dict) -> bool:
        """Проверка торговых лимитов"""
        try:
            # Проверяем дневные лимиты
            today = datetime.now().date()
            if self.daily_stats['last_reset'] != today:
                self.daily_stats = {
                    'trades_today': 0,
                    'pnl_today': 0.0,
                    'last_reset': today
                }
            
            # Лимит сделок в день
            if self.daily_stats['trades_today'] >= 200:  # Максимум 200 сделок в день
                return False
            
            # Лимит потерь в день
            if self.daily_stats['pnl_today'] <= -self.position_limits['daily_loss_limit']:
                return False
            
            # Лимит открытых позиций
            if len(open_positions) >= self.position_limits['max_positions']:
                return False
            
            # Лимит размера позиции
            if trade_order['amount_sol'] > self.position_limits['max_position_size']:
                return False
            
            return True
            
        except Exception as e:
            logging.error(f"Error checking trade limits: {e}")
            return False
    
    async def record_successful_trade(self, trade_order: Dict, result: str, execution_time: float):
        """Запись успешной сделки"""
        try:
            token_address = trade_order['token_address']
            
            # Записываем позицию
            if trade_order['action'] == 'buy':
                current_price = await realtime_monitor.get_current_price(token_address)
                open_positions[token_address] = {
                    'buy_price': current_price,
                    'amount': trade_order['amount_sol'],
                    'timestamp': datetime.now(),
                    'tx_id': result,
                    'source': trade_order['source'],
                    'execution_time': execution_time
                }
                
                # Планируем автопродажу
                if TRADE_SETTINGS.get('auto_sell_on_time', True):
                    sell_time = TRADE_SETTINGS.get('sell_time_hours', 24)
                    asyncio.create_task(self.schedule_auto_sell(token_address, sell_time))
            
            # Обновляем статистику
            self.daily_stats['trades_today'] += 1
            self.recent_trades.append({
                'token_address': token_address,
                'action': trade_order['action'],
                'amount': trade_order['amount_sol'],
                'timestamp': time.time(),
                'execution_time': execution_time,
                'tx_id': result
            })
            
        except Exception as e:
            logging.error(f"Error recording trade: {e}")
    
    async def schedule_auto_sell(self, token_address: str, hours: float):
        """Планирование автопродажи"""
        try:
            await asyncio.sleep(hours * 3600)  # Ждем указанное время
            
            if token_address in open_positions:
                # Создаем ордер на продажу
                position = open_positions[token_address]
                sell_order = {
                    'action': 'sell',
                    'token_address': token_address,
                    'token_amount': position['amount'],  # Нужно рассчитать количество токенов
                    'priority': 'normal',
                    'source': position['source'],
                    'trigger': 'auto_sell_time'
                }
                
                await self.trade_queue.put(sell_order)
                logging.info(f"⏰ Scheduled auto-sell for {token_address}")
                
        except Exception as e:
            logging.error(f"Error in auto-sell: {e}")
    
    async def position_manager(self):
        """Менеджер позиций"""
        while self.running:
            try:
                await asyncio.sleep(10)  # Проверяем каждые 10 секунд
                
                current_time = time.time()
                positions_to_close = []
                
                for token_address, position in open_positions.items():
                    # Проверяем стоп-лосс и тейк-профит
                    current_price = await realtime_monitor.get_current_price(token_address)
                    if current_price > 0:
                        pnl_pct = (current_price - position['buy_price']) / position['buy_price']
                        
                        # Стоп-лосс
                        if pnl_pct <= -TRADE_SETTINGS.get('stop_loss_percent', 0.1):
                            positions_to_close.append((token_address, 'stop_loss'))
                        
                        # Тейк-профит
                        elif pnl_pct >= TRADE_SETTINGS.get('take_profit_percent', 0.2):
                            positions_to_close.append((token_address, 'take_profit'))
                
                # Закрываем позиции
                for token_address, reason in positions_to_close:
                    await self.close_position(token_address, reason)
                
            except Exception as e:
                logging.error(f"Error in position_manager: {e}")
                await asyncio.sleep(10)
    
    async def close_position(self, token_address: str, reason: str):
        """Закрытие позиции"""
        try:
            if token_address not in open_positions:
                return
            
            position = open_positions[token_address]
            
            # Создаем ордер на продажу
            sell_order = {
                'action': 'sell',
                'token_address': token_address,
                'token_amount': position['amount'],  # Нужно рассчитать количество токенов
                'priority': 'high' if reason == 'stop_loss' else 'normal',
                'source': position['source'],
                'trigger': reason
            }
            
            await self.trade_queue.put(sell_order)
            logging.info(f"🔒 Closing position {token_address} due to {reason}")
            
        except Exception as e:
            logging.error(f"Error closing position: {e}")
    
    async def health_monitor(self):
        """Монитор здоровья системы"""
        while self.running:
            try:
                await asyncio.sleep(60)  # Проверяем каждую минуту
                
                # Проверяем очереди
                if self.trade_queue.qsize() > 100:
                    logging.warning(f"⚠️ Trade queue overloaded: {self.trade_queue.qsize()}")
                
                if self.dip_queue.qsize() > 50:
                    logging.warning(f"⚠️ Dip queue overloaded: {self.dip_queue.qsize()}")
                
                # Логируем статистику
                logging.info(f"📊 Engine stats: {await self.get_stats()}")
                
            except Exception as e:
                logging.error(f"Error in health_monitor: {e}")
    
    async def performance_tracker(self):
        """Трекер производительности"""
        while self.running:
            try:
                await asyncio.sleep(300)  # Каждые 5 минут
                
                # Обновляем среднее время исполнения
                if self.execution_times:
                    avg_time = sum(self.execution_times) / len(self.execution_times)
                    self.stats['average_execution_time'] = avg_time
                
                # Очищаем старые данные
                current_time = time.time()
                self.recent_trades = deque([
                    trade for trade in self.recent_trades 
                    if current_time - trade['timestamp'] < 3600  # Последний час
                ], maxlen=1000)
                
            except Exception as e:
                logging.error(f"Error in performance_tracker: {e}")
    
    async def get_stats(self) -> Dict:
        """Получение статистики движка"""
        uptime = (datetime.now() - self.stats['uptime_start']).total_seconds() if self.stats['uptime_start'] else 0
        
        return {
            **self.stats,
            'uptime_seconds': uptime,
            'open_positions': len(open_positions),
            'copy_positions': len(copy_positions),
            'trade_queue_size': self.trade_queue.qsize(),
            'dip_queue_size': self.dip_queue.qsize(),
            'copy_queue_size': self.copy_queue.qsize(),
            'success_rate': (self.stats['trades_successful'] / max(self.stats['trades_executed'], 1)) * 100,
            'tokens_monitored': len(FILTERS["tokens_to_monitor"]),
            'daily_trades': self.daily_stats['trades_today'],
            'daily_pnl': self.daily_stats['pnl_today']
        }
    
    async def stop(self):
        """Остановка торгового движка"""
        self.running = False
        
        if self.session:
            await self.session.close()
        
        await pumpfun_api.close()
        await jito_provider.close()
        await realtime_monitor.stop()
        
        logging.info("🛑 Async Trading Engine stopped")

# Глобальный экземпляр для использования в других модулях
trading_engine = AsyncTradingEngine()

# Функции для интеграции
async def start_trading_engine():
    """Запуск торгового движка"""
    await trading_engine.initialize()
    await trading_engine.start()

async def stop_trading_engine():
    """Остановка торгового движка"""
    await trading_engine.stop()

async def get_trading_stats() -> Dict:
    """Получение статистики торговли"""
    return await trading_engine.get_stats()

if __name__ == "__main__":
    # Тестирование модуля
    async def test_engine():
        await trading_engine.initialize()
        
        # Запуск на 60 секунд
        try:
            await asyncio.wait_for(trading_engine.start(), timeout=60)
        except asyncio.TimeoutError:
            print("Test completed")
        
        stats = await trading_engine.get_stats()
        print(f"Final stats: {stats}")
        
        await trading_engine.stop()
    
    asyncio.run(test_engine())
