"""项目启动器：检查本地向量服务，再启动网页；不下载或移动模型。"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
import requests
import uvicorn
from app import config


def installed_models(host):
    try:
        with requests.Session() as session:
            session.trust_env = False
            with session.get(host.rstrip('/') + '/api/tags', timeout=(1, 2)) as response:
                response.raise_for_status()
                return [m['name'] for m in response.json().get('models', [])]
    except (requests.RequestException, ValueError, KeyError):
        return None


def models_directory():
    current = os.environ.get('OLLAMA_MODELS')
    if current:
        return current
    if os.name == 'nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
                return os.path.expandvars(winreg.QueryValueEx(key, 'OLLAMA_MODELS')[0])
        except OSError:
            pass
    return None


def prepare_ollama():
    if urlsplit(config.OLLAMA_HOST).hostname not in {'localhost', '127.0.0.1', '::1'}:
        return
    model_names = {config.EMBED_MODEL, config.EMBED_MODEL + ':latest'}
    hosts = list(dict.fromkeys([config.OLLAMA_HOST.rstrip('/'), 'http://127.0.0.1:11435']))
    states = {host: installed_models(host) for host in hosts}
    for host, models in states.items():
        if models and model_names.intersection(models):
            config.OLLAMA_HOST = host
            os.environ['OLLAMA_HOST'] = host
            print('课程知识库向量服务已就绪', flush=True)
            return
    executable = shutil.which('ollama')
    if not executable and os.name == 'nt':
        candidate = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs/Ollama/ollama.exe'
        if candidate.is_file():
            executable = str(candidate)
    free_host = next((host for host, models in states.items() if models is None), None)
    if executable and free_host:
        environment = os.environ.copy()
        environment['OLLAMA_HOST'] = free_host
        directory = models_directory()
        if directory:
            environment['OLLAMA_MODELS'] = directory
        log_dir = config.BASE_DIR / 'tools/artifacts'
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / 'ollama.log').open('ab') as log:
            subprocess.Popen([executable, 'serve'], env=environment, stdin=subprocess.DEVNULL,
                             stdout=log, stderr=log,
                             creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        for _ in range(20):
            models = installed_models(free_host)
            if models is not None:
                config.OLLAMA_HOST = free_host
                os.environ['OLLAMA_HOST'] = free_host
                print('课程知识库向量服务已就绪' if model_names.intersection(models) else '本地服务已启动，但尚未安装知识库向量模型', flush=True)
                return
            time.sleep(.25)
    print('知识库向量服务尚未就绪；普通云端问答仍可使用，请查看页面状态提示。', flush=True)


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    prepare_ollama()
    if '--prepare-only' in sys.argv:
        print('Ollama address:', config.OLLAMA_HOST)
        return
    print('访问地址：http://127.0.0.1:8000；在本窗口按 Ctrl+C 停止网页服务。', flush=True)
    uvicorn.run('app.main:app', host='127.0.0.1', port=8000)


if __name__ == '__main__':
    main()
