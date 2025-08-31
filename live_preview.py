# live_preview.py - Live превью системы для просмотра и редактирования проекта
from flask import Flask, render_template_string, request, jsonify, send_from_directory
import os
import json
import markdown
from datetime import datetime
import subprocess
import threading
import time

app = Flask(__name__)

# HTML шаблон для live превью
PREVIEW_TEMPLATE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Solana Bot - Live Preview & Editor</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            color: #333;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        
        .header {
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 30px;
            margin-bottom: 30px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
            text-align: center;
        }
        
        .header h1 {
            color: #2c3e50;
            font-size: 2.5em;
            margin-bottom: 10px;
            background: linear-gradient(45deg, #667eea, #764ba2);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .header p {
            color: #7f8c8d;
            font-size: 1.2em;
        }
        
        .tabs {
            display: flex;
            background: rgba(255, 255, 255, 0.9);
            border-radius: 15px;
            padding: 10px;
            margin-bottom: 20px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
            overflow-x: auto;
        }
        
        .tab {
            padding: 15px 25px;
            margin: 0 5px;
            border: none;
            background: transparent;
            border-radius: 10px;
            cursor: pointer;
            transition: all 0.3s ease;
            font-weight: 500;
            white-space: nowrap;
        }
        
        .tab:hover {
            background: rgba(102, 126, 234, 0.1);
            transform: translateY(-2px);
        }
        
        .tab.active {
            background: linear-gradient(45deg, #667eea, #764ba2);
            color: white;
            box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
        }
        
        .content {
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
            min-height: 600px;
        }
        
        .tab-content {
            display: none;
        }
        
        .tab-content.active {
            display: block;
            animation: fadeIn 0.3s ease;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .markdown-content {
            line-height: 1.8;
        }
        
        .markdown-content h1, .markdown-content h2, .markdown-content h3 {
            color: #2c3e50;
            margin: 30px 0 15px 0;
            padding-bottom: 10px;
            border-bottom: 2px solid #ecf0f1;
        }
        
        .markdown-content h1 { font-size: 2.2em; }
        .markdown-content h2 { font-size: 1.8em; }
        .markdown-content h3 { font-size: 1.4em; }
        
        .markdown-content p {
            margin: 15px 0;
            text-align: justify;
        }
        
        .markdown-content ul, .markdown-content ol {
            margin: 15px 0 15px 30px;
        }
        
        .markdown-content li {
            margin: 8px 0;
        }
        
        .markdown-content code {
            background: #f8f9fa;
            padding: 2px 6px;
            border-radius: 4px;
            font-family: 'Courier New', monospace;
            color: #e74c3c;
        }
        
        .markdown-content pre {
            background: #2c3e50;
            color: #ecf0f1;
            padding: 20px;
            border-radius: 10px;
            overflow-x: auto;
            margin: 20px 0;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
        }
        
        .markdown-content pre code {
            background: none;
            color: inherit;
            padding: 0;
        }
        
        .markdown-content blockquote {
            border-left: 4px solid #667eea;
            padding-left: 20px;
            margin: 20px 0;
            background: rgba(102, 126, 234, 0.05);
            padding: 15px 20px;
            border-radius: 0 10px 10px 0;
        }
        
        .status-bar {
            position: fixed;
            bottom: 20px;
            right: 20px;
            background: rgba(46, 204, 113, 0.9);
            color: white;
            padding: 10px 20px;
            border-radius: 25px;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
            font-weight: 500;
        }
        
        .edit-button {
            position: fixed;
            bottom: 80px;
            right: 20px;
            background: linear-gradient(45deg, #667eea, #764ba2);
            color: white;
            border: none;
            padding: 15px 25px;
            border-radius: 25px;
            cursor: pointer;
            box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
            font-weight: 500;
            transition: all 0.3s ease;
        }
        
        .edit-button:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(102, 126, 234, 0.4);
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }
        
        .stat-card {
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            padding: 25px;
            border-radius: 15px;
            text-align: center;
            box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
        }
        
        .stat-card h3 {
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        
        .stat-card p {
            opacity: 0.9;
            font-size: 1.1em;
        }
        
        .progress-bar {
            background: rgba(255, 255, 255, 0.2);
            height: 8px;
            border-radius: 4px;
            margin: 15px 0;
            overflow: hidden;
        }
        
        .progress-fill {
            height: 100%;
            background: rgba(255, 255, 255, 0.8);
            border-radius: 4px;
            transition: width 0.3s ease;
        }
        
        .emoji { font-size: 1.2em; margin-right: 8px; }
        
        @media (max-width: 768px) {
            .container { padding: 10px; }
            .header h1 { font-size: 2em; }
            .tabs { flex-direction: column; }
            .tab { margin: 2px 0; }
            .content { padding: 20px; }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 Solana Trading Bot</h1>
            <p>Live Preview & Development Environment</p>
            <div class="stats-grid">
                <div class="stat-card">
                    <h3>{{ file_count }}</h3>
                    <p>📁 Project Files</p>
                </div>
                <div class="stat-card">
                    <h3>{{ code_lines }}</h3>
                    <p>💻 Lines of Code</p>
                </div>
                <div class="stat-card">
                    <h3>85%</h3>
                    <p>🎯 Completion</p>
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: 85%"></div>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="tabs">
            <button class="tab active" onclick="showTab('overview')">📋 Project Overview</button>
            <button class="tab" onclick="showTab('review')">🔍 Detailed Review</button>
            <button class="tab" onclick="showTab('optimization')">⚡ Optimization Plan</button>
            <button class="tab" onclick="showTab('config')">⚙️ Configuration</button>
            <button class="tab" onclick="showTab('bot')">🤖 Bot Engine</button>
            <button class="tab" onclick="showTab('copy')">📊 Copy Trading</button>
            <button class="tab" onclick="showTab('swap')">🔄 Swap Providers</button>
            <button class="tab" onclick="showTab('webapp')">🌐 Web Interface</button>
        </div>
        
        <div class="content">
            <div id="overview" class="tab-content active">
                <div class="markdown-content">{{ overview_content | safe }}</div>
            </div>
            
            <div id="review" class="tab-content">
                <div class="markdown-content">{{ review_content | safe }}</div>
            </div>
            
            <div id="optimization" class="tab-content">
                <div class="markdown-content">{{ optimization_content | safe }}</div>
            </div>
            
            <div id="config" class="tab-content">
                <div class="markdown-content">
                    <h2>🔧 Configuration Settings</h2>
                    <pre><code>{{ config_content }}</code></pre>
                </div>
            </div>
            
            <div id="bot" class="tab-content">
                <div class="markdown-content">
                    <h2>🤖 Bot Engine Code</h2>
                    <pre><code>{{ bot_content }}</code></pre>
                </div>
            </div>
            
            <div id="copy" class="tab-content">
                <div class="markdown-content">
                    <h2>📊 Copy Trading Module</h2>
                    <pre><code>{{ copy_content }}</code></pre>
                </div>
            </div>
            
            <div id="swap" class="tab-content">
                <div class="markdown-content">
                    <h2>🔄 Swap Providers</h2>
                    <pre><code>{{ swap_content }}</code></pre>
                </div>
            </div>
            
            <div id="webapp" class="tab-content">
                <div class="markdown-content">
                    <h2>🌐 Web Application</h2>
                    <pre><code>{{ webapp_content }}</code></pre>
                </div>
            </div>
        </div>
    </div>
    
    <div class="status-bar">
        🟢 Live Preview Active - Last Updated: {{ last_updated }}
    </div>
    
    <button class="edit-button" onclick="openEditor()">
        ✏️ Edit Files
    </button>
    
    <script>
        function showTab(tabName) {
            // Hide all tab contents
            const contents = document.querySelectorAll('.tab-content');
            contents.forEach(content => content.classList.remove('active'));
            
            // Remove active class from all tabs
            const tabs = document.querySelectorAll('.tab');
            tabs.forEach(tab => tab.classList.remove('active'));
            
            // Show selected tab content
            document.getElementById(tabName).classList.add('active');
            
            // Add active class to clicked tab
            event.target.classList.add('active');
        }
        
        function openEditor() {
            window.open('/editor', '_blank');
        }
        
        // Auto-refresh every 30 seconds
        setInterval(() => {
            location.reload();
        }, 30000);
        
        // Smooth scrolling for internal links
        document.addEventListener('click', function(e) {
            if (e.target.tagName === 'A' && e.target.getAttribute('href').startsWith('#')) {
                e.preventDefault();
                const target = document.querySelector(e.target.getAttribute('href'));
                if (target) {
                    target.scrollIntoView({ behavior: 'smooth' });
                }
            }
        });
    </script>
</body>
</html>
"""

# Простой редактор файлов
EDITOR_TEMPLATE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>File Editor - Solana Bot</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #2c3e50;
            color: #ecf0f1;
            height: 100vh;
            display: flex;
            flex-direction: column;
        }
        
        .header {
            background: #34495e;
            padding: 15px 20px;
            border-bottom: 2px solid #3498db;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .file-selector {
            display: flex;
            align-items: center;
            gap: 15px;
        }
        
        select, button {
            padding: 8px 15px;
            border: none;
            border-radius: 5px;
            background: #3498db;
            color: white;
            cursor: pointer;
            font-size: 14px;
        }
        
        select:hover, button:hover {
            background: #2980b9;
        }
        
        .editor-container {
            flex: 1;
            display: flex;
        }
        
        .editor {
            flex: 1;
            background: #2c3e50;
            border: none;
            color: #ecf0f1;
            font-family: 'Courier New', monospace;
            font-size: 14px;
            line-height: 1.5;
            padding: 20px;
            resize: none;
            outline: none;
        }
        
        .status {
            background: #27ae60;
            color: white;
            padding: 10px 20px;
            text-align: center;
            font-weight: 500;
        }
    </style>
</head>
<body>
    <div class="header">
        <div class="file-selector">
            <label>📁 File:</label>
            <select id="fileSelect" onchange="loadFile()">
                {% for file in files %}
                <option value="{{ file }}">{{ file }}</option>
                {% endfor %}
            </select>
        </div>
        <div>
            <button onclick="saveFile()">💾 Save</button>
            <button onclick="window.close()">❌ Close</button>
        </div>
    </div>
    
    <div class="editor-container">
        <textarea id="editor" class="editor" placeholder="Select a file to edit..."></textarea>
    </div>
    
    <div class="status" id="status">
        Ready to edit files
    </div>
    
    <script>
        let currentFile = '';
        
        function loadFile() {
            const select = document.getElementById('fileSelect');
            const editor = document.getElementById('editor');
            const status = document.getElementById('status');
            
            currentFile = select.value;
            
            if (currentFile) {
                fetch(`/get_file/${currentFile}`)
                    .then(response => response.text())
                    .then(content => {
                        editor.value = content;
                        status.textContent = `Loaded: ${currentFile}`;
                    })
                    .catch(error => {
                        status.textContent = `Error loading ${currentFile}`;
                        status.style.background = '#e74c3c';
                    });
            }
        }
        
        function saveFile() {
            const editor = document.getElementById('editor');
            const status = document.getElementById('status');
            
            if (!currentFile) {
                status.textContent = 'No file selected';
                status.style.background = '#e74c3c';
                return;
            }
            
            fetch(`/save_file/${currentFile}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'text/plain',
                },
                body: editor.value
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    status.textContent = `Saved: ${currentFile}`;
                    status.style.background = '#27ae60';
                } else {
                    status.textContent = `Error saving ${currentFile}`;
                    status.style.background = '#e74c3c';
                }
            })
            .catch(error => {
                status.textContent = `Error saving ${currentFile}`;
                status.style.background = '#e74c3c';
            });
        }
        
        // Load first file by default
        window.onload = function() {
            const select = document.getElementById('fileSelect');
            if (select.options.length > 0) {
                loadFile();
            }
        };
        
        // Keyboard shortcuts
        document.addEventListener('keydown', function(e) {
            if (e.ctrlKey && e.key === 's') {
                e.preventDefault();
                saveFile();
            }
        });
    </script>
</body>
</html>
"""

def read_file_content(filename):
    """Чтение содержимого файла"""
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            return f.read()
    except:
        return f"Error reading {filename}"

def count_lines_of_code():
    """Подсчет строк кода"""
    total_lines = 0
    python_files = ['bot.py', 'config.py', 'copy_trading.py', 'swap_providers.py', 'web_app.py']
    
    for file in python_files:
        try:
            with open(file, 'r', encoding='utf-8') as f:
                total_lines += len(f.readlines())
        except:
            pass
    
    return total_lines

def get_project_files():
    """Получение списка файлов проекта"""
    files = []
    for file in os.listdir('.'):
        if file.endswith(('.py', '.md', '.txt')):
            files.append(file)
    return sorted(files)

@app.route('/')
def index():
    """Главная страница с live превью"""
    
    # Читаем markdown файлы
    overview_content = ""
    review_content = ""
    optimization_content = ""
    
    try:
        with open('PROJECT_OVERVIEW.md', 'r', encoding='utf-8') as f:
            overview_content = markdown.markdown(f.read(), extensions=['codehilite', 'fenced_code'])
    except:
        overview_content = "<p>PROJECT_OVERVIEW.md not found</p>"
    
    try:
        with open('PROJECT_REVIEW.md', 'r', encoding='utf-8') as f:
            review_content = markdown.markdown(f.read(), extensions=['codehilite', 'fenced_code'])
    except:
        review_content = "<p>PROJECT_REVIEW.md not found</p>"
    
    try:
        with open('OPTIMIZATION_PLAN.md', 'r', encoding='utf-8') as f:
            optimization_content = markdown.markdown(f.read(), extensions=['codehilite', 'fenced_code'])
    except:
        optimization_content = "<p>OPTIMIZATION_PLAN.md not found</p>"
    
    # Читаем код файлы
    config_content = read_file_content('config.py')
    bot_content = read_file_content('bot.py')
    copy_content = read_file_content('copy_trading.py')
    swap_content = read_file_content('swap_providers.py')
    webapp_content = read_file_content('web_app.py')
    
    # Статистика
    file_count = len(get_project_files())
    code_lines = count_lines_of_code()
    last_updated = datetime.now().strftime('%H:%M:%S')
    
    return render_template_string(PREVIEW_TEMPLATE,
        overview_content=overview_content,
        review_content=review_content,
        optimization_content=optimization_content,
        config_content=config_content,
        bot_content=bot_content,
        copy_content=copy_content,
        swap_content=swap_content,
        webapp_content=webapp_content,
        file_count=file_count,
        code_lines=code_lines,
        last_updated=last_updated
    )

@app.route('/editor')
def editor():
    """Страница редактора файлов"""
    files = get_project_files()
    return render_template_string(EDITOR_TEMPLATE, files=files)

@app.route('/get_file/<filename>')
def get_file(filename):
    """API для получения содержимого файла"""
    return read_file_content(filename)

@app.route('/save_file/<filename>', methods=['POST'])
def save_file(filename):
    """API для сохранения файла"""
    try:
        content = request.get_data(as_text=True)
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(content)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/stats')
def api_stats():
    """API для получения статистики проекта"""
    return jsonify({
        'file_count': len(get_project_files()),
        'code_lines': count_lines_of_code(),
        'last_updated': datetime.now().isoformat()
    })

@app.route('/api/files')
def api_files():
    """API для получения списка файлов"""
    return jsonify(get_project_files())

if __name__ == '__main__':
    print("🚀 Starting Solana Bot Live Preview...")
    print("📱 Open http://localhost:5001 in your browser")
    print("✏️  Use the editor to make changes to files")
    print("🔄 Page auto-refreshes every 30 seconds")
    
    app.run(host='0.0.0.0', port=5001, debug=True)
