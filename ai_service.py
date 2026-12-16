"""读取本地配置并请求 DeepSeek 的 JSON 响应。"""

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AIError(ValueError):
    """对调用者展示的配置、网络或响应错误。"""


def config():
    # 同名非空环境变量优先，其次读取本机 .env，最后使用默认值。
    settings = {}
    path = Path(__file__).parent / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                settings[key.strip()] = value.strip().strip('"\'')
    defaults = {
        'DEEPSEEK_API_KEY': '',
        'DEEPSEEK_MODEL': 'deepseek-chat',
        'DEEPSEEK_BASE_URL': 'https://api.deepseek.com',
    }
    return {key: os.getenv(key) or settings.get(key) or default
            for key, default in defaults.items()}


def ask_json(system, data):
    # 将指令和输入数据发送给 DeepSeek，解析 JSON 后返回 Python 字典。
    settings = config()
    if not settings['DEEPSEEK_API_KEY']:
        raise AIError('尚未配置 DeepSeek 密钥，请在 .env 或环境变量中设置 DEEPSEEK_API_KEY。') from None
    payload = {
        'model': settings['DEEPSEEK_MODEL'],
        'messages': [{'role': 'system', 'content': system},
                     {'role': 'user', 'content': json.dumps(data, ensure_ascii=False)}],
        'response_format': {'type': 'json_object'}, 'max_tokens': 6000, 'stream': False,
    }
    url = settings['DEEPSEEK_BASE_URL'].rstrip('/') + '/chat/completions'
    request = Request(url, data=json.dumps(payload).encode('utf-8'), headers={
        'Authorization': 'Bearer ' + settings['DEEPSEEK_API_KEY'],
        'Content-Type': 'application/json',
    })
    try:
        # with 在请求结束后关闭响应。超时或格式错误会转为清晰的 AIError。
        with urlopen(request, timeout=60) as response:
            result = json.load(response)
        choice = result['choices'][0]
        if choice.get('finish_reason') == 'length':
            raise AIError('AI 输出被截断，请减少输入内容后重试。') from None
        parsed = json.loads(choice['message']['content'])
        if not isinstance(parsed, dict):
            raise ValueError('JSON 顶层必须是对象')
        return parsed
    except HTTPError as error:
        raise AIError(f'DeepSeek 请求失败（HTTP {error.code}），请检查配置和服务状态。') from None
    except (URLError, TimeoutError, OSError):
        raise AIError('DeepSeek 连接失败或超时，请检查网络后重试。') from None
    except AIError:
        raise
    except (KeyError, IndexError, TypeError, ValueError):
        raise AIError('AI 没有返回有效 JSON，本次结果未导入，请重试。') from None
