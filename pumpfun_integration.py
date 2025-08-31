# pumpfun_integration.py - Интеграция с Pump.fun для раннего доступа к токенам
import aiohttp
import asyncio
import websockets
import json
import logging
from typing import Dict, List, Optional
from datetime import datetime
from config import PUBLIC_KEY, PRIVATE_KEY, TRADE_SETTINGS

class PumpFunAPI:
    def __init__(self):
        self.base_url = "https://pumpportal.fun/api"
        self.ws_url = "wss://pumpportal.fun/api/data"
        self.session = None
        self.connected = False
        
    async def initialize(self):
        """Инициализация API клиента"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=10),
            headers={
                'User-Agent': 'Solana-Trading-Bot/1.0',
                'Accept': 'application/json'
            }
        )
        logging.info("🚀 Pump.fun API initialized")
        
    async def get_new_tokens_stream(self):
        """Real-time поток новых токенов через WebSocket"""
        try:
            async with websockets.connect(
                self.ws_url,
                ping_interval=20,
                ping_timeout=10,
                close_timeout=10
            ) as websocket:
                
                # Подписка на новые токены
                subscribe_msg = {
                    "method": "subscribeNewTokens"
                }
                await websocket.send(json.dumps(subscribe_msg))
                logging.info("📡 Subscribed to Pump.fun new tokens stream")
                
                self.connected = True
                
                async for message in websocket:
                    try:
                        data = json.loads(message)
                        if data.get('type') == 'new_token':
                            token_data = self.parse_token_data(data)
                            yield token_data
                            logging.info(f"🆕 New token detected: {token_data['symbol']} ({token_data['address']})")
                    except json.JSONDecodeError:
                        logging.warning("Failed to parse WebSocket message")
                    except Exception as e:
                        logging.error(f"Error processing WebSocket message: {e}")
                        
        except Exception as e:
            logging.error(f"WebSocket connection error: {e}")
            self.connected = False
            # Переподключение через 5 секунд
            await asyncio.sleep(5)
            
    async def buy_token_direct(self, mint: str, sol_amount: float, slippage: int = 10) -> Optional[str]:
        """Прямая покупка через Pump.fun (быстрее Jupiter)"""
        if not self.session:
            await self.initialize()
            
        payload = {
            "publicKey": PUBLIC_KEY,
            "action": "buy", 
            "mint": mint,
            "amount": sol_amount,
            "denominatedInSol": "true",
            "slippage": slippage,
            "priorityFee": 0.001,  # Высокий приоритет для быстрого исполнения
            "pool": "pump"
        }
        
        try:
            async with self.session.post(
                f"{self.base_url}/trade", 
                json=payload,
                timeout=aiohttp.ClientTimeout(total=15)
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    tx_id = result.get('txid')
                    if tx_id:
                        logging.info(f"✅ Pump.fun buy executed: {tx_id}")
                        return tx_id
                else:
                    error_text = await resp.text()
                    logging.error(f"Pump.fun buy failed: {resp.status} - {error_text}")
                    
        except asyncio.TimeoutError:
            logging.error("Pump.fun buy timeout")
        except Exception as e:
            logging.error(f"Pump.fun buy error: {e}")
            
        return None
    
    async def sell_token_direct(self, mint: str, token_amount: float, slippage: int = 10) -> Optional[str]:
        """Прямая продажа через Pump.fun"""
        if not self.session:
            await self.initialize()
            
        payload = {
            "publicKey": PUBLIC_KEY,
            "action": "sell", 
            "mint": mint,
            "amount": token_amount,
            "denominatedInSol": "false",
            "slippage": slippage,
            "priorityFee": 0.001,
            "pool": "pump"
        }
        
        try:
            async with self.session.post(
                f"{self.base_url}/trade", 
                json=payload,
                timeout=aiohttp.ClientTimeout(total=15)
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    tx_id = result.get('txid')
                    if tx_id:
                        logging.info(f"✅ Pump.fun sell executed: {tx_id}")
                        return tx_id
                else:
                    error_text = await resp.text()
                    logging.error(f"Pump.fun sell failed: {resp.status} - {error_text}")
                    
        except asyncio.TimeoutError:
            logging.error("Pump.fun sell timeout")
        except Exception as e:
            logging.error(f"Pump.fun sell error: {e}")
            
        return None
    
    async def get_token_metadata(self, mint: str) -> Dict:
        """Получение метаданных токена"""
        if not self.session:
            await self.initialize()
            
        try:
            async with self.session.get(
                f"{self.base_url}/tokens/{mint}",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data
                else:
                    logging.warning(f"Failed to get token metadata for {mint}: {resp.status}")
                    
        except Exception as e:
            logging.error(f"Error getting token metadata: {e}")
            
        return {}
    
    async def get_token_trades(self, mint: str, limit: int = 100) -> List[Dict]:
        """Получение последних сделок по токену"""
        if not self.session:
            await self.initialize()
            
        try:
            async with self.session.get(
                f"{self.base_url}/trades/{mint}?limit={limit}",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get('trades', [])
                    
        except Exception as e:
            logging.error(f"Error getting token trades: {e}")
            
        return []
    
    async def get_trending_tokens(self, limit: int = 50) -> List[Dict]:
        """Получение трендовых токенов"""
        if not self.session:
            await self.initialize()
            
        try:
            async with self.session.get(
                f"{self.base_url}/trending?limit={limit}",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    tokens = data.get('tokens', [])
                    return [self.parse_token_data(token) for token in tokens]
                    
        except Exception as e:
            logging.error(f"Error getting trending tokens: {e}")
            
        return []
    
    def parse_token_data(self, raw_data: Dict) -> Dict:
        """Парсинг данных токена в стандартный формат"""
        try:
            # Безопасное извлечение данных с fallback значениями
            mint = raw_data.get("mint", "")
            name = raw_data.get("name", "Unknown")
            symbol = raw_data.get("symbol", "UNK")
            
            # Расчет цены
            market_cap = float(raw_data.get("usd_market_cap", 0))
            total_supply = float(raw_data.get("total_supply", 1))
            price = market_cap / total_supply if total_supply > 0 else 0
            
            # SOL резервы для расчета ликвидности
            sol_reserves = float(raw_data.get("virtual_sol_reserves", 0))
            liquidity_usd = sol_reserves * 150  # Примерный курс SOL к USD
            
            # Временные метки
            created_timestamp = raw_data.get("created_timestamp")
            age_hours = 0
            if created_timestamp:
                try:
                    created_time = datetime.fromtimestamp(created_timestamp / 1000)
                    age_hours = (datetime.now() - created_time).total_seconds() / 3600
                except:
                    age_hours = 0
            
            return {
                "address": mint,
                "name": name,
                "symbol": symbol,
                "price": price,
                "market_cap": market_cap,
                "liquidity": liquidity_usd,
                "volume": float(raw_data.get("volume_24h", 0)),
                "created_timestamp": created_timestamp,
                "age_hours": age_hours,
                "dev_bought": float(raw_data.get("king_of_the_hill_timestamp", 0)) > 0,
                "bonding_curve_progress": float(raw_data.get("progress", 0)),
                "virtual_sol_reserves": sol_reserves,
                "virtual_token_reserves": float(raw_data.get("virtual_token_reserves", 0)),
                "total_supply": total_supply,
                "website": raw_data.get("website", ""),
                "twitter": raw_data.get("twitter", ""),
                "telegram": raw_data.get("telegram", ""),
                "source": "pumpfun",
                "raw_data": raw_data  # Сохраняем оригинальные данные
            }
            
        except Exception as e:
            logging.error(f"Error parsing token data: {e}")
            return {
                "address": raw_data.get("mint", ""),
                "name": "Parse Error",
                "symbol": "ERR",
                "price": 0,
                "market_cap": 0,
                "liquidity": 0,
                "volume": 0,
                "age_hours": 0,
                "source": "pumpfun"
            }
    
    async def monitor_token_trades(self, mint: str):
        """Мониторинг сделок по конкретному токену"""
        try:
            async with websockets.connect(self.ws_url) as websocket:
                subscribe_msg = {
                    "method": "subscribeTokenTrade",
                    "keys": [mint]
                }
                await websocket.send(json.dumps(subscribe_msg))
                
                async for message in websocket:
                    try:
                        data = json.loads(message)
                        if data.get('type') == 'trade' and data.get('mint') == mint:
                            yield {
                                'mint': data.get('mint'),
                                'signature': data.get('signature'),
                                'trader': data.get('trader'),
                                'is_buy': data.get('is_buy'),
                                'amount_sol': float(data.get('sol_amount', 0)),
                                'amount_tokens': float(data.get('token_amount', 0)),
                                'timestamp': data.get('timestamp')
                            }
                    except:
                        continue
                        
        except Exception as e:
            logging.error(f"Error monitoring token trades: {e}")
    
    async def get_bonding_curve_state(self, mint: str) -> Dict:
        """Получение состояния bonding curve"""
        if not self.session:
            await self.initialize()
            
        try:
            async with self.session.get(
                f"{self.base_url}/coins/{mint}",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return {
                        'progress': float(data.get('progress', 0)),
                        'virtual_sol_reserves': float(data.get('virtual_sol_reserves', 0)),
                        'virtual_token_reserves': float(data.get('virtual_token_reserves', 0)),
                        'complete': data.get('complete', False),
                        'raydium_pool': data.get('raydium_pool', None)
                    }
                    
        except Exception as e:
            logging.error(f"Error getting bonding curve state: {e}")
            
        return {}
    
    async def close(self):
        """Закрытие соединений"""
        if self.session:
            await self.session.close()
            logging.info("🔌 Pump.fun API session closed")

# Глобальный экземпляр для использования в других модулях
pumpfun_api = PumpFunAPI()

# Функции для интеграции с существующим кодом
async def get_pumpfun_token_data(token_address: str) -> Optional[Dict]:
    """Получение данных токена через Pump.fun API"""
    metadata = await pumpfun_api.get_token_metadata(token_address)
    if metadata:
        return pumpfun_api.parse_token_data(metadata)
    return None

async def buy_token_pumpfun(token_address: str, amount_sol: float) -> Optional[str]:
    """Покупка токена через Pump.fun"""
    return await pumpfun_api.buy_token_direct(token_address, amount_sol)

async def sell_token_pumpfun(token_address: str, token_amount: float) -> Optional[str]:
    """Продажа токена через Pump.fun"""
    return await pumpfun_api.sell_token_direct(token_address, token_amount)

if __name__ == "__main__":
    # Тестирование модуля
    async def test_pumpfun():
        await pumpfun_api.initialize()
        
        # Тест получения трендовых токенов
        trending = await pumpfun_api.get_trending_tokens(10)
        print(f"Found {len(trending)} trending tokens")
        
        for token in trending[:3]:
            print(f"- {token['symbol']}: ${token['price']:.8f} (MC: ${token['market_cap']:,.0f})")
        
        await pumpfun_api.close()
    
    asyncio.run(test_pumpfun())
