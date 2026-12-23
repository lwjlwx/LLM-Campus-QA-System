"""用独立 Chrome 会话检查真实页面，测试数据不会进入用户数据库。"""
import base64
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import requests
import websocket

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / 'tests/artifacts'


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    browser = shutil.which('chrome') or r'C:\Program Files\Google\Chrome\Application\chrome.exe'
    assert Path(browser).is_file(), '需要安装 Chrome'
    page_port, debug_port = free_port(), free_port()
    server = chrome = ws = None
    events = []
    with tempfile.TemporaryDirectory() as directory, requests.Session() as session:
        session.trust_env = False
        environment = os.environ.copy()
        environment['DATA_DIR'] = str(Path(directory) / 'data')
        environment['OLLAMA_HOST'] = 'http://127.0.0.1:11435'
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(page_port)], cwd=ROOT, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
            for _ in range(50):
                try:
                    if session.get(f'http://127.0.0.1:{page_port}/', timeout=1).status_code == 200:
                        break
                except requests.RequestException:
                    time.sleep(.2)
            else:
                raise RuntimeError('验证网页未启动')
            chrome = subprocess.Popen([browser, '--headless=new', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-extensions', f'--user-data-dir={directory}/chrome', f'--remote-debugging-port={debug_port}', f'--remote-allow-origins=http://127.0.0.1:{debug_port}', '--window-size=1440,1000', 'about:blank'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
            for _ in range(50):
                try:
                    pages = session.get(f'http://127.0.0.1:{debug_port}/json/list', timeout=1).json()
                    target = next(p for p in pages if p['type'] == 'page')
                    break
                except (requests.RequestException, ValueError, StopIteration):
                    time.sleep(.2)
            else:
                raise RuntimeError('验证浏览器未启动')
            ws = websocket.create_connection(target['webSocketDebuggerUrl'], origin=f'http://127.0.0.1:{debug_port}', timeout=15, http_no_proxy=['127.0.0.1', 'localhost'])
            seq = 0
            def command(method, params=None):
                nonlocal seq
                seq += 1
                ws.send(json.dumps({'id': seq, 'method': method, 'params': params or {}}))
                while True:
                    data = json.loads(ws.recv())
                    if data.get('id') == seq:
                        assert 'error' not in data, data
                        return data.get('result', {})
                    events.append(data)
            def evaluate(script):
                result = command('Runtime.evaluate', {'expression': script, 'returnByValue': True, 'awaitPromise': True})
                assert not result.get('exceptionDetails'), result
                return result['result'].get('value')
            command('Runtime.enable')
            command('Page.enable')
            command('Page.navigate', {'url': f'http://127.0.0.1:{page_port}/'})
            for _ in range(50):
                if evaluate("typeof window.marked !== 'undefined' && typeof renderMathInElement === 'function' && typeof appendMessage === 'function'"):
                    break
                time.sleep(.2)
            else:
                raise AssertionError('页面组件未加载')
            content = '公式：\\(\\theta + \\nu + x_1^2\\)\n\n\\[a^2+b^2=c^2\\]\n\n```python\nprint("\\n")\n    x = 1\n```\n\n第一题？\n第二题？\n第三题？'
            evaluate('clearWelcome(); appendMessage("assistant", ' + json.dumps(content) + ', [], null);')
            rendered = evaluate('({math:document.querySelectorAll("#messages .katex").length, code:document.querySelector("#messages pre code").textContent, text:document.querySelector("#messages").textContent, errors:document.querySelectorAll(".katex-error").length})')
            assert rendered['math'] == 2 and rendered['errors'] == 0, rendered
            assert 'print("\\n")' in rendered['code'] and '    x = 1' in rendered['code'], rendered
            assert '第三题？' in rendered['text'], rendered
            attack = '<img src=x onerror="window.injectionWorked=true"><script>window.injectionWorked=true</script>\n[链接](javascript:alert(1))'
            evaluate('appendMessage("assistant", ' + json.dumps(attack) + ', [], null);')
            assert evaluate('!window.injectionWorked && !document.querySelector("#messages img, #messages script, #messages [onerror], #messages a[href^=javascript]")'), '不安全的输出被执行'
            multiline = evaluate('const check=appendMessage("user","第一行\\n第二行"); getComputedStyle(check.querySelector(".bubble")).whiteSpace;')
            assert multiline == 'pre-wrap', multiline
            screenshot = command('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': False})
            (ARTIFACTS / 'formula-code-check.png').write_bytes(base64.b64decode(screenshot['data']))
            exported = evaluate('window.savedCreateURL=URL.createObjectURL; window.savedClick=HTMLAnchorElement.prototype.click; URL.createObjectURL=(blob)=>{window.exportedBlob=blob; return "blob:test";}; HTMLAnchorElement.prototype.click=function(){}; exportConversation(); URL.createObjectURL=window.savedCreateURL; HTMLAnchorElement.prototype.click=window.savedClick; window.exportedBlob.text();')
            assert '\\theta' in exported and 'print("\\n")' in exported and '    x = 1' in exported, '导出破坏了公式或代码'
            # 调用真实页面发送逻辑，身份问答不消耗 API 额度。
            evaluate('currentConversationId=null; resetChatView(); inputEl.value="你是谁"; sendMessage();')
            for _ in range(50):
                if evaluate('!isSending && !!currentConversationId'):
                    break
                time.sleep(.2)
            assert evaluate('!isSending && !!currentConversationId && document.querySelector(".msg.assistant").textContent.includes("校园课程智能助教")'), '流式身份问答未完成'
            assert evaluate('document.querySelector("#export-chat").disabled === false'), '导出按钮未启用'
            # 断流时应显示重试，且不能产生保存成功的假象。
            evaluate('window.originalFetch=window.fetch; window.fetch=(url, opts)=>url.endsWith("/chat/stream") ? Promise.resolve(new Response(new TextEncoder().encode(\'data: {"type":"delta","content":"半截"}\\n\\n\'), {headers:{"Content-Type":"text/event-stream"}})) : originalFetch(url,opts); inputEl.value="断流验证"; sendMessage();')
            for _ in range(50):
                if evaluate('!isSending'):
                    break
                time.sleep(.1)
            assert evaluate('document.querySelectorAll(".retry-btn").length === 1 && document.querySelector("#messages").textContent.includes("未完成")'), '断流未提示错误'
            evaluate('window.fetch=window.originalFetch; showView("knowledge");')
            evaluate('showView("dashboard");')
            screenshot = command('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': False})
            (ARTIFACTS / 'dashboard-check.png').write_bytes(base64.b64decode(screenshot['data']))
            exceptions = [event for event in events if event.get('method') == 'Runtime.exceptionThrown']
            assert not exceptions, exceptions
            (ARTIFACTS / 'ui-result.json').write_text(json.dumps({'passed': ['local components', 'math rendering', 'code whitespace', 'exercise preservation', 'output sanitization', 'stream completion', 'Markdown export', 'early EOF retry', 'navigation'], 'runtime_exceptions': 0}, indent=2), encoding='utf-8')
            print('浏览器检查通过：公式、代码、换行、安全显示、流式问答、断流重试、导出和页面导航。')
        finally:
            if ws:
                ws.close()
            for process in (chrome, server):
                if process is not None:
                    process.terminate()
                    try:
                        process.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)


if __name__ == '__main__':
    main()
