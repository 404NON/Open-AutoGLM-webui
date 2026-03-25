from flask import Flask, render_template_string, request, jsonify, session
import subprocess
import sys
import os
import base64
from io import BytesIO
from PIL import Image

app = Flask(__name__)
app.secret_key = 'openautoglm-secret-key'

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from phone_agent import PhoneAgent
from phone_agent.model import ModelConfig
from phone_agent.agent import AgentConfig
from phone_agent.device_factory import DeviceType, get_device_factory, set_device_type
from phone_agent.adb import (
    ADBConnection,
    list_devices as adb_list_devices,
    tap,
    swipe,
    back,
    home,
    type_text,
    clear_text,
    get_screenshot,
    get_current_app,
    launch_app,
)

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AutoGLM 控制台</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: url('/static/background.png') no-repeat center center fixed;
            background-size: cover;
            min-height: 100vh;
            color: #fff;
        }

        .header {
            background: rgba(0, 0, 0, 0.8);
            padding: 20px 40px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            backdrop-filter: blur(10px);
        }

        .header h1 {
            font-size: 20px;
            font-weight: 500;
            color: #fff;
        }

        .status-badge {
            padding: 6px 14px;
            border-radius: 4px;
            font-size: 13px;
            background: #444;
            color: #fff;
        }

        .status-badge.connected {
            background: #fff;
            color: #000;
            border: 1px solid #fff;
        }

        .status-badge.disconnected {
            background: transparent;
            color: #fff;
            border: 1px solid #fff;
        }

        .container {
            display: flex;
            padding: 40px;
            gap: 40px;
            max-width: 1400px;
            margin: 0 auto;
        }

        .sidebar {
            width: 280px;
            flex-shrink: 0;
        }

        .main-content {
            flex: 1;
            min-width: 0;
        }

        .card {
            background: rgba(0, 0, 0, 0.6);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 8px;
            padding: 24px;
            margin-bottom: 24px;
        }

        .card h3 {
            font-size: 14px;
            font-weight: 500;
            margin-bottom: 20px;
            color: #fff;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        
        .form-group {
            margin-bottom: 16px;
        }

        .form-group label {
            display: block;
            font-size: 12px;
            color: rgba(255, 255, 255, 0.7);
            margin-bottom: 6px;
        }

        .device-select-wrapper {
            display: flex;
            align-items: center;
        }

        .device-select-wrapper select {
            flex: 1;
        }

        .form-group input,
        .form-group select {
            width: 100%;
            padding: 10px 12px;
            border-radius: 4px;
            border: 1px solid rgba(255, 255, 255, 0.3);
            background: rgba(255, 255, 255, 0.1);
            color: #fff;
            font-size: 14px;
        }

        .form-group input:focus,
        .form-group select:focus {
            outline: none;
            border-color: #fff;
        }

        .form-group select option {
            background: rgba(30, 30, 30, 0.95);
            color: #fff;
            padding: 10px;
        }

        .btn {
            padding: 12px 20px;
            border-radius: 4px;
            border: 1px solid #fff;
            cursor: pointer;
            font-size: 13px;
            background: #fff;
            color: #000;
            transition: all 0.2s;
            width: 100%;
        }

        .btn:hover {
            background: #ddd;
        }

        .btn-outline {
            background: transparent;
            color: #fff;
        }

        .btn-outline:hover {
            background: rgba(255, 255, 255, 0.2);
        }

        .tabs {
            display: flex;
            gap: 0;
            margin-bottom: 24px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.2);
        }

        .tab {
            padding: 12px 24px;
            cursor: pointer;
            background: transparent;
            color: rgba(255, 255, 255, 0.7);
            font-size: 14px;
            border: none;
            border-bottom: 2px solid transparent;
            transition: all 0.2s;
        }

        .tab.active {
            color: #fff;
            border-bottom-color: #fff;
        }

        .tab:hover {
            color: #fff;
        }

        .tab-content {
            display: none;
        }

        .tab-content.active {
            display: block;
        }

        .task-input {
            width: 100%;
            padding: 16px;
            border-radius: 4px;
            border: 1px solid rgba(255, 255, 255, 0.3);
            background: rgba(255, 255, 255, 0.1);
            color: #fff;
            font-size: 14px;
            min-height: 120px;
            resize: vertical;
            font-family: inherit;
        }
        
        .task-input:focus {
            outline: none;
            border-color: #fff;
        }

        .btn-group {
            display: flex;
            gap: 12px;
            margin-top: 16px;
        }

        .screenshot-container {
            background: rgba(0, 0, 0, 0.7);
            border-radius: 4px;
            padding: 16px;
            text-align: center;
            min-height: 250px;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .screenshot-container img {
            max-width: 100%;
            border-radius: 4px;
        }

        .screenshot-container .placeholder {
            color: rgba(255, 255, 255, 0.5);
            font-size: 13px;
        }

        .control-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 8px;
        }

        .control-grid .btn {
            padding: 10px;
        }

        .coord-inputs {
            display: flex;
            gap: 12px;
            margin-bottom: 12px;
        }

        .coord-inputs input {
            flex: 1;
            padding: 10px;
            border-radius: 4px;
            border: 1px solid rgba(255, 255, 255, 0.3);
            background: rgba(255, 255, 255, 0.1);
            color: #fff;
            text-align: center;
        }

        .history-item {
            padding: 14px;
            border-radius: 4px;
            background: rgba(255, 255, 255, 0.05);
            margin-bottom: 10px;
            border-left: 3px solid #fff;
        }

        .history-item.success {
            border-left-color: #fff;
        }

        .history-item.error {
            border-left-color: rgba(255, 255, 255, 0.5);
        }

        .history-item .time {
            font-size: 11px;
            color: rgba(255, 255, 255, 0.5);
        }

        .history-item .task {
            margin: 6px 0;
            font-size: 13px;
        }

        .history-item .result {
            font-size: 12px;
            color: rgba(255, 255, 255, 0.7);
        }

        .current-app {
            padding: 10px;
            background: rgba(0, 0, 0, 0.3);
            border-radius: 4px;
            margin-top: 12px;
            font-size: 12px;
            color: rgba(255, 255, 255, 0.7);
        }

        .toast {
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 14px 20px;
            border-radius: 4px;
            color: #000;
            background: #fff;
            z-index: 1000;
            animation: slideIn 0.2s ease;
        }
        
        @keyframes slideIn {
            from {
                transform: translateX(100%);
                opacity: 0;
            }
            to {
                transform: translateX(0);
                opacity: 1;
            }
        }
        
        @media (max-width: 1100px) {
            .container {
                flex-direction: column;
                padding: 20px;
            }
            .sidebar {
                width: 100%;
            }
            .control-grid {
                grid-template-columns: repeat(2, 1fr);
            }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>404NON-AutoGLM</h1>
        <div class="status-badge disconnected" id="connectionStatus">未连接</div>
    </div>
    
    <div class="container">
        <div class="sidebar">
            <div class="card">
                <h3>配置</h3>
                
                <div class="form-group">
                    <label>设备类型</label>
                    <select id="deviceType">
                        <option value="adb">ADB (Android)</option>
                        <option value="hdc">HDC (鸿蒙)</option>
                    </select>
                </div>
                
                <div class="form-group">
                    <label>API 地址</label>
                    <input type="text" id="baseUrl" value="https://open.bigmodel.cn/api/paas/v4">
                </div>
                
                <div class="form-group">
                    <label>模型名称</label>
                    <input type="text" id="modelName" value="AutoGLM-Phone">
                </div>
                
                <div class="form-group">
                    <label>API Key</label>
                    <input type="password" id="apiKey" value="">
                </div>
                
                <div class="form-group">
                    <label>设备ID</label>
                    <div class="device-select-wrapper">
                        <select id="deviceId">
                        </select>
                        <button class="btn btn-outline" onclick="refreshDevices()" style="margin-left: 8px; width: auto; padding: 6px 12px;">刷新设备</button>
                    </div>
                </div>

                <button class="btn" id="connectBtn" onclick="connect()">连接</button>
            </div>
            
            <div class="card">
                <h3>高级配置</h3>
                <div class="form-group">
                    <label>最大步数</label>
                    <input type="number" id="maxSteps" value="100" min="10" max="200">
                </div>
                <div class="form-group">
                    <label>语言</label>
                    <select id="lang">
                        <option value="cn">中文</option>
                        <option value="en">English</option>
                    </select>
                </div>
            </div>
        </div>
        
        <div class="main-content">
            <div class="tabs">
                <div class="tab active" onclick="switchTab('ai')">AI 自动化</div>
                <div class="tab" onclick="switchTab('adb')">ADB 控制</div>
                <div class="tab" onclick="switchTab('help')">帮助</div>
            </div>
            
            <div class="tab-content active" id="tab-ai">
                <div class="card">
                    <h3>任务输入</h3>
                    <textarea class="task-input" id="taskInput" placeholder="输入任务描述"></textarea>
                    <div class="btn-group">
                        <button class="btn" id="runBtn" onclick="runTask()" disabled>开始执行</button>
                        <button class="btn btn-outline" onclick="stopTask()" disabled>停止</button>
                    </div>
                </div>
                
                <div class="card">
                    <h3>执行历史</h3>
                    <div id="historyList">
                        <p style="color: rgba(255, 255, 255, 0.4); font-size: 13px;">暂无执行历史</p>
                    </div>
                </div>
            </div>
            
            <div class="tab-content" id="tab-adb">
                <div class="card">
                    <h3>实时屏幕</h3>
                    <div class="screenshot-container" id="screenshotContainer">
                        <span class="placeholder">点击刷新查看设备画面</span>
                    </div>
                    <button class="btn btn-outline" onclick="refreshScreenshot()" style="margin-top: 12px; width: auto;">刷新屏幕</button>
                    <div class="current-app" id="currentApp">当前应用: -</div>
                </div>
                
                <div class="card">
                    <h3>设备操作</h3>
                    <div class="control-grid">
                        <button class="btn btn-outline" onclick="sendAdbCommand('home')">主屏幕</button>
                        <button class="btn btn-outline" onclick="sendAdbCommand('back')">返回</button>
                        <button class="btn btn-outline" onclick="refreshDevices()">刷新设备</button>
                        <button class="btn btn-outline" onclick="sendAdbCommand('refresh')">重启ADB</button>
                    </div>
                </div>
                
                <div class="card">
                    <h3>点击坐标</h3>
                    <div class="coord-inputs">
                        <input type="number" id="coordX" placeholder="X" value="540">
                        <input type="number" id="coordY" placeholder="Y" value="960">
                    </div>
                    <button class="btn btn-outline" onclick="tapCoord()" style="width: auto;">点击</button>
                </div>
                
                <div class="card">
                    <h3>文本输入</h3>
                    <div class="form-group">
                        <input type="text" id="inputText" placeholder="输入文本">
                    </div>
                    <div class="btn-group">
                        <button class="btn btn-outline" onclick="typeText()" style="width: auto;">输入</button>
                        <button class="btn btn-outline" onclick="clearText()" style="width: auto;">清空</button>
                    </div>
                </div>
                
                <div class="card">
                    <h3>应用管理</h3>
                    <div class="form-group">
                        <input type="text" id="appPackage" placeholder="应用包名">
                    </div>
                    <button class="btn btn-outline" onclick="launchApp()" style="width: auto;">启动应用</button>
                </div>
                
                <div class="card">
                    <h3>ADB 连接</h3>
                    <div class="form-group">
                        <input type="text" id="remoteAddr" placeholder="远程地址，如 192.168.1.100:5555">
                    </div>
                    <div class="btn-group">
                        <button class="btn btn-outline" onclick="adbConnect()" style="width: auto;">连接</button>
                        <button class="btn btn-outline" onclick="adbDisconnect()" style="width: auto;">断开</button>
                    </div>
                </div>
            </div>
            
            <div class="tab-content" id="tab-help">
                <div class="card">
                    <h3>帮助信息</h3>
                    <div style="line-height: 1.8; font-size: 14px; color: rgba(255, 255, 255, 0.8);">
                        <p><strong>Open-AutoGLM</strong> 是一个 AI 手机自动化框架。</p>
                        <br>
                        <h4 style="font-size: 13px; margin-bottom: 10px; color: #fff;">使用步骤：</h4>
                        <ol style="margin-left: 20px;">
                            <li>配置模型 API 地址和 API Key</li>
                            <li>点击「连接」按钮初始化</li>
                            <li>输入任务描述并点击「开始执行」</li>
                        </ol>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <div id="toast" class="toast" style="display: none;"></div>
    
    <script>
        let isConnected = false;
        let isRunning = false;
        
        function showToast(message) {
            const toast = document.getElementById('toast');
            toast.textContent = message;
            toast.style.display = 'block';
            setTimeout(() => {
                toast.style.display = 'none';
            }, 2000);
        }
        
        function switchTab(tab) {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            event.target.classList.add('active');
            document.getElementById('tab-' + tab).classList.add('active');
        }
        
        function updateConnectionStatus(connected) {
            isConnected = connected;
            const status = document.getElementById('connectionStatus');
            const runBtn = document.getElementById('runBtn');
            if (connected) {
                status.textContent = '已连接';
                status.className = 'status-badge connected';
                runBtn.disabled = false;
            } else {
                status.textContent = '未连接';
                status.className = 'status-badge disconnected';
                runBtn.disabled = true;
            }
        }
        
        async function connect() {
            const btn = document.getElementById('connectBtn');
            btn.disabled = true;
            btn.textContent = '连接中...';
            
            try {
                const response = await fetch('/api/connect', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        base_url: document.getElementById('baseUrl').value,
                        model: document.getElementById('modelName').value,
                        api_key: document.getElementById('apiKey').value,
                        device_id: document.getElementById('deviceId').value,
                        max_steps: parseInt(document.getElementById('maxSteps').value),
                        lang: document.getElementById('lang').value,
                        device_type: document.getElementById('deviceType').value
                    })
                });
                
                const data = await response.json();
                if (data.success) {
                    updateConnectionStatus(true);
                    showToast('连接成功');
                } else {
                    showToast('连接失败: ' + data.error);
                }
            } catch (e) {
                showToast('连接失败: ' + e.message);
            }
            
            btn.disabled = false;
            btn.textContent = '连接';
        }
        
        async function runTask() {
            const task = document.getElementById('taskInput').value.trim();
            if (!task) {
                showToast('请输入任务描述');
                return;
            }
            
            isRunning = true;
            document.getElementById('runBtn').disabled = true;
            document.getElementById('runBtn').textContent = '执行中...';
            
            try {
                const response = await fetch('/api/run', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({task: task})
                });
                
                const data = await response.json();
                if (data.success) {
                    showToast('任务完成');
                    addHistoryItem(task, data.result, 'success');
                } else {
                    showToast('任务失败');
                    addHistoryItem(task, data.error, 'error');
                }
            } catch (e) {
                showToast('任务失败');
                addHistoryItem(task, e.message, 'error');
            }
            
            isRunning = false;
            document.getElementById('runBtn').disabled = false;
            document.getElementById('runBtn').textContent = '开始执行';
        }
        
        function stopTask() {
            showToast('停止功能开发中...');
        }
        
        function addHistoryItem(task, result, status) {
            const list = document.getElementById('historyList');
            const now = new Date();
            const time = now.getHours().toString().padStart(2, '0') + ':' + 
                        now.getMinutes().toString().padStart(2, '0');
            
            const item = document.createElement('div');
            item.className = 'history-item ' + status;
            item.innerHTML = '<div class="time">' + time + '</div><div class="task">' + task + '</div><div class="result">' + result + '</div>';
            
            const placeholder = list.querySelector('p');
            if (placeholder) placeholder.remove();
            
            list.insertBefore(item, list.firstChild);
        }
        
        async function refreshDevices() {
            try {
                const response = await fetch('/api/devices');
                const data = await response.json();
                
                const select = document.getElementById('deviceId');
                select.innerHTML = '';
                
                data.devices.forEach(d => {
                    const opt = document.createElement('option');
                    opt.value = d.device_id;
                    opt.textContent = d.device_id + ' (' + (d.model || 'Unknown') + ')';
                    select.appendChild(opt);
                });
                
                showToast('设备列表已刷新');
            } catch (e) {
                showToast('刷新失败');
            }
        }
        
        async function refreshScreenshot() {
            try {
                const response = await fetch('/api/screenshot');
                const data = await response.json();

                const container = document.getElementById('screenshotContainer');
                if (data.image) {
                    if (data.is_sensitive) {
                        container.innerHTML = '<span class="placeholder">敏感页面，无法获取截图</span>';
                    } else {
                        container.innerHTML = '<img src="data:image/jpeg;base64,' + data.image + '">';
                    }
                } else {
                    container.innerHTML = '<span class="placeholder">无法获取截图: ' + (data.error || '未知错误') + '</span>';
                }

                if (data.current_app) {
                    document.getElementById('currentApp').textContent = '当前应用: ' + data.current_app;
                }
            } catch (e) {
                showToast('截图失败');
            }
        }
        
        async function sendAdbCommand(cmd) {
            try {
                const response = await fetch('/api/adb', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({command: cmd})
                });
                const data = await response.json();
                if (data.success) {
                    showToast(data.message);
                } else {
                    showToast(data.error);
                }
            } catch (e) {
                showToast('操作失败');
            }
        }
        
        async function tapCoord() {
            const x = document.getElementById('coordX').value;
            const y = document.getElementById('coordY').value;
            
            try {
                const response = await fetch('/api/adb', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({command: 'tap', x: parseInt(x), y: parseInt(y)})
                });
                const data = await response.json();
                if (data.success) {
                    showToast('已点击 (' + x + ', ' + y + ')');
                } else {
                    showToast(data.error);
                }
            } catch (e) {
                showToast('操作失败');
            }
        }
        
        async function typeText() {
            const text = document.getElementById('inputText').value;
            try {
                const response = await fetch('/api/adb', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({command: 'type', text: text})
                });
                const data = await response.json();
                if (data.success) {
                    showToast('文本已输入');
                } else {
                    showToast(data.error);
                }
            } catch (e) {
                showToast('操作失败');
            }
        }
        
        async function clearText() {
            try {
                const response = await fetch('/api/adb', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({command: 'clear'})
                });
                const data = await response.json();
                if (data.success) {
                    showToast('已清空');
                } else {
                    showToast(data.error);
                }
            } catch (e) {
                showToast('操作失败');
            }
        }
        
        async function launchApp() {
            const app = document.getElementById('appPackage').value;
            try {
                const response = await fetch('/api/adb', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({command: 'launch', app: app})
                });
                const data = await response.json();
                if (data.success) {
                    showToast('已启动: ' + app);
                } else {
                    showToast(data.error);
                }
            } catch (e) {
                showToast('操作失败');
            }
        }
        
        async function adbConnect() {
            const addr = document.getElementById('remoteAddr').value;
            if (!addr) {
                showToast('请输入远程地址');
                return;
            }
            try {
                const response = await fetch('/api/adb/connect', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({address: addr})
                });
                const data = await response.json();
                if (data.success) {
                    showToast(data.message);
                    refreshDevices();
                } else {
                    showToast(data.error);
                }
            } catch (e) {
                showToast('操作失败');
            }
        }
        
        async function adbDisconnect() {
            const addr = document.getElementById('remoteAddr').value;
            try {
                const response = await fetch('/api/adb/disconnect', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({address: addr})
                });
                const data = await response.json();
                if (data.success) {
                    showToast(data.message);
                } else {
                    showToast(data.error);
                }
            } catch (e) {
                showToast('操作失败');
            }
        }
        
        refreshDevices();
    </script>
</body>
</html>
'''


@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route('/api/connect', methods=['POST'])
def connect():
    try:
        data = request.json
        device_type = data.get('device_type', 'adb')
        
        if device_type == 'ios':
            return jsonify({'success': False, 'error': 'iOS 暂不支持'})
        
        set_device_type(DeviceType.ADB if device_type == 'adb' else DeviceType.HDC)
        
        model_config = ModelConfig(
            base_url=data.get('base_url'),
            model_name=data.get('model'),
            api_key=data.get('api_key'),
            lang=data.get('lang', 'cn'),
        )
        
        agent_config = AgentConfig(
            max_steps=data.get('max_steps', 100),
            device_id=data.get('device_id') or None,
            verbose=True,
            lang=data.get('lang', 'cn'),
        )
        
        session['agent'] = {
            'base_url': data.get('base_url'),
            'model': data.get('model'),
            'api_key': data.get('api_key'),
            'device_id': data.get('device_id'),
            'max_steps': data.get('max_steps', 100),
            'lang': data.get('lang', 'cn'),
            'device_type': device_type,
        }
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/run', methods=['POST'])
def run_task():
    try:
        if 'agent' not in session:
            return jsonify({'success': False, 'error': '请先连接'})
        
        agent_data = session['agent']
        task = request.json.get('task')
        
        set_device_type(DeviceType.ADB if agent_data['device_type'] == 'adb' else DeviceType.HDC)
        
        model_config = ModelConfig(
            base_url=agent_data['base_url'],
            model_name=agent_data['model'],
            api_key=agent_data['api_key'],
            lang=agent_data['lang'],
        )
        
        agent_config = AgentConfig(
            max_steps=agent_data['max_steps'],
            device_id=agent_data['device_id'] or None,
            verbose=False,
            lang=agent_data['lang'],
        )
        
        agent = PhoneAgent(model_config=model_config, agent_config=agent_config)
        result = agent.run(task)
        
        return jsonify({'success': True, 'result': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/devices')
def list_devices():
    try:
        devices = adb_list_devices()
        device_list = []
        for d in devices:
            if d.status == 'device':
                device_list.append({
                    'device_id': d.device_id,
                    'model': d.model,
                    'status': d.status,
                })
        return jsonify({'success': True, 'devices': device_list})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'devices': []})


@app.route('/api/screenshot')
def screenshot():
    try:
        device_id = session.get('agent', {}).get('device_id')
        ss = get_screenshot(device_id=device_id)
        img = Image.open(BytesIO(base64.b64decode(ss.base64_data)))
        if img.mode == 'RGBA':
            img = img.convert('RGB')
        buffer = BytesIO()
        img.save(buffer, format='JPEG', quality=80)
        img_b64 = base64.b64encode(buffer.getvalue()).decode()

        try:
            current_app = get_current_app(device_id=device_id)
        except:
            current_app = None

        return jsonify({
            'success': True,
            'image': img_b64,
            'current_app': current_app,
            'is_sensitive': ss.is_sensitive
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/adb', methods=['POST'])
def adb_command():
    try:
        data = request.json
        cmd = data.get('command')
        
        if cmd == 'home':
            home()
            return jsonify({'success': True, 'message': '已返回主屏幕'})
        elif cmd == 'back':
            back()
            return jsonify({'success': True, 'message': '已返回'})
        elif cmd == 'tap':
            tap(data.get('x'), data.get('y'))
            return jsonify({'success': True, 'message': '已点击'})
        elif cmd == 'type':
            type_text(data.get('text'))
            return jsonify({'success': True, 'message': '文本已输入'})
        elif cmd == 'clear':
            clear_text()
            return jsonify({'success': True, 'message': '已清空'})
        elif cmd == 'launch':
            launch_app(data.get('app'))
            return jsonify({'success': True, 'message': '应用已启动'})
        elif cmd == 'refresh':
            conn = ADBConnection()
            success, msg = conn.restart_server()
            return jsonify({'success': success, 'message': msg if success else '', 'error': msg if not success else ''})
        else:
            return jsonify({'success': False, 'error': '未知命令'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/adb/connect', methods=['POST'])
def adb_connect():
    try:
        data = request.json
        addr = data.get('address')
        conn = ADBConnection()
        success, msg = conn.connect(addr)
        return jsonify({'success': success, 'message': msg, 'error': msg if not success else ''})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/adb/disconnect', methods=['POST'])
def adb_disconnect():
    try:
        data = request.json
        addr = data.get('address')
        conn = ADBConnection()
        success, msg = conn.disconnect(addr)
        return jsonify({'success': success, 'message': msg, 'error': msg if not success else ''})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


if __name__ == '__main__':
    import webbrowser
    import threading
    
    def open_browser():
        webbrowser.open('http://localhost:5000')
    
    threading.Timer(1, open_browser).start()
    
    print("=" * 50)
    print("  Open-AutoGLM Web UI")
    print("  访问地址: http://localhost:5000")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)
