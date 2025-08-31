# web_app.py
from flask import Flask, request, jsonify
from config import FILTERS, TRADE_SETTINGS, API_SETTINGS, COPY_TRADING_SETTINGS, SWAP_PROVIDER, SWAP_ENABLED
import subprocess
import threading

app = Flask(__name__)

def run_bot():
    subprocess.Popen(['python', 'bot.py'])

@app.route('/')
def index():
    tokens_list = "<br>".join(FILTERS['tokens_to_monitor'])"
    dex_list = ",".join(FILTERS['dex_filter'])
    wallets_list = "<br>".join(COPY_TRADING_SETTINGS['target_wallets'])"
    
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Solana Dip & Copy Trading Bot</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 20px; }}
            .tab {{ overflow: hidden; border: 1px solid #ccc; background-color: #f1f1f1; }}
            .tab button {{ background-color: inherit; float: left; border: none; outline: none; cursor: pointer; padding: 14px 16px; transition: 0.3s; }}
            .tab button:hover {{ background-color: #ddd; }}
            .tab button.active {{ background-color: #ccc; }}
            .tabcontent {{ display: none; padding: 6px 12px; border: 1px solid #ccc; border-top: none; }}
            form {{ margin-bottom: 20px; }}
            input, select {{ margin: 5px; padding: 5px; }}
            button {{ padding: 10px; background-color: #4CAF50; color: white; border: none; cursor: pointer; }}
            button:hover {{ background-color: #45a049; }}
        </style>
    </head>
    <body>
        <h1>Solana Dip & Copy Trading Bot</h1>
        
        <div class="tab">
            <button class="tablinks" onclick="openTab(event, 'DipBot')">Dip Bot</button>
            <button class="tablinks" onclick="openTab(event, 'CopyTrading')">Copy Trading</button>
            <button class="tablinks" onclick="openTab(event, 'SwapProviders')">Swap Providers</button>
        </div>
        
        <div id="DipBot" class="tabcontent" style="display:block;">
            <h2>Dip Bot Settings</h2>
            <h3>Current Tokens ({len(FILTERS['tokens_to_monitor'])}):</h3>
            <div>{tokens_list}</div>
            
            <h3>API Settings</h3>
            Primary API: <select name="primary_api">
                <option value="dexscreener" {"selected" if API_SETTINGS["primary_api"] == "dexscreener" else ""}>DexScreener</option>
                <option value="birdeye" {"selected" if API_SETTINGS["primary_api"] == "birdeye" else ""}>Birdeye</option>
            </select><br>
            
            <form action="/update_filters" method="post">
                <!-- Фильтры (как раньше) -->
                <h3>Volume Filters</h3>
                Min Volume: <input type="number" name="min_volume" value="{FILTERS['min_volume']}"><br>
                <!-- ... (остальные поля) -->
                <button type="submit">Update Filters</button>
            </form>
        </div>
        
        <div id="CopyTrading" class="tabcontent">
            <h2>Copy Trading Settings</h2>
            <h3>Target Wallets:</h3>
            <div>{wallets_list}</div>
            
            <form action="/update_copy_trading" method="post">
                <!-- Настройки копитрейдинга (как раньше) -->
                <h3>General</h3>
                Enabled: <input type="checkbox" name="enabled" {"checked" if COPY_TRADING_SETTINGS["enabled"] else ""}><br>
                <!-- ... (остальные поля) -->
                <button type="submit">Update Copy Trading</button>
            </form>
        </div>
        
        <div id="SwapProviders" class="tabcontent">
            <h2>Swap Providers</h2>
            <form action="/update_swap" method="post">
                <h3>Provider Selection</h3>
                Swap Provider: <select name="swap_provider">
                    <option value="jupiter" {"selected" if SWAP_PROVIDER == "jupiter" else ""}>Jupiter</option>
                    <option value="raydium" {"selected" if SWAP_PROVIDER == "raydium" else ""}>Raydium</option>
                    <option value="orca" {"selected" if SWAP_PROVIDER == "orca" else ""}>Orca</option>
                </select><br>
                Enabled: <input type="checkbox" name="swap_enabled" {"checked" if SWAP_ENABLED else ""}><br>
                <button type="submit">Update Swap Provider</button>
            </form>
        </div>
        
        <br><button onclick="start_bot()">Start Bot</button>
        <button onclick="stop_bot()">Stop Bot</button>
        
        <script>
            function openTab(evt, tabName) {{
                var i, tabcontent, tablinks;
                tabcontent = document.getElementsByClassName("tabcontent");
                for (i = 0; i < tabcontent.length; i++) {{
                    tabcontent[i].style.display = "none";
                }}
                tablinks = document.getElementsByClassName("tablinks");
                for (i = 0; i < tablinks.length; i++) {{
                    tablinks[i].className = tablinks[i].className.replace(" active", "");
                }}
                document.getElementById(tabName).style.display = "block";
                evt.currentTarget.className += " active";
            }}
            
            function start_bot() {{
                fetch('/start_bot').then(response => response.text()).then(data => alert(data));
            }}
            function stop_bot() {{
                fetch('/stop_bot').then(response => response.text()).then(data => alert(data));
            }}
        </script>
    </body>
    </html>
    """

@app.route('/update_filters', methods=['POST'])
def update_filters():
    # Обновление API и фильтров (как раньше)
    API_SETTINGS["primary_api"] = request.form.get("primary_api", "dexscreener")
    FILTERS['min_volume'] = float(request.form['min_volume'])
    # ... (остальные обновления)
    return jsonify({"status": "updated"})

@app.route('/update_copy_trading', methods=['POST'])
def update_copy_trading():
    COPY_TRADING_SETTINGS["enabled"] = "enabled" in request.form
    COPY_TRADING_SETTINGS["copy_buy_enabled"] = "copy_buy_enabled" in request.form
    COPY_TRADING_SETTINGS["copy_sell_enabled"] = "copy_sell_enabled" in request.form
    COPY_TRADING_SETTINGS["commission_percent"] = float(request.form['commission_percent'])
    COPY_TRADING_SETTINGS["max_copy_amount_sol"] = float(request.form['max_copy_amount_sol'])
    COPY_TRADING_SETTINGS["min_tx_amount_sol"] = float(request.form['min_tx_amount_sol'])
    COPY_TRADING_SETTINGS["delay_ms"] = int(request.form['delay_ms'])
    COPY_TRADING_SETTINGS["auto_sell_enabled"] = "auto_sell_enabled" in request.form
    COPY_TRADING_SETTINGS["auto_sell_delay_hours"] = int(request.form['auto_sell_delay_hours'])
    COPY_TRADING_SETTINGS["auto_sell_profit_percent"] = float(request.form['auto_sell_profit_percent'])
    COPY_TRADING_SETTINGS["target_wallets"] = request.form['target_wallets'].split(',') if request.form['target_wallets'] else []
    return jsonify({"status": "updated"})

@app.route('/update_swap', methods=['POST'])
def update_swap():
    global SWAP_PROVIDER, SWAP_ENABLED
    SWAP_PROVIDER = request.form.get("swap_provider", "jupiter")
    SWAP_ENABLED = "swap_enabled" in request.form
    return jsonify({"status": "updated"})

@app.route('/start_bot')
def start_bot():
    threading.Thread(target=run_bot).start()
    return "Bot started in background"

@app.route('/stop_bot')
def stop_bot():
    return "Bot stop requested (implement kill logic)"

if __name__ == '__main__':
    app.run(debug=True)