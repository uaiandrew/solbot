# config.py
import os

# Настройки Solana
SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"
PRIVATE_KEY = os.getenv("SOLANA_PRIVATE_KEY")
PUBLIC_KEY = os.getenv("SOLANA_PUBLIC_KEY")
SOLANA_WS_URL = "wss://api.mainnet-beta.solana.com"
GRPC_ENDPOINT = "grpc.helius.xyz:443"

# Настройки API
API_SETTINGS = {
    "primary_api": "dexscreener",
    "backup_api": "birdeye",
    "birdeye_api_key": os.getenv("BIRDEYE_API_KEY", ""),
}

# Настройки свап-провайдеров
SWAP_PROVIDER = "jupiter"  # "jupiter", "raydium", "orca"
SWAP_ENABLED = True  # Включить/выключить свапы

JUPITER_SETTINGS = {
    "api_key": os.getenv("JUPITER_API_KEY", ""),
    "slippage_bps": 50,
    "fee_bps": 0,
    "max_retries": 3,
    "quote_url": "https://quote-api.jup.ag/v6/quote",
    "swap_url": "https://quote-api.jup.ag/v6/swap",
}

RAYDIUM_SETTINGS = {
    "program_id": "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8",
    "slippage_bps": 50,
}

ORCA_SETTINGS = {
    "program_id": "9W959DqEETiGZocYWCQPaJ6sBmUzgfxXfqGeTEdp3aQP",
    "slippage_bps": 50,
}

# Расширенные фильтры (GMGN-style)
FILTERS = {
    "min_volume": 10000,
    "max_volume": 1000000,
    "min_age_hours": 1,
    "max_age_hours": 168,
    "min_holders": 10,
    "max_holders": 10000,
    "min_market_cap": 1000,
    "max_market_cap": 10000000,
    "min_price_change_24h": -50.0,
    "max_price_change_24h": 100.0,
    "min_txns_24h": 100,
    "max_txns_24h": 10000,
    "min_liquidity": 5000,
    "max_liquidity": 500000,
    "min_price": 0.000001,
    "max_price": 1.0,
    "dex_filter": ["Raydium", "Pump.fun"],
    "tokens_to_monitor": ["So11111111111111111111111111111111111111112"],
    "max_tokens": 50,
    "min_fdv": 5000,
    "max_fdv": 5000000,
    "min_price_change_5m": -10.0,
    "max_price_change_5m": 20.0,
    "min_price_change_1h": -20.0,
    "max_price_change_1h": 50.0,
    "min_social_followers": 1000,
    "max_social_followers": 100000,
    "min_smart_money_volume": 5000,
    "max_smart_money_volume": 100000,
    "min_top_holders_concentration": 0.1,
    "max_top_holders_concentration": 0.8,
    "pump_fun_dev_bought_min": 0.1,
    "pump_fun_dev_bought_max": 10.0,
    "pump_fun_bonding_progress_min": 0.0,
    "pump_fun_bonding_progress_max": 1.0,
    "hype_score_min": 0,
    "hype_score_max": 100,
}

# Расширенные настройки торговли
TRADE_SETTINGS = {
    "trade_amount_sol": 0.1,
    "sell_after_minutes": 5,
    "dip_threshold": 0.1,
    "sell_threshold": 0.05,
    "stop_loss_percent": 0.1,
    "take_profit_percent": 0.2,
    "trailing_stop_percent": 0.05,
    "dca_enabled": True,
    "dca_parts": 3,
    "dca_interval_minutes": 2,
    "max_position_sol": 1.0,
    "max_open_positions": 10,
    "slippage_percent": 0.5,
    "gas_priority": "medium",
    "auto_sell_on_volume_drop": True,
    "volume_drop_threshold": 0.2,
    "auto_sell_on_time": True,
    "sell_time_hours": 24,
}

# Настройки копитрейдинга
COPY_TRADING_SETTINGS = {
    "enabled": True,
    "target_wallets": ["TargetWalletAddress1", "TargetWalletAddress2"],
    "copy_buy_enabled": True,
    "copy_sell_enabled": False,
    "commission_percent": 10.0,
    "max_copy_amount_sol": 0.5,
    "min_tx_amount_sol": 0.01,
    "delay_ms": 500,
    "auto_sell_enabled": True,
    "auto_sell_delay_hours": 1,
    "auto_sell_profit_percent": 5.0,
    "slippage_percent": 0.5,
    "gas_priority": "high",
}

# Кэш
price_history = {}
open_positions = {}
copy_positions = {}