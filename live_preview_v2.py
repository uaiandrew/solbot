# live_preview_v2.py - Live превью системы с версионированием
from flask import Flask, render_template_string, request, jsonify, send_from_directory
import os
import json
import markdown
import shutil
import glob
from datetime import datetime
import subprocess
import threading
import time

app = Flask(__name__)

# Система версионирования
VERSIONS_DIR = "versions"
VERSION_HISTORY_FILE = "version_history.json"
MAX_VERSIONS = 3

def ensure_versions_dir():
    if not os.path.exists(VERSIONS_DIR):
        os.makedirs(VERSIONS_DIR)

def load_version_history():
    if os.path.exists(VERSION_HISTORY_FILE):
        try:
            with open(VERSION_HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return []

def save_version_history(history):
    with open(VERSION_HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=2, ensure_ascii=False)

def get_project_stats():
    files = glob.glob("*.py") + glob.glob("*.md") + glob.glob("*.txt")
    total_lines = 0
    for file in files:
        try:
            with open(file, 'r', encoding='utf-8') as f:
                total_lines += len(f.readlines())
        except:
            pass
    
    return {
        'files': len(files),
        'lines': total_lines,
        'completion': 85
    }

def create_version_backup(description="Auto backup"):
    ensure_versions_dir()
    history = load_version_history()
    
    # Создаем новую версию
    version_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    version_dir = os.path.join(VERSIONS_DIR, version_id)
    os.makedirs(version_dir)
    
    # Копируем все файлы проекта
    files_to_backup = glob.glob("*.py") + glob.glob("*.md") + glob.glob("*.txt") + glob.glob("*.html")
    backed_up_files = []
    
    for file in files_to_backup:
        if os.path.exists(file):
            shutil.copy2(file, version_dir)
            backed_up_files.append(file)
    
    # Добавляем в историю
    version_info = {
        "id": version_id,
        "timestamp": datetime.now().isoformat(),
        "description": description,
        "files": backed_up_files,
        "stats": get_project_stats()
    }
    
    history.insert(0, version_info)
    
    # Ограничиваем количество версий
    if len(history) > MAX_VERSIONS:
        # Удаляем старые версии
        for old_version in history[MAX_VERSIONS:]:
            old_dir = os.path.join(VERSIONS_DIR, old_version["id"])
            if os.path.exists(old_dir):
                shutil.rmtree(old_dir)
        history = history[:MAX_VERSIONS]
    
    save_version_history(history)
    return version_id

def restore_version(version_id):
    version_dir = os.path.join(VERSIONS_DIR, version_id)
    if not os.path.exists(version_dir):
        return False
    
    # Создаем бэкап текущего состояния перед восстановлением
    create_version_backup("Before restore to " + version_id)
    
    # Восстанавливаем файлы
    for file in os.listdir(version_dir):
        src = os.path.join(version_dir, file)
        dst = file
        if os.path.isfile(src):
            shutil.copy2(src, dst)
    
    return True

# HTML шаблон с версионированием
PREVIEW_TEMPLATE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Solana Bot - Live Preview & Version Control</title>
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
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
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
        
        .version-control {
            padding: 20px;
        }
        
        .version-item {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 10px;
            padding: 15px;
            margin-bottom: 15px;
            border-left: 4px solid #667eea;
        }
        
        .version-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }
        
        .version-id {
            font-weight: bold;
            color: #667eea;
        }
        
        .version-date {
            color: #888;
            font-size: 12px;
        }
        
        .version-description {
            margin: 10px 0;
            color: #333;
        }
        
        .version-stats {
            display: flex;
            gap: 15px;
            margin: 10px 0;
            font-size: 12px;
            color: #666;
        }
        
        .restore-btn {
            background: linear-gradient(135deg, #28a745 0%, #20c997 100%);
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 15px;
            cursor: pointer;
            font-size: 12px;
            transition: all 0.3s ease;
        }
        
        .restore-btn:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 10px rgba(40, 167, 69, 0.3);
        }
        
        .create-version-form {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
        }
        
        .create-version-form input {
            width: 100%;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 5px;
            margin-bottom: 10px;
        }
        
        .create-version-form button {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 5px;
            cursor: pointer;
        }
        
        .footer {
            position: fixed;
            bottom: 20px;
            right: 20px;
            display: flex;
            gap: 10px;
            align-items: center;
        }
        
        .edit-btn, .version-btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            padding: 12px 24px;
            border-radius: 25px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            transition: all 0.3s ease;
            box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
        }
        
        .edit-btn:hover, .version-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(102, 126, 234, 0.4);
        }
        
        .status-bar {
            background: rgba(46, 204, 113, 0.9);
            color: white;
            padding: 10px 20px;
            border-radius: 25px;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
            font-weight: 500;
            font-size: 12px;
        }
        
        @media (max-width: 768px) {
            .container { padding: 10px; }
            .header h1 { font-size: 2em; }
            .tabs { flex-direction: column; }
            .tab { margin: 2px 0; }
            .content { padding: 20px; }
            .footer { position: relative; bottom: auto; right: auto; margin: 20px 0; }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 Solana Trading Bot</h1>
            <p>Live Preview & Version Control System</p>
            <div class="stats-grid">
                <div class="stat-card">
                    <h3 id="file-count">{{ file_count }}</h3>
                    <p>📁 Project Files</p>
                </div>
                <div class="stat-card">
                    <h3 id="code-lines">{{ code_lines }}</h3>
                    <p>💻 Lines of Code</p>
                </div>
                <div class="stat-card">
                    <h3>85%</h3>
                    <p>🎯 Completion</p>
                </div>
                <div class="stat-card">
                    <h3 id="version-count">{{ version_count }}</h3>
                    <p>🔄 Versions</p>
                </div>
            </div>
        </div>
        
        <div class="tabs">
            <button class="tab active" onclick="showTab('overview')">📋 Project Overview</button>
            <button class="tab" onclick="showTab('review')">🔍 Detailed Review</button>
            <button class="tab" onclick="showTab('optimization')">⚡ Optimization Plan</button>
            <button class="tab" onclick="showTab('versions')">🔄 Version Control</button>
            <button class="tab" onclick="showTab('config')">⚙️ Configuration</button>
            <button class="tab" onclick="showTab('bot')">🤖 Bot Engine</button>
            <button class="tab" onclick="showTab('copy')">📊 Copy Trading</button>
            <button class="tab" onclick="showTab('swap')">🔄 Swap Providers</button>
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
            
            <div id="versions" class="tab-content">
                <div class="version-control">
                    <h2>🔄 Version Control System</h2>
                    
                    <div class="create-version-form">
                        <h3>Create New Version</h3>
                        <input type="text" id="version-description" placeholder="Version description..." value="Manual backup {{ current_time }}">
                        <button onclick="createVersion()">💾 Create Version</button>
                    </div>
                    
                    <h3>Version History (Last {{ version_count }} versions)</h3>
                    <div id="version-list">
                        {% if versions %}
                            {% for version in versions %}
                            <div class="version-item">
                                <div class="version-header">
                                    <div class="version-id">Version: {{ version.id }}</div>
                                    <div class="version-date">{{ version.timestamp }}</div>
                                </div>
                                <div class="version-description">{{ version.description }}</div>
                                <div class="version-stats">
                                    <span>📁 {{ version.stats.files }} files</span>
                                    <span>📄 {{ version.stats.lines }} lines</span>
                                    <span>🎯 {{ version.stats.completion }}% complete</span>
                                </div>
                                <button class="restore-btn" onclick="restoreVersion('{{ version.id }}')">
                                    🔄 Restore This Version
                                </button>
                            </div>
                            {% endfor %}
                        {% else %}
                            <p>No versions created yet. Create your first version above.</p>
                        {% endif %}
                    </div>
                </div>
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
        </div>
    </div>
    
    <div class="footer">
        <button class="edit-btn" onclick="openEditor()">✏️ Edit Files</button>
        <button class="version-btn" onclick="quickCreateVersion()">💾 Quick Save</button>
        <div class="status-bar">
            🟢 Live Preview Active - Last Updated: {{ last_updated }}
        </div>
    </div>
    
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
            
            // Reload versions if versions tab is selected
            if (tabName === 'versions') {
                loadVersions();
            }
        }
        
        function openEditor() {
            window.open('/editor', '_blank');
        }
        
        async function createVersion() {
            const description = document.getElementById('version-description').value;
            if (!description.trim()) {
                alert('Введите описание версии');
                return;
            }
            
            try {
                const response = await fetch('/api/create_version', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ description })
                });
                
                const result = await response.json();
                if (result.success) {
                    alert('Версия создана: ' + result.version_id);
                    loadVersions();
                    document.getElementById('version-description').value = 'Manual backup ' + new Date().toLocaleString();
                } else {
                    alert('Ошибка создания версии');
                }
            } catch (error) {
                console.error('Error creating version:', error);
                alert('Ошибка создания версии');
            }
        }
        
        async function quickCreateVersion() {
            const description = 'Quick save ' + new Date().toLocaleString();
            
            try {
                const response = await fetch('/api/create_version', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ description })
                });
                
                const result = await response.json();
                if (result.success) {
                    alert('Версия создана: ' + result.version_id);
                    updateVersionCount();
                } else {
                    alert('Ошибка создания версии');
                }
            } catch (error) {
                console.error('Error creating version:', error);
                alert('Ошибка создания версии');
            }
        }
        
        async function restoreVersion(versionId) {
            if (!confirm('Восстановить версию ' + versionId + '? Текущие изменения будут сохранены как новая версия.')) {
                return;
            }
            
            try {
                const response = await fetch('/api/restore_version', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ version_id: versionId })
                });
                
                const result = await response.json();
                if (result.success) {
                    alert('Версия восстановлена: ' + versionId);
                    location.reload();
                } else {
                    alert('Ошибка восстановления версии');
                }
            } catch (error) {
                console.error('Error restoring version:', error);
                alert('Ошибка восстановления версии');
            }
        }
        
        async function loadVersions() {
            try {
                const response = await fetch('/api/versions');
                const versions = await response.json();
                
                const versionList = document.getElementById('version-list');
                if (versions.length === 0) {
                    versionList.innerHTML = '<p>No versions created yet. Create your first version above.</p>';
                } else {
                    let html = '';
                    versions.forEach(version => {
                        const date = new Date(version.timestamp).toLocaleString();
                        html += `
                            <div class="version-item">
                                <div class="version-header">
                                    <div class="version-id">Version: ${version.id}</div>
                                    <div class="version-date">${date}</div>
                                </div>
                                <div class="version-description">${version.description}</div>
                                <div class="version-stats">
                                    <span>📁 ${version.stats.files} files</span>
                                    <span>📄 ${version.stats.lines} lines</span>
                                    <span>🎯 ${version.stats.completion}% complete</span>
                                </div>
                                <button class="restore-btn" onclick="restoreVersion('${version.id}')">
                                    🔄 Restore This Version
                                </button>
                            </div>
                        `;
                    });
                    versionList.innerHTML = html;
                }
                
                updateVersionCount();
            } catch (error) {
                console.error('Error loading versions:', error);
            }
        }
        
        async function updateVersionCount() {
            try {
                const response = await fetch('/api/versions');
                const versions = await response.json();
                document.getElementById('version-count').textContent = versions.length;
            } catch (error) {
                console.error('Error updating version count:', error);
            }
        }
        
        // Auto-refresh every 30 seconds
        setInterval(() => {
            updateVersionCount();
        }, 30000);
        
        // Initial load
        updateVersionCount();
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
    
    # Статистика
    file_count = len(get_project_files())
    code_lines = count_lines_of_code()
    last_updated = datetime.now().strftime('%H:%M:%S')
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Версии
    versions = load_version_history()
    version_count = len(versions)
    
    return render_template_string(PREVIEW_TEMPLATE,
        overview_content=overview_content,
        review_content=review_content,
        optimization_content=optimization_content,
        config_content=config_content,
        bot_content=bot_content,
        copy_content=copy_content,
        swap_content=swap_content,
        file_count=file_count,
        code_lines=code_lines,
        last_updated=last_updated,
        current_time=current_time,
        versions=versions,
        version_count=version_count
    )

@app.route('/editor')
def editor():
    """Страница редактора файлов"""
    files = get_project_files()
    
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
    stats = get_project_stats()
    stats['versions'] = load_version_history()
    return jsonify(stats)

@app.route('/api/files')
def api_files():
    """API для получения списка файлов"""
    return jsonify(get_project_files())

@app.route('/api/versions')
def api_versions():
    """API для получения списка версий"""
    return jsonify(load_version_history())

@app.route('/api/create_version', methods=['POST'])
def api_create_version():
    """API для создания новой версии"""
    data = request.get_json() or {}
    description = data.get('description', 'Manual backup')
    version_id = create_version_backup(description)
    return jsonify({'success': True, 'version_id': version_id})

@app.route('/api/restore_version', methods=['POST'])
def api_restore_version():
    """API для восстановления версии"""
    data = request.get_json() or {}
    version_id = data.get('version_id')
    
    if not version_id:
        return jsonify({'success': False, 'error': 'Version ID required'})
    
    success = restore_version(version_id)
    return jsonify({'success': success})

if __name__ == '__main__':
    print("🚀 Starting Solana Bot Live Preview with Version Control...")
    print("📱 Open http://localhost:5002 in your browser")
    print("✏️  Use the editor to make changes to files")
    print("🔄 Version control system with 3 backup slots")
    print("💾 Quick save and restore functionality")
    
    # Создаем первую версию при запуске
    create_version_backup("Initial version - System startup")
    
    app.run(host='0.0.0.0', port=5002, debug=True)
