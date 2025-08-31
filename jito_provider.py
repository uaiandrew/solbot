# jito_provider.py - Jito интеграция для MEV защиты и быстрого исполнения
import asyncio
import aiohttp
import json
import logging
import random
from typing import List, Dict, Optional
from solana.transaction import Transaction
from solana.keypair import Keypair
from solana.system_program import transfer, TransferParams
from solana.publickey import PublicKey
from config import PRIVATE_KEY, PUBLIC_KEY

class JitoProvider:
    def __init__(self):
        # Официальные Jito Block Engine эндпоинты
        self.jito_endpoints = [
            "https://mainnet.block-engine.jito.wtf",
            "https://amsterdam.mainnet.block-engine.jito.wtf", 
            "https://frankfurt.mainnet.block-engine.jito.wtf",
            "https://ny.mainnet.block-engine.jito.wtf",
            "https://tokyo.mainnet.block-engine.jito.wtf"
        ]
        
        # Официальные Jito tip аккаунты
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
        
        self.keypair = Keypair.from_secret_key(bytes.fromhex(PRIVATE_KEY))
        self.session = None
        
    async def initialize(self):
        """Инициализация HTTP сессии"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            headers={
                'Content-Type': 'application/json',
                'User-Agent': 'Solana-Trading-Bot/1.0'
            }
        )
        logging.info("🚀 Jito Provider initialized")
        
    async def send_bundle(self, transactions: List[Transaction], tip_lamports: int = 10000) -> Optional[str]:
        """Отправка bundle с tip транзакцией для приоритетного исполнения"""
        if not self.session:
            await self.initialize()
            
        try:
            # Добавляем tip транзакцию для приоритета
            tip_account = random.choice(self.tip_accounts)
            tip_tx = Transaction()
            tip_tx.add(transfer(TransferParams(
                from_pubkey=self.keypair.public_key,
                to_pubkey=PublicKey(tip_account),
                lamports=tip_lamports
            )))
            
            # Подписываем все транзакции
            all_transactions = transactions + [tip_tx]
            for tx in all_transactions:
                tx.sign(self.keypair)
            
            # Создаем bundle payload
            bundle_payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "sendBundle",
                "params": [[tx.serialize().hex() for tx in all_transactions]]
            }
            
            # Отправляем на все эндпоинты параллельно для максимальной скорости
            tasks = []
            for endpoint in self.jito_endpoints:
                task = self._send_to_endpoint(endpoint, bundle_payload)
                tasks.append(task)
            
            # Ждем результаты от всех эндпоинтов
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Возвращаем первый успешный результат
            for i, result in enumerate(results):
                if isinstance(result, dict) and result.get('result'):
                    bundle_id = result['result']
                    logging.info(f"✅ Bundle sent successfully via {self.jito_endpoints[i]}: {bundle_id}")
                    return bundle_id
                elif isinstance(result, Exception):
                    logging.warning(f"❌ Endpoint {self.jito_endpoints[i]} failed: {result}")
            
            logging.error("❌ All Jito endpoints failed")
            return None
            
        except Exception as e:
            logging.error(f"❌ Error sending Jito bundle: {e}")
            return None
    
    async def _send_to_endpoint(self, endpoint: str, bundle_payload: Dict) -> Dict:
        """Отправка bundle на конкретный эндпоинт"""
        try:
            async with self.session.post(
                f"{endpoint}/api/v1/bundles",
                json=bundle_payload,
                timeout=aiohttp.ClientTimeout(total=15)
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    return result
                else:
                    error_text = await resp.text()
                    logging.warning(f"Endpoint {endpoint} returned {resp.status}: {error_text}")
                    return {"error": f"HTTP {resp.status}"}
                    
        except asyncio.TimeoutError:
            logging.warning(f"Timeout for endpoint {endpoint}")
            return {"error": "timeout"}
        except Exception as e:
            logging.warning(f"Error with endpoint {endpoint}: {e}")
            return {"error": str(e)}
    
    async def get_bundle_status(self, bundle_id: str) -> Dict:
        """Проверка статуса bundle"""
        if not self.session:
            await self.initialize()
            
        for endpoint in self.jito_endpoints:
            try:
                async with self.session.get(
                    f"{endpoint}/api/v1/bundles/{bundle_id}",
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        result = await resp.json()
                        logging.info(f"📊 Bundle status from {endpoint}: {result}")
                        return result
                    elif resp.status == 404:
                        # Bundle не найден на этом эндпоинте, пробуем следующий
                        continue
                    else:
                        logging.warning(f"Status check failed on {endpoint}: {resp.status}")
                        
            except Exception as e:
                logging.warning(f"Error checking status on {endpoint}: {e}")
                continue
                
        return {"error": "Bundle not found on any endpoint"}
    
    async def send_transaction_with_priority(self, transaction: Transaction, tip_lamports: int = 5000) -> Optional[str]:
        """Отправка одной транзакции с приоритетом"""
        return await self.send_bundle([transaction], tip_lamports)
    
    async def create_tip_transaction(self, tip_lamports: int = 10000) -> Transaction:
        """Создание tip транзакции"""
        tip_account = random.choice(self.tip_accounts)
        tip_tx = Transaction()
        tip_tx.add(transfer(TransferParams(
            from_pubkey=self.keypair.public_key,
            to_pubkey=PublicKey(tip_account),
            lamports=tip_lamports
        )))
        return tip_tx
    
    async def get_recommended_tip(self) -> int:
        """Получение рекомендуемого размера tip"""
        # Базовый tip в зависимости от загруженности сети
        base_tip = 10000  # 0.00001 SOL
        
        # В будущем можно добавить логику определения загруженности сети
        # и динамически корректировать tip
        
        return base_tip
    
    async def send_bundle_with_retry(self, transactions: List[Transaction], max_retries: int = 3) -> Optional[str]:
        """Отправка bundle с повторными попытками"""
        for attempt in range(max_retries):
            try:
                # Увеличиваем tip с каждой попыткой
                tip_amount = 10000 * (attempt + 1)
                
                bundle_id = await self.send_bundle(transactions, tip_amount)
                if bundle_id:
                    return bundle_id
                    
                # Ждем перед повторной попыткой
                if attempt < max_retries - 1:
                    await asyncio.sleep(1 * (attempt + 1))
                    
            except Exception as e:
                logging.error(f"Bundle attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
        
        logging.error(f"❌ All {max_retries} bundle attempts failed")
        return None
    
    async def wait_for_bundle_confirmation(self, bundle_id: str, timeout: int = 30) -> bool:
        """Ожидание подтверждения bundle"""
        start_time = asyncio.get_event_loop().time()
        
        while (asyncio.get_event_loop().time() - start_time) < timeout:
            try:
                status = await self.get_bundle_status(bundle_id)
                
                if status.get('status') == 'confirmed':
                    logging.info(f"✅ Bundle {bundle_id} confirmed")
                    return True
                elif status.get('status') == 'failed':
                    logging.error(f"❌ Bundle {bundle_id} failed")
                    return False
                elif status.get('status') == 'pending':
                    logging.info(f"⏳ Bundle {bundle_id} still pending...")
                
                await asyncio.sleep(2)  # Проверяем каждые 2 секунды
                
            except Exception as e:
                logging.error(f"Error checking bundle status: {e}")
                await asyncio.sleep(2)
        
        logging.warning(f"⏰ Bundle {bundle_id} confirmation timeout")
        return False
    
    async def get_jito_stats(self) -> Dict:
        """Получение статистики Jito"""
        if not self.session:
            await self.initialize()
            
        stats = {
            'endpoints_available': 0,
            'average_response_time': 0,
            'tip_accounts_count': len(self.tip_accounts)
        }
        
        # Проверяем доступность эндпоинтов
        response_times = []
        for endpoint in self.jito_endpoints:
            try:
                start_time = asyncio.get_event_loop().time()
                async with self.session.get(
                    f"{endpoint}/api/v1/bundles",
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as resp:
                    response_time = asyncio.get_event_loop().time() - start_time
                    if resp.status in [200, 404]:  # 404 тоже означает что эндпоинт работает
                        stats['endpoints_available'] += 1
                        response_times.append(response_time)
            except:
                continue
        
        if response_times:
            stats['average_response_time'] = sum(response_times) / len(response_times)
        
        return stats
    
    async def close(self):
        """Закрытие HTTP сессии"""
        if self.session:
            await self.session.close()
            logging.info("🔌 Jito Provider session closed")

# Глобальный экземпляр для использования в других модулях
jito_provider = JitoProvider()

# Вспомогательные функции для интеграции
async def send_transaction_jito(transaction: Transaction, tip_lamports: int = 10000) -> Optional[str]:
    """Отправка транзакции через Jito с tip"""
    return await jito_provider.send_transaction_with_priority(transaction, tip_lamports)

async def send_bundle_jito(transactions: List[Transaction], tip_lamports: int = 10000) -> Optional[str]:
    """Отправка bundle через Jito"""
    return await jito_provider.send_bundle(transactions, tip_lamports)

async def get_jito_bundle_status(bundle_id: str) -> Dict:
    """Получение статуса bundle"""
    return await jito_provider.get_bundle_status(bundle_id)

if __name__ == "__main__":
    # Тестирование модуля
    async def test_jito():
        await jito_provider.initialize()
        
        # Тест статистики
        stats = await jito_provider.get_jito_stats()
        print(f"Jito Stats: {stats}")
        
        # Тест создания tip транзакции
        tip_tx = await jito_provider.create_tip_transaction(5000)
        print(f"Tip transaction created: {tip_tx}")
        
        await jito_provider.close()
    
    asyncio.run(test_jito())
