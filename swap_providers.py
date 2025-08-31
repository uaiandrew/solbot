# swap_providers.py
import requests
import logging
from solana.rpc.api import Client
from solana.keypair import Keypair
from solana.transaction import Transaction
from solana.publickey import PublicKey
from solana.instruction import Instruction, AccountMeta
from config import SOLANA_RPC_URL, PRIVATE_KEY, PUBLIC_KEY, JUPITER_SETTINGS, RAYDIUM_SETTINGS, ORCA_SETTINGS

# Инициализация
client = Client(SOLANA_RPC_URL)
keypair = Keypair.from_secret_key(bytes.fromhex(PRIVATE_KEY))

class SwapProvider:
    def quote(self, input_mint: str, output_mint: str, amount: int) -> dict:
        """Возвращает dict: {"price": float, "min_out": int, "route": str}"""
        raise NotImplementedError
    
    def swap(self, quote_response: dict) -> dict:
        """Выполняет свап, возвращает результат транзакции"""
        raise NotImplementedError

class JupiterProvider(SwapProvider):
    def quote(self, input_mint: str, output_mint: str, amount: int) -> dict:
        params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": str(amount),
            "slippageBps": JUPITER_SETTINGS["slippage_bps"],
        }
        headers = {}
        if JUPITER_SETTINGS["api_key"]:
            headers["Authorization"] = f"Bearer {JUPITER_SETTINGS['api_key']}"
        
        response = requests.get(JUPITER_SETTINGS["quote_url"], params=params, headers=headers)
        if response.status_code == 200:
            data = response.json()
            return {
                "price": float(data.get("outAmount", 0)) / amount,
                "min_out": int(data.get("outAmountWithSlippage", 0)),
                "route": data.get("routePlan", []),
                "full_response": data  # Для swap
            }
        logging.error(f"Jupiter quote failed: {response.text}")
        return {}
    
    def swap(self, quote_response: dict) -> dict:
        payload = {
            "quoteResponse": quote_response["full_response"],
            "userPublicKey": PUBLIC_KEY,
            "wrapAndUnwrapSol": True,
        }
        headers = {"Content-Type": "application/json"}
        if JUPITER_SETTINGS["api_key"]:
            headers["Authorization"] = f"Bearer {JUPITER_SETTINGS['api_key']}"
        
        response = requests.post(JUPITER_SETTINGS["swap_url"], json=payload, headers=headers)
        if response.status_code == 200:
            swap_data = response.json()
            tx_data = swap_data["swapTransaction"]
            tx = Transaction.deserialize(bytes.fromhex(tx_data))
            tx.sign(keypair)
            result = client.send_transaction(tx, keypair)
            return result
        logging.error(f"Jupiter swap failed: {response.text}")
        return {}

class RaydiumProvider(SwapProvider):
    def quote(self, input_mint: str, output_mint: str, amount: int) -> dict:
        # Упрощённая котировка (в реальности используйте Raydium API для pool data)
        # Предполагаем фиксированный курс для примера
        price = 0.01  # Заглушка
        min_out = int(amount * price * (1 - RAYDIUM_SETTINGS["slippage_bps"] / 10000))
        return {
            "price": price,
            "min_out": min_out,
            "route": "Direct Raydium",
            "pool": "PoolAddress"  # Заглушка
        }
    
    def swap(self, quote_response: dict) -> dict:
        # Упрощённый свап (в реальности постройте instruction как в предыдущем ответе)
        # ... (копируйте код из предыдущего swap_via_raydium)
        logging.info("Raydium swap executed (stub)")
        return {"result": "success"}

class OrcaProvider(SwapProvider):
    def quote(self, input_mint: str, output_mint: str, amount: int) -> dict:
        # Аналогично Raydium, но с Orca program
        price = 0.01  # Заглушка
        min_out = int(amount * price * (1 - ORCA_SETTINGS["slippage_bps"] / 10000))
        return {
            "price": price,
            "min_out": min_out,
            "route": "Direct Orca",
            "pool": "PoolAddress"  # Заглушка
        }
    
    def swap(self, quote_response: dict) -> dict:
        # ... (постройте instruction для Orca)
        logging.info("Orca swap executed (stub)")
        return {"result": "success"}

# Фабрика для выбора провайдера
def get_swap_provider(provider_name: str) -> SwapProvider:
    providers = {
        "jupiter": JupiterProvider(),
        "raydium": RaydiumProvider(),
        "orca": OrcaProvider(),
    }
    return providers.get(provider_name, JupiterProvider())  # Default to Jupiter