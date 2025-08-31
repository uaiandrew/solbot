# bot.py
import asyncio
import json
import time
import requests
import schedule
import logging
import grpc
from datetime import datetime, timedelta
from solana.rpc.api import Client
from solana.keypair import Keypair
from config import SOLANA_RPC_URL, PRIVATE_KEY, PUBLIC_KEY, FILTERS, TRADE_SETTINGS, price_history, open_positions, GRPC_ENDPOINT, API_SETTINGS, SWAP_PROVIDER, SWAP_ENABLED
from swap_providers import get_swap_provider

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Инициализация
client = Client(SOLANA_RPC_URL)
keypair = Keypair.from_secret_key(bytes.fromhex(PRIVATE_KEY))

# Получить провайдера
swap_provider = get_swap_provider(SWAP_PROVIDER)

# Функция для получения данных токена через DexScreener (primary)
def get_token_data_dexscreener(token_address):
    url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        if data.get("pairs"):
            pair = data["pairs"][0]
            return {
                "price": float(pair.get("priceUsd", 0)),
                "volume": float(pair.get("volume", {}).get("h24", 0)),
                "liquidity": float(pair.get("liquidity", {}).get("usd", 0)),
                "market_cap": float(pair.get("marketCap", 0)),
                "fdv": float(pair.get("fdv", 0)) or (float(pair.get("marketCap", 0)) * 2),
                "price_change_24h": float(pair.get("priceChange", {}).get("h24", 0)),
                "price_change_5m": float(pair.get("priceChange", {}).get("m5", 0)),
                "price_change_1h": float(pair.get("priceChange", {}).get("h1", 0)),
                "txns_24h": int(pair.get("txns", {}).get("h24", 0)),
                "age_hours": (datetime.now() - datetime.fromisoformat(pair.get("pairCreatedAt", datetime.now().isoformat()).replace('Z', '+00:00'))).total_seconds() / 3600,
                "holders": int(pair.get("liquidity", {}).get("usd", 0)) // 1000,
                "dex": pair.get("dexId", ""),
                "social_followers": 5000,
                "smart_money_volume": float(pair.get("volume", {}).get("h24", 0)) * 0.1,
                "top_holders_concentration": 0.3,
                "pump_fun_dev_bought": 0.5,
                "pump_fun_bonding_progress": 0.7,
                "hype_score": 75,
            }
    return None

# Функция для получения данных токена через Birdeye (backup)
def get_token_data_birdeye(token_address):
    url = f"https://public-api.birdeye.so/public/token_overview?address={token_address}"
    headers = {}
    if API_SETTINGS["birdeye_api_key"]:
        headers["X-API-KEY"] = API_SETTINGS["birdeye_api_key"]
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        data = response.json().get("data", {})
        return {
            "price": float(data.get("price", 0)),
            "volume": float(data.get("volume24hUSD", 0)),
            "liquidity": float(data.get("liquidity", 0)),
            "market_cap": float(data.get("mc", 0)),
            "fdv": float(data.get("fdv", 0)) or (float(data.get("mc", 0)) * 2),
            "price_change_24h": float(data.get("priceChange24hPercent", 0)),
            "price_change_5m": 0.0,
            "price_change_1h": float(data.get("priceChange1hPercent", 0)),
            "txns_24h": int(data.get("trade24h", 0)),
            "age_hours": 24,
            "holders": int(data.get("holder", 0)),
            "dex": "Raydium",
            "social_followers": 5000,
            "smart_money_volume": float(data.get("volume24hUSD", 0)) * 0.1,
            "top_holders_concentration": 0.3,
            "pump_fun_dev_bought": 0.5,
            "pump_fun_bonding_progress": 0.7,
            "hype_score": 75,
        }
    return None

# Основная функция для получения данных токена (с fallback)
def get_token_data(token_address):
    if API_SETTINGS["primary_api"] == "dexscreener":
        data = get_token_data_dexscreener(token_address)
        if data:
            return data
        logging.warning(f"DexScreener failed for {token_address}, switching to backup")
    
    if API_SETTINGS["backup_api"] == "birdeye":
        data = get_token_data_birdeye(token_address)
        if data:
            return data
        logging.error(f"Birdeye also failed for {token_address}")
    
    return None

# Функция для проверки соответствия фильтрам
def matches_filters(token_data):
    if not token_data:
        return False
    return (
        FILTERS["min_volume"] <= token_data["volume"] <= FILTERS["max_volume"] and
        FILTERS["min_age_hours"] <= token_data["age_hours"] <= FILTERS["max_age_hours"] and
        FILTERS["min_holders"] <= token_data["holders"] <= FILTERS["max_holders"] and
        FILTERS["min_market_cap"] <= token_data["market_cap"] <= FILTERS["max_market_cap"] and
        FILTERS["min_price_change_24h"] <= token_data["price_change_24h"] <= FILTERS["max_price_change_24h"] and
        FILTERS["min_txns_24h"] <= token_data["txns_24h"] <= FILTERS["max_txns_24h"] and
        FILTERS["min_liquidity"] <= token_data["liquidity"] <= FILTERS["max_liquidity"] and
        FILTERS["min_price"] <= token_data["price"] <= FILTERS["max_price"] and
        (not FILTERS["dex_filter"] or token_data["dex"] in FILTERS["dex_filter"]) and
        FILTERS["min_fdv"] <= token_data["fdv"] <= FILTERS["max_fdv"] and
        FILTERS["min_price_change_5m"] <= token_data["price_change_5m"] <= FILTERS["max_price_change_5m"] and
        FILTERS["min_price_change_1h"] <= token_data["price_change_1h"] <= FILTERS["max_price_change_1h"] and
        FILTERS["min_social_followers"] <= token_data["social_followers"] <= FILTERS["max_social_followers"] and
        FILTERS["min_smart_money_volume"] <= token_data["smart_money_volume"] <= FILTERS["max_smart_money_volume"] and
        FILTERS["min_top_holders_concentration"] <= token_data["top_holders_concentration"] <= FILTERS["max_top_holders_concentration"] and
        FILTERS["pump_fun_dev_bought_min"] <= token_data["pump_fun_dev_bought"] <= FILTERS["pump_fun_dev_bought_max"] and
        FILTERS["pump_fun_bonding_progress_min"] <= token_data["pump_fun_bonding_progress"] <= FILTERS["pump_fun_bonding_progress_max"] and
        FILTERS["hype_score_min"] <= token_data["hype_score"] <= FILTERS["hype_score_max"]
    )

# Функция для сканирования новых токенов (fallback)
def scan_new_tokens_fallback():
    url = "https://api.dexscreener.com/latest/dex/search?q=solana"
    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        for pair in data.get("pairs", []):
            token_address = pair.get("baseToken", {}).get("address")
            if token_address and token_address not in FILTERS["tokens_to_monitor"]:
                token_data = get_token_data(token_address)
                if token_data and len(FILTERS["tokens_to_monitor"]) < FILTERS["max_tokens"] and matches_filters(token_data):
                    FILTERS["tokens_to_monitor"].append(token_address)
                    logging.info(f"Added new token: {token_address}")

# Функция для проверки дипа
def check_for_dip(token_address):
    token_data = get_token_data(token_address)
    if not token_data:
        return False
    
    current_price = token_data["price"]
    previous_price = price_history.get(token_address, current_price)
    price_history[token_address] = current_price
    
    dip_percentage = (previous_price - current_price) / previous_price if previous_price > 0 else 0
    return dip_percentage >= TRADE_SETTINGS["dip_threshold"]

# Функция покупки (использует выбранный провайдер)
def buy_token(token_address, amount_sol):
    if not SWAP_ENABLED:
        logging.info("Swaps disabled")
        return False
    
    amount_lamports = int(amount_sol * 10**9)
    input_mint = "So11111111111111111111111111111111111111112"
    output_mint = token_address
    
    quote = swap_provider.quote(input_mint, output_mint, amount_lamports)
    if not quote:
        return False
    
    result = swap_provider.swap(quote)
    if result:
        open_positions[token_address] = {
            "buy_price": get_token_data(token_address)["price"],
            "amount": amount_sol,
            "timestamp": datetime.now()
        }
        logging.info(f"Bought {amount_sol} SOL of {token_address} via {SWAP_PROVIDER}")
        return True
    return False

# Функция продажи
def sell_token(token_address):
    if not SWAP_ENABLED or token_address not in open_positions:
        return False
    
    position = open_positions[token_address]
    amount_tokens = position["amount"]
    amount_lamports = int(amount_tokens * 10**6)
    
    input_mint = token_address
    output_mint = "So11111111111111111111111111111111111111112"
    
    quote = swap_provider.quote(input_mint, output_mint, amount_lamports)
    if not quote:
        return False
    
    result = swap_provider.swap(quote)
    if result:
        del open_positions[token_address]
        logging.info(f"Sold {token_address} via {SWAP_PROVIDER}")
        return True
    return False

# Основная функция мониторинга
def monitor_tokens():
    scan_new_tokens_fallback()
    for token in FILTERS["tokens_to_monitor"]:
        if check_for_dip(token):
            logging.info(f"Dip detected for {token}")
            if buy_token(token, TRADE_SETTINGS["trade_amount_sol"]):
                schedule.every(TRADE_SETTINGS["sell_after_minutes"]).minutes.do(sell_token, token)

# Асинхронный основной цикл
async def main():
    schedule.every(5).seconds.do(scan_new_tokens_fallback)
    schedule.every(1).seconds.do(monitor_tokens)
    
    while True:
        schedule.run_pending()
        await asyncio.sleep(0.1)

if __name__ == "__main__":
    asyncio.run(main())