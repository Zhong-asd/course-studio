"""Course Studio 的 Flask 应用工厂。"""

from flask import Flask, jsonify, render_template
from werkzeug.exceptions import HTTPException

from ai_service import config
from learning import learning
from lesson_store import LessonStore


def create_app(store_path=None) -> Flask:
    # 应用工厂负责组装网站。测试时可传入临时路径，避免改动真实课堂记录。
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024
    app.config['LESSON_STORE'] = LessonStore(store_path)
    # Blueprint 将学习相关接口集中在 learning.py，再统一注册到应用。
    app.register_blueprint(learning)

    @app.get('/')
    def home():
        return render_template('studio.html', active_page='studio')

    @app.get('/lab')
    def lab():
        return render_template('lab.html', active_page='lab')

    @app.get('/history')
    def history():
        return render_template('history.html', active_page='history')

    @app.get('/api/ai/status')
    def ai_status():
        return jsonify({'configured': bool(config()['DEEPSEEK_API_KEY'])})

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify({'error': error.description}), error.code

    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'error': '服务器处理失败，请检查服务端日志。'}), 500

    return app


app = create_app()

# 直接运行本文件时启动服务。被测试代码导入时不会自动启动服务器。
if __name__ == '__main__':
    app.run(debug=False)
