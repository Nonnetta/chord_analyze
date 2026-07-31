"""
Flask Web API 服务
"""

import os
import sys
import uuid
import json
import subprocess
import tempfile
from pathlib import Path

from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS

from ..utils import load_config

UPLOAD_FORM = """<!DOCTYPE html>
<html>
<head>
    <title>音乐分析上传</title>
    <meta charset="utf-8">
</head>
<body>
    <h2>上传音频文件进行分析</h2>
    <form id="upload-form" enctype="multipart/form-data">
        <input type="file" name="file" accept="audio/*" required>
        <button type="submit">上传并分析</button>
    </form>
    <div id="result"></div>
    <script>
    document.getElementById('upload-form').onsubmit = async function(e) {
        e.preventDefault();
        var fd = new FormData(this);
        var div = document.getElementById('result');
        div.innerHTML = '分析中，请稍候...';
        try {
            var r = await fetch('/api/analyze', {method:'POST',body:fd});
            if (r.ok) {
                var data = await r.json();
                div.innerHTML = '<pre>' + JSON.stringify(data, null, 2) + '</pre>';
            } else {
                div.innerHTML = '分析失败: ' + (await r.text());
            }
        } catch(err) {
            div.innerHTML = '请求出错: ' + err;
        }
    };
    </script>
</body>
</html>"""


def create_app(config: dict | None = None):
    app = Flask(__name__)
    CORS(app)

    if config is None:
        config = load_config()

    api_cfg = config.get('api', {})
    upload_dir = api_cfg.get('upload_folder', './uploads')
    os.makedirs(upload_dir, exist_ok=True)
    auth_token = api_cfg.get('auth_token', '')
    max_mb = api_cfg.get('max_file_size_mb', 50)
    app.config['MAX_CONTENT_LENGTH'] = max_mb * 1024 * 1024

    script_dir = Path(__file__).parent.parent
    cli_script = script_dir / 'cli.py'

    def _check_auth():
        if auth_token:
            token = request.headers.get('Authorization', '')
            if token != f'Bearer {auth_token}':
                return False
        return True

    @app.route('/api/analyze', methods=['POST'])
    def analyze():
        if not _check_auth():
            return jsonify({'error': '未授权'}), 401

        if 'file' not in request.files:
            return jsonify({'error': '请选择文件'}), 400
        file = request.files['file']
        if not file.filename:
            return jsonify({'error': '文件名为空'}), 400

        tmpdir = tempfile.mkdtemp()
        fname = f"{uuid.uuid4().hex}{Path(file.filename).suffix or '.mp3'}"
        fpath = os.path.join(tmpdir, fname)
        file.save(fpath)

        try:
            cmd = [sys.executable, '-m', 'music_analyze.cli', fpath,
                   os.path.join(tmpdir, 'result.json'), '--no-cleanup']
            result = subprocess.run(cmd, capture_output=True, text=True,
                                    timeout=api_cfg.get('request_timeout', 900))
            if result.returncode != 0:
                return jsonify({'error': '分析失败', 'detail': result.stderr[-1000:]}), 500

            out_json = os.path.join(tmpdir, 'result.json')
            if not os.path.exists(out_json):
                return jsonify({'error': '无法生成分析结果'}), 500

            with open(out_json, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return jsonify(data)
        except subprocess.TimeoutExpired:
            return jsonify({'error': '分析超时'}), 504
        finally:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)

    @app.route('/', methods=['GET'])
    def index():
        # 返回可视化分析页面（上传 → 分析 → 播放滚动 一体化）
        checker_path = Path(__file__).parent.parent.parent.parent / 'frontend' / 'music-analysis-checker.html'
        if checker_path.exists():
            return checker_path.read_text(encoding='utf-8')
        return render_template_string(UPLOAD_FORM)

    return app


def main():
    config = load_config()
    api_cfg = config.get('api', {})
    app = create_app(config)
    app.run(
        host=api_cfg.get('host', '0.0.0.0'),
        port=api_cfg.get('port', 5004),
        debug=False,
    )


if __name__ == '__main__':
    main()
