# Пошаговая инструкция по установке на Ubuntu сервер

## 1. Подготовка сервера
- Обновите систему: `sudo apt update && sudo apt upgrade -y`
- Установите Python 3.9+: `sudo apt install python3 python3-pip -y`
- Установите Git: `sudo apt install git -y`

## 2. Клонирование и установка
- Клонируйте репозиторий: `git clone <your-repo-url> && cd solana-bot`
- Установите зависимости: `pip install -r requirements.txt` (создайте файл с: solana, requests, websockets, flask, grpcio, schedule)
- Опционально: `pip install jupiter-python-sdk` для полного SDK.
- Создайте .env файл: `nano .env`

## 3. Настройка
- Откройте config.py и настройте:
- Критические: SOLANA_RPC_URL (используйте Helius для production), PRIVATE_KEY.
- Главные: FILTERS (мин/макс объём), TRADE_SETTINGS (dip_threshold, trade_amount), JUPITER_SETTINGS (slippage_bps).
- Побочные: COPY_TRADING_SETTINGS (commission_percent), API_SETTINGS.
SOLANA_PRIVATE_KEY=your_private_key_hex_here SOLANA_PUBLIC_KEY=your_public_key_here JUPITER_API_KEY=optional_jupiter_key BIRDEYE_API_KEY=optional_birdeye_key
## 4. Запуск
- Запустите веб-интерфейс: `python web_app.py` (доступен на http://localhost:5000)
- Настройте через UI: Добавьте фильтры, кошельки для копитрейдинга.
- Запустите бота: В UI нажмите "Start Bot".

## 5. Совершение первых сделок
- На devnet: Измените RPC на https://api.devnet.solana.com.
- Добавьте тестовые токены в FILTERS["tokens_to_monitor"].
- Запустите, проверьте логи.
- Для реальных: Перейдите на mainnet, добавьте SOL в кошелёк, протестируйте малые суммы.

## 6. Мониторинг
- Логи: В терминале или файле.
- UI: Проверяйте позиции в вкладках.
- Остановите: Ctrl+C или "Stop Bot".

## 7. Тестирование
- Проверьте на devnet с тестовыми токенами.
- Мониторьте логи на ошибки.
- Тестируйте свапы с малыми суммами.

## 8. Безопасность
- Не храните приватные ключи в открытом виде.
- Используйте VPN для доступа к серверу.
- Регулярно обновляйте зависимости.

## 9. Troubleshooting
- Ошибка подключения: Проверьте RPC URL.
- Свапы не работают: Проверьте баланс SOL и slippage.
- UI не загружается: Проверьте порт 5000.

## 10. Production deployment
- Используйте systemd для автозапуска: Создайте service файл.
- Настройте nginx для reverse proxy.
- Добавьте SSL сертификат.
- Мониторьте с помощью logrotate.