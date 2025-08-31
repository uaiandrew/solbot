# План оптимизации Solana Trading Bot - Детальная техническая реализация

## 🚀 ФАЗА 1: КРИТИЧЕСКИЕ УЛУЧШЕНИЯ РЕЗУЛЬТАТИВНОСТИ (1-2 недели)

### 1.1 Интеграция Pump.fun API

**Цель:** Доступ к новейшим токенам за 1-5 секунд после листинга

**Техническая реализация:**

```python
# pumpfun_integration.py
import aiohttp
import asyncio
import websockets
from typing import Dict, List, Optional

class PumpFunAPI:
    def __init__(self):
        self.base_url = "https://pumpportal.fun/api"
        self.ws_url = "wss://pumpportal.fun/api/data"
        self.session = None
        
    async def initialize(self):
        self.session = aiohttp.ClientSession()
        
    async def get_new_tokens_stream(self):
        """Real-time поток новых токенов"""
        async with websockets.connect(self.ws_url) as websocket:
            await websocket.send(json.dumps({
                "method": "subscribeNewTokens"
            }))
            
            async for message in websocket:
                data = json.loads(message)
                if data.get('type') == 'new_token':
                    yield self.parse_token_data(data)
    
    async def buy_token_direct(self, mint: str, sol_amount: float, slippage: int = 10):
        """Прямая покупка через Pump.fun (быстрее Jupiter)"""
        payload = {
            "publicKey": PUBLIC_KEY,
            "action": "buy", 
            "mint": mint,
            "amount": sol_amount,
            "denominatedInSol": "true",
            "slippage": slippage,
            "priorityFee": 0.001,  # Высокий приоритет
            "pool": "pump"
        }
        
        async with self.session.post(f"{self.base_url}/trade", json=payload) as resp:
            if resp.status == 200:
                result = await resp.json()
                return result.get('txid')
            return None
    
    async def get_token_metadata(self, mint: str) -> Dict:
        """Получение метаданных токена"""
        async with self.session.get(f"{self.base_url}/tokens/{mint}") as resp:
            if resp.status == 200:
                return await resp.json()
            return {}
    
    def parse_token_data(self, raw_data: Dict) -> Dict:
        """Парсинг данных токена в стандартный формат"""
        return {
            "address": raw_data.get("mint"),
            "name": raw_data.get("name"),
            "symbol": raw_data.get("symbol"),
            "price": float(raw_data.get("usd_market_cap", 0)) / float(raw_data.get("total_supply", 1)),
            "market_cap": float(raw_data.get("usd_market_cap", 0)),
            "liquidity": float(raw_data.get("virtual_sol_reserves", 0)) * 150,  # Примерный курс SOL
            "created_timestamp": raw_data.get("created_timestamp"),
            "dev_bought": float(raw_data.get("king_of_the_hill_timestamp", 0)) > 0,
            "bonding_curve_progress": float(raw_data.get("progress", 0)),
            "source": "pumpfun"
        }
```

### 1.2 Jito интеграция для MEV защиты

**Цель:** 90%+ успешность транзакций, исполнение <2 секунд

```python
# jito_provider.py
import asyncio
import aiohttp
from solana.transaction import Transaction
from solana.keypair import Keypair
from solana.system_program import transfer, TransferParams
from solana.publickey import PublicKey

class JitoProvider:
    def __init__(self):
        self.jito_endpoints = [
            "https://mainnet.block-engine.jito.wtf",
            "https://amsterdam.mainnet.block-engine.jito.wtf", 
            "https://frankfurt.mainnet.block-engine.jito.wtf",
            "https://ny.mainnet.block-engine.jito.wtf",
            "https://tokyo.mainnet.block-engine.jito.wtf"
        ]
        
        self.tip_accounts = [
            "96gYZGLnJYVFmbjzopPSU6QiEV5fGqZNyN9nmNhvrZU5",
            "HFqU5x63VTqvQss8hp11i4wVV8bD44PvwucfZ2bU7gRe", 
            "Cw8CFyM9FkoMi7K7Crf6HNQqf4uEMzpKw6QNghXLvLkY",
            "ADaUMid9yfUytqMBgopwjb2DTLSokTSzL1zt6iGPaS49",
            "DfXygSm4jCyNCybVYYK6DwvWqjKee8pbDmJGcLWNDXjh",
            "ADuUkR4vqLUMWXxW9gh6D6L8pMSawimctcNZ5pGwDcEt",
            "DttWaMuVvTiduZRnguLF7jNxTgiMBZ1hyAumKUiL2KRL",
            "3AVi9Tg9Uo68tJfuvoKvqKNWKkC5wPdSSdeBnizKZ6jT"
        ]
        
    async def send_bundle(self, transactions: List[Transaction], tip_lamports: int = 10000) -> Optional[str]:
        """Отправка bundle с tip транзакцией"""
        
        # Добавляем tip транзакцию
        tip_account = random.choice(self.tip_accounts)
        tip_tx = Transaction()
        tip_tx.add(transfer(TransferParams(
            from_pubkey=keypair.public_key,
            to_pubkey=PublicKey(tip_account),
            lamports=tip_lamports
        )))
        
        # Подписываем все транзакции
        all_transactions = transactions + [tip_tx]
        for tx in all_transactions:
            tx.sign(keypair)
        
        # Создаем bundle
        bundle = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "sendBundle",
            "params": [[tx.serialize().hex() for tx in all_transactions]]
        }
        
        # Отправляем на все эндпоинты параллельно
        tasks = []
        for endpoint in self.jito_endpoints:
            tasks.append(self._send_to_endpoint(endpoint, bundle))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Возвращаем первый успешный результат
        for result in results:
            if isinstance(result, dict) and result.get('result'):
                return result['result']
        
        return None
    
    async def _send_to_endpoint(self, endpoint: str, bundle: Dict) -> Dict:
        """Отправка bundle на конкретный эндпоинт"""
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{endpoint}/api/v1/bundles",
                json=bundle,
                headers={"Content-Type": "application/json"}
            ) as resp:
                return await resp.json()
    
    async def get_bundle_status(self, bundle_id: str) -> Dict:
        """Проверка статуса bundle"""
        for endpoint in self.jito_endpoints:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(f"{endpoint}/api/v1/bundles/{bundle_id}") as resp:
                        if resp.status == 200:
                            return await resp.json()
            except:
                continue
        return {}
```

### 1.3 Real-time WebSocket мониторинг

**Цель:** Реакция на дипы за 100-500ms

```python
# realtime_monitor.py
import asyncio
import websockets
import json
from typing import Dict, Callable, List
from collections import defaultdict
import time

class RealtimeMonitor:
    def __init__(self):
        self.price_callbacks = defaultdict(list)
        self.connections = {}
        self.price_cache = {}
        self.last_update = {}
        
    async def start_monitoring(self):
        """Запуск всех WebSocket соединений"""
        tasks = [
            self.monitor_solana_ws(),
            self.monitor_dexscreener_ws(),
            self.monitor_birdeye_ws(),
            self.monitor_pumpfun_ws()
        ]
        await asyncio.gather(*tasks)
    
    async def monitor_solana_ws(self):
        """Мониторинг Solana WebSocket для account updates"""
        uri = "wss://api.mainnet-beta.solana.com"
        
        async with websockets.connect(uri) as websocket:
            # Подписка на изменения аккаунтов токенов
            for token in FILTERS["tokens_to_monitor"]:
                subscribe_msg = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "accountSubscribe",
                    "params": [
                        token,
                        {"encoding": "jsonParsed", "commitment": "processed"}
                    ]
                }
                await websocket.send(json.dumps(subscribe_msg))
            
            async for message in websocket:
                data = json.loads(message)
                if 'params' in data:
                    await self.process_account_update(data['params'])
    
    async def monitor_dexscreener_ws(self):
        """Мониторинг DexScreener WebSocket"""
        uri = "wss://io.dexscreener.com/dex/ks/pair/updates/solana"
        
        async with websockets.connect(uri) as websocket:
            async for message in websocket:
                data = json.loads(message)
                await self.process_price_update(data, "dexscreener")
    
    async def monitor_pumpfun_ws(self):
        """Мониторинг Pump.fun WebSocket"""
        uri = "wss://pumpportal.fun/api/data"
        
        async with websockets.connect(uri) as websocket:
            subscribe_msg = {"method": "subscribeTokenTrade"}
            await websocket.send(json.dumps(subscribe_msg))
            
            async for message in websocket:
                data = json.loads(message)
                if data.get('type') == 'trade':
                    await self.process_trade_update(data)
    
    async def process_price_update(self, data: Dict, source: str):
        """Обработка обновления цены"""
        token_address = data.get('tokenAddress') or data.get('baseToken', {}).get('address')
        if not token_address:
            return
            
        new_price = float(data.get('priceUsd', 0))
        if new_price <= 0:
            return
        
        old_price = self.price_cache.get(token_address, new_price)
        self.price_cache[token_address] = new_price
        self.last_update[token_address] = time.time()
        
        # Вычисляем изменение цены
        price_change = (new_price - old_price) / old_price if old_price > 0 else 0
        
        # Проверяем на дип
        if price_change <= -TRADE_SETTINGS["dip_threshold"]:
            await self.trigger_dip_alert(token_address, price_change, new_price, source)
        
        # Вызываем зарегистрированные callbacks
        for callback in self.price_callbacks[token_address]:
            asyncio.create_task(callback(token_address, new_price, price_change))
    
    async def trigger_dip_alert(self, token_address: str, price_change: float, current_price: float, source: str):
        """Триггер алерта о дипе"""
        dip_data = {
            'token_address': token_address,
            'price_change': price_change,
            'current_price': current_price,
            'source': source,
            'timestamp': time.time()
        }
        
        # Отправляем в очередь для быстрой обработки
        await self.dip_queue.put(dip_data)
        
        logging.info(f"🔥 DIP DETECTED: {token_address} {price_change:.2%} from {source}")
    
    def subscribe_to_token(self, token_address: str, callback: Callable):
        """Подписка на обновления токена"""
        self.price_callbacks[token_address].append(callback)
    
    async def get_current_price(self, token_address: str) -> float:
        """Получение текущей цены из кэша"""
        return self.price_cache.get(token_address, 0.0)
```

### 1.4 Асинхронная архитектура

**Цель:** 10x увеличение производительности

```python
# async_trading_engine.py
import asyncio
from asyncio import Queue
import aiohttp
from typing import Dict, List
import logging

class AsyncTradingEngine:
    def __init__(self):
        self.dip_queue = Queue()
        self.trade_queue = Queue()
        self.copy_queue = Queue()
        self.monitor = RealtimeMonitor()
        self.pumpfun = PumpFunAPI()
        self.jito = JitoProvider()
        self.running = False
        
    async def start(self):
        """Запуск всех асинхронных процессов"""
        self.running = True
        
        # Инициализация компонентов
        await self.pumpfun.initialize()
        await self.monitor.start_monitoring()
        
        # Запуск всех задач параллельно
        tasks = [
            self.dip_processor(),
            self.trade_executor(), 
            self.copy_trade_processor(),
            self.token_scanner(),
            self.position_manager(),
            self.health_monitor()
        ]
        
        await asyncio.gather(*tasks)
    
    async def dip_processor(self):
        """Обработчик дипов в реальном времени"""
        while self.running:
            try:
                dip_data = await self.dip_queue.get()
                
                # Быстрая проверка фильтров
                if await self.quick_filter_check(dip_data['token_address']):
                    # Добавляем в очередь на покупку
                    trade_order = {
                        'action': 'buy',
                        'token_address': dip_data['token_address'],
                        'amount_sol': TRADE_SETTINGS['trade_amount_sol'],
                        'priority': 'high',
                        'source': dip_data['source'],
                        'dip_percentage': dip_data['price_change']
                    }
                    await self.trade_queue.put(trade_order)
                    
                self.dip_queue.task_done()
                
            except Exception as e:
                logging.error(f"Error in dip_processor: {e}")
                await asyncio.sleep(0.1)
    
    async def trade_executor(self):
        """Исполнитель торговых ордеров"""
        while self.running:
            try:
                trade_order = await self.trade_queue.get()
                
                # Выбираем лучший способ исполнения
                if trade_order['source'] == 'pumpfun':
                    # Прямая покупка через Pump.fun (быстрее)
                    result = await self.pumpfun.buy_token_direct(
                        trade_order['token_address'],
                        trade_order['amount_sol']
                    )
                else:
                    # Через Jupiter с Jito bundle
                    result = await self.execute_jupiter_with_jito(trade_order)
                
                if result:
                    await self.record_trade(trade_order, result)
                    logging.info(f"✅ Trade executed: {trade_order['token_address']}")
                
                self.trade_queue.task_done()
                
            except Exception as e:
                logging.error(f"Error in trade_executor: {e}")
                await asyncio.sleep(0.1)
    
    async def token_scanner(self):
        """Сканер новых токенов"""
        while self.running:
            try:
                # Параллельное сканирование всех источников
                tasks = [
                    self.scan_pumpfun_tokens(),
                    self.scan_dexscreener_tokens(),
                    self.scan_birdeye_tokens()
                ]
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Обработка результатов
                for result in results:
                    if isinstance(result, list):
                        await self.process_new_tokens(result)
                
                await asyncio.sleep(1)  # Сканирование каждую секунду
                
            except Exception as e:
                logging.error(f"Error in token_scanner: {e}")
                await asyncio.sleep(5)
    
    async def quick_filter_check(self, token_address: str) -> bool:
        """Быстрая проверка основных фильтров"""
        # Проверяем только критические фильтры для скорости
        if len(FILTERS["tokens_to_monitor"]) >= FILTERS["max_tokens"]:
            return False
            
        if token_address in FILTERS["tokens_to_monitor"]:
            return True
            
        # Получаем базовые данные из кэша
        cached_data = await self.get_cached_token_data(token_address)
        if not cached_data:
            return False
            
        # Быстрые проверки
        return (
            FILTERS["min_volume"] <= cached_data.get("volume", 0) <= FILTERS["max_volume"] and
            FILTERS["min_market_cap"] <= cached_data.get("market_cap", 0) <= FILTERS["max_market_cap"] and
            cached_data.get("age_hours", 0) <= FILTERS["max_age_hours"]
        )
    
    async def execute_jupiter_with_jito(self, trade_order: Dict) -> Optional[str]:
        """Исполнение через Jupiter + Jito"""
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
        
        # Отправляем через Jito
        bundle_id = await self.jito.send_bundle([swap_tx], tip_lamports=20000)
        return bundle_id
```

---

## 🎯 ФАЗА 2: УЛУЧШЕНИЕ КОПИТРЕЙДИНГА И РАСШИРЕНИЕ API (2-3 недели)

### 2.1 Продвинутый копитрейдинг с мемпул мониторингом

```python
# advanced_copy_trading.py
import asyncio
import websockets
import json
from solana.rpc.websocket_api import connect
from solana.rpc.commitment import Processed
import random

class AdvancedCopyTrading:
    def __init__(self):
        self.target_wallets = COPY_TRADING_SETTINGS["target_wallets"]
        self.mempool_transactions = {}
        self.copied_transactions = set()
        
    async def start_mempool_monitoring(self):
        """Мониторинг мемпула для раннего обнаружения транзакций"""
        async with connect("wss://api.mainnet-beta.solana.com") as websocket:
            # Подписка на логи для каждого целевого кошелька
            for wallet in self.target_wallets:
                await websocket.logs_subscribe(
                    filter_={"mentions": [wallet]},
                    commitment=Processed
                )
            
            async for notification in websocket:
                await self.process_mempool_transaction(notification)
    
    async def process_mempool_transaction(self, notification):
        """Обработка транзакции из мемпула"""
        try:
            signature = notification.value.signature
            logs = notification.value.logs
            
            # Парсим транзакцию для определения типа операции
            trade_info = await self.parse_trade_from_logs(logs, signature)
            
            if trade_info and signature not in self.copied_transactions:
                # Копируем транзакцию с задержкой
                await self.copy_transaction_fast(trade_info, signature)
                self.copied_transactions.add(signature)
                
        except Exception as e:
            logging.error(f"Error processing mempool transaction: {e}")
    
    async def parse_trade_from_logs(self, logs: List[str], signature: str) -> Optional[Dict]:
        """Парсинг логов для извлечения информации о сделке"""
        trade_info = {
            'signature': signature,
            'type': None,
            'token_address': None,
            'amount_sol': 0,
            'wallet': None
        }
        
        for log in logs:
            # Jupiter swap detection
            if "Program log: Instruction: Route" in log:
                trade_info['type'] = 'jupiter_swap'
                
            # Raydium swap detection  
            elif "Program log: ray_log: " in log:
                trade_info['type'] = 'raydium_swap'
                
            # Pump.fun detection
            elif "Program log: BuyShares" in log or "Program log: SellShares" in log:
                trade_info['type'] = 'pumpfun_trade'
                trade_info['action'] = 'buy' if 'BuyShares' in log else 'sell'
        
        # Получаем детали транзакции
        if trade_info['type']:
            details = await self.get_transaction_details(signature)
            if details:
                trade_info.update(details)
                return trade_info
        
        return None
    
    async def copy_transaction_fast(self, trade_info: Dict, original_signature: str):
        """Быстрое копирование транзакции"""
        if not COPY_TRADING_SETTINGS["enabled"]:
            return
            
        # Проверяем фильтры
        if not await self.should_copy_trade(trade_info):
            return
        
        # Рассчитываем сумму копирования
        original_amount = trade_info['amount_sol']
        copy_amount = min(
            original_amount * (COPY_TRADING_SETTINGS["commission_percent"] / 100),
            COPY_TRADING_SETTINGS["max_copy_amount_sol"]
        )
        
        if copy_amount < COPY_TRADING_SETTINGS["min_tx_amount_sol"]:
            return
        
        # Анти-MEV задержка
        delay_ms = random.randint(
            COPY_TRADING_SETTINGS["delay_ms"],
            COPY_TRADING_SETTINGS["delay_ms"] + 500
        )
        await asyncio.sleep(delay_ms / 1000)
        
        # Выполняем копирование
        if trade_info['action'] == 'buy' and COPY_TRADING_SETTINGS["copy_buy_enabled"]:
            await self.execute_copy_buy(trade_info, copy_amount)
        elif trade_info['action'] == 'sell' and COPY_TRADING_SETTINGS["copy_sell_enabled"]:
            await self.execute_copy_sell(trade_info, copy_amount)
    
    async def execute_copy_buy(self, trade_info: Dict, amount_sol: float):
        """Исполнение копирования покупки"""
        token_address = trade_info['token_address']
        
        # Выбираем лучший способ исполнения
        if trade_info['type'] == 'pumpfun_trade':
            # Копируем через Pump.fun
            result = await self.pumpfun.buy_token_direct(token_address, amount_sol)
        else:
            # Копируем через Jupiter с высоким приоритетом
            result = await self.execute_jupiter_copy(token_address, amount_sol)
        
        if result:
            # Сохраняем позицию для автопродажи
            copy_positions[token_address] = {
                'copied_from': trade_info['wallet'],
                'original_signature': trade_info['signature'],
                'amount': amount_sol,
                'buy_price': await self.get_current_price(token_address),
                'timestamp': datetime.now(),
                'copy_tx': result
            }
            
            # Планируем автопродажу
            if COPY_TRADING_SETTINGS["auto_sell_enabled"]:
                asyncio.create_task(self.schedule_auto_sell(token_address))
            
            logging.info(f"🔄 Copied BUY: {amount_sol} SOL of {token_address}")
    
    async def schedule_auto_sell(self, token_address: str):
        """Планирование автопродажи"""
        delay_hours = COPY_TRADING_SETTINGS["auto_sell_delay_hours"]
        profit_target = COPY_TRADING_SETTINGS["auto_sell_profit_percent"] / 100
        
        await asyncio.sleep(delay_hours * 3600)  # Ждем указанное время
        
        # Проверяем прибыль
        if token_address in copy_positions:
            position = copy_positions[token_address]
            current_price = await self.get_current_price(token_address)
            profit_pct = (current_price - position['buy_price']) / position['buy_price']
            
            if profit_pct >= profit_target:
                await self.execute_copy_sell_auto(token_address)
                logging.info(f"🎯 Auto-sold {token_address} with {profit_pct:.2%} profit")
```

### 2.2 Bonk Bot API интеграция

```python
# bonkbot_integration.py
import aiohttp
import asyncio
from typing import Dict, List, Optional

class BonkBotAPI:
    def __init__(self):
        self.api_key = os.getenv("BONKBOT_API_KEY")
        self.base_url = "https://api.bonkbot.io/v1"
        self.ws_url = "wss://api.bonkbot.io/v1/ws"
        self.session = None
        
    async def initialize(self):
        self.session = aiohttp.ClientSession(
            headers={"Authorization": f"Bearer {self.api_key}"}
        )
    
    async def get_trending_tokens(self, limit: int = 50) -> List[Dict]:
        """Получение трендовых токенов"""
        async with self.session.get(f"{self.base_url}/trending?limit={limit}") as resp:
            if resp.status == 200:
                data = await resp.json()
                return [self.parse_bonk_token(token) for token in data.get('tokens', [])]
            return []
    
    async def get_smart_money_trades(self, hours: int = 1) -> List[Dict]:
        """Получение сделок smart money"""
        async with self.session.get(f"{self.base_url}/smart-money?hours={hours}") as resp:
            if resp.status == 200:
                data = await resp.json()
                return data.get('trades', [])
            return []
    
    async def execute_swap(self, input_mint: str, output_mint: str, amount: int, slippage: float = 0.5) -> Optional[str]:
        """Исполнение свапа через Bonk Bot"""
        payload = {
            "inputMint": input_mint,
            "outputMint": output_mint, 
            "amount": str(amount),
            "slippage": slippage,
            "priorityFee": 0.001
        }
        
        async with self.session.post(f"{self.base_url}/swap", json=payload) as resp:
            if resp.status == 200:
                result = await resp.json()
                return result.get('signature')
            return None
    
    async def start_realtime_feed(self):
        """Запуск real-time потока данных"""
        async with websockets.connect(
            self.ws_url,
            extra_headers={"Authorization": f"Bearer {self.api_key}"}
        ) as websocket:
            
            # Подписка на события
            subscribe_msg = {
                "action": "subscribe",
                "channels": ["new_tokens", "trending", "smart_money"]
            }
            await websocket.send(json.dumps(subscribe_msg))
            
            async for message in websocket:
                data = json.loads(message)
                await self.process_bonk_update(data)
    
    def parse_bonk_token(self, token_data: Dict) -> Dict:
        """Парсинг данных токена от Bonk Bot"""
        return {
            "address": token_data.get("mint"),
            "name": token_data.get("name"),
            "symbol": token_data.get("symbol"),
            "price": float(token_data.get("price", 0)),
            "market_cap": float(token_data.get("market_cap", 0)),
            "volume_24h": float(token_data.get("volume_24h", 0)),
            "price_change_24h": float(token_data.get("price_change_24h", 0)),
            "liquidity": float(token_data.get("liquidity", 0)),
            "holders": int(token_data.get("holders", 0)),
            "smart_money_score": float(token_data.get("smart_money_score", 0)),
            "trending_score": float(token_data.get("trending_score", 0)),
            "source": "bonkbot"
        }
```

### 2.3 Универсальный роутер свапов

```python
# universal_swap_router.py
import
