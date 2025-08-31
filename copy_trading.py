# copy_trading.py
import time
import requests
import logging
from datetime import datetime
from solana.rpc.api import Client
from config import SOLANA_RPC_URL, COPY_TRADING_SETTINGS, copy_positions

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Инициализация
client = Client(SOLANA_RPC_URL)

# Функция для отслеживания транзакций кошелька (упрощённо через getProgramAccounts)
def get_wallet_transactions(wallet_address):
    response = client.get_program_accounts(wallet_address, encoding="jsonParsed")
    if response["result"]:
        transactions = []
        for account in response["result"]:
            transactions.append({
                "token": "TokenAddress",  # Извлечь из instruction
                "amount_sol": 0.1,  # Извлечь сумму
                "type": "buy",  # buy/sell
                "timestamp": datetime.now()
            })
        return transactions
    return []

# Функция для копирования транзакции
def copy_transaction(wallet_address, tx):
    if not COPY_TRADING_SETTINGS["enabled"]:
        return
    
    token = tx["token"]
    original_amount = tx["amount_sol"]
    copy_amount = min(original_amount * (COPY_TRADING_SETTINGS["commission_percent"] / 100), COPY_TRADING_SETTINGS["max_copy_amount_sol"])
    
    if copy_amount < COPY_TRADING_SETTINGS["min_tx_amount_sol"]:
        return
    
    if tx["type"] == "buy" and COPY_TRADING_SETTINGS["copy_buy_enabled"]:
        logging.info(f"Copying buy: {copy_amount} SOL of {token} from {wallet_address}")
        # Выполнить свап (интегрируйте Jupiter)
        copy_positions[token] = {
            "copied_from": wallet_address,
            "amount": copy_amount,
            "timestamp": datetime.now()
        }
        # Автопродажа
        if COPY_TRADING_SETTINGS["auto_sell_enabled"]:
            time.sleep(COPY_TRADING_SETTINGS["delay_ms"] / 1000)
            # schedule продажу
    
    elif tx["type"] == "sell" and COPY_TRADING_SETTINGS["copy_sell_enabled"]:
        logging.info(f"Copying sell: {token} from {wallet_address}")
        # Продать

# Основная функция мониторинга копитрейдинга
def monitor_copy_trading():
    for wallet in COPY_TRADING_SETTINGS["target_wallets"]:
        transactions = get_wallet_transactions(wallet)
        for tx in transactions:
            copy_transaction(wallet, tx)

# Запуск (вызывается из main bot)
if __name__ == "__main__":
    while True:
        monitor_copy_trading()
        time.sleep(5)  # Каждые 5 сек