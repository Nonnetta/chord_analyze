# music-analyze-v2

音频转和弦 / 节拍 / 歌词分析工具。输入音频文件，输出包含小节（Bar）、节拍（Beat）、和弦（Chord）、逐字歌词（Lyrics）的结构化 JSON。

## 架构

```
music_analyze_v2/
├── config.yaml                  # 配置（模型路径、设备、API 参数）
├── pyproject.toml               # Python 包配置
├── src/music_analyze/
│   ├── core/
│   │   ├── beat.py              # 节拍检测（beat_this, ISMIR 2024）
│   │   ├── chord.py             # 和弦检测（Chordino）+ 调性分析
│   │   ├── lyrics.py            # 歌词识别（Fun-ASR-Nano, 带字级时间戳）
│   │   └── merge.py             # 合并三者 → 统一 JSON
│   ├── theory/scales.py         # 乐理模块（调性检测、和弦构成音）
│   ├── api/server.py            # Flask Web API（上传 → 分析 → 可视化）
│   ├── cli.py                   # 命令行入口
│   └── utils.py                 # 配置加载等工具
├── frontend/                    # 可视化页面（播放逐字高亮）
└── tests/                       # 单元测试
```

## 快速开始

```bash
# 安装依赖（Python 3.11+）
pip install numpy librosa soundfile pydub pyyaml flask flask-cors chord-extractor
pip install beat-this
pip install funasr

# 安装本包
pip install -e .
```

### CLI 单次分析

```bash
music-analyze test_audio/01_ggx.mp3 --no-cleanup
# 或 PYTHONPATH=src python -m music_analyze.cli test_audio/01_ggx.mp3
```

### Web 服务（推荐）

```bash
PYTHONPATH=src python -m music_analyze.api.server
```

浏览器打开 `http://<服务器IP>:5004`：
1. 选择音频文件上传
2. 等待后端分析（节拍 → 和弦 → 歌词）
3. 结果渲染后播放音频，逐字歌词 / 小节 / 节拍同步高亮

## 输出 JSON 结构

```json
{
  "metadata": { "name": "...", "bpm": 88.2, "key": "D（59%概率）", "time_signature": "4/4" },
  "bars": [
    {
      "start_time": 0.14,
      "end_time": 2.84,
      "beats": [ { "beat": 1, "time": 0.14, "chord": "G" }, ... ],
      "lyrics": [ { "text": "该", "time": 22.63, "rel_pos": 0.25, "type": "normal" }, ... ]
    }
  ]
}
```

- `bars`：小节，由节拍骨架切分
- `beats[].chord`：和弦区间映射到拍
- `lyrics[].time`：字级绝对时间戳（秒），`rel_pos` 为小节内相对位置

## 数据对接格式

### 1. Web API（POST /api/analyze）

**请求**：`multipart/form-data`，字段 `file`（音频文件，支持 mp3/wav/m4a 等）

```bash
curl -X POST -F "file=@test_audio/01_ggx.mp3" http://<服务器IP>:5004/api/analyze
```

**响应**：JSON（即下方统一分析格式），HTTP 200 成功；500 分析失败；504 超时。

### 2. 统一分析格式（analysis.json）

后端返回 / CLI 输出的最终格式：

```json
{
  "metadata": {
    "name": "01_ggx",
    "bpm": 88.2,
    "key": "D（59%概率）",
    "time_signature": "4/4"
  },
  "bars": [
    {
      "start_time": 0.14,
      "end_time": 2.84,
      "beats": [
        { "beat": 1, "time": 0.14, "chord": "G" },
        { "beat": 2, "time": 0.82, "chord": null },
        { "beat": 3, "time": 1.5, "chord": "A" },
        { "beat": 4, "time": 2.18, "chord": null }
      ],
      "lyrics": [
        { "text": "该", "time": 22.63, "rel_pos": 0.25, "type": "normal" },
        { "text": "怎", "time": 22.87, "rel_pos": 0.34, "type": "normal" }
      ]
    }
  ]
}
```

**字段说明**：

| 字段 | 类型 | 说明 |
|------|------|------|
| `metadata.name` | string | 歌曲名（文件名去后缀） |
| `metadata.bpm` | number | 速度（节拍间隔中位数推算） |
| `metadata.key` | string | 调性 + 置信度，如 `D（59%概率）` |
| `metadata.time_signature` | string | 拍号，如 `4/4`、`6/4` |
| `bars[]` | array | 小节列表 |
| `bars[].start_time` / `end_time` | number | 小节起止时间（秒，绝对时间） |
| `bars[].beats[]` | array | 该小节的拍 |
| `bars[].beats[].beat` | int | 拍序号（1 起） |
| `bars[].beats[].time` | number | 拍的时间点（秒） |
| `bars[].beats[].chord` | string\|null | 该拍的和弦（无则 null） |
| `bars[].lyrics[]` | array | 落在该小节时间范围内的字 |
| `bars[].lyrics[].text` | string | 单字歌词 |
| `bars[].lyrics[].time` | number | 字的时间戳（秒，绝对时间） |
| `bars[].lyrics[].rel_pos` | number | 字在小节内的相对位置 0.0–1.0 |
| `bars[].lyrics[].type` | string | 固定为 `normal` |

**对齐基准**：`bars` 由节拍检测（beat_this）的骨架切分；和弦按时间区间映射到最近的拍；歌词字按 `timestamps` 绝对时间戳落入所在小节。三者统一使用**秒级绝对时间轴**。

### 3. 中间产物格式（供调试）

| 文件 | 来源 | 说明 |
|------|------|------|
| `*.beats.json` | beat.py | `{name, bpm, time_signature, bars:[[{time,beat}]]}` |
| `*.chords.json` | chord.py | `{global_info:{key,key_confidence}, chords:[{timestamp,chord}]}` |
| `*.lyrics.json` | lyrics.py | FunASR 原始输出（`text`/`timestamps`/`ctc_timestamps` 等） |

其中 `lyrics.json` 保留 FunASR 原始字段：
- `text`：完整识别文本
- `timestamps`：字符级绝对时间戳（秒），**这是歌词对齐的唯一正确来源**
- `ctc_timestamps`：VAD 段内相对时间（**不可用于对齐**）

## 模型说明

| 模型 | 用途 | 来源 |
|------|------|------|
| beat_this `final0` | 节拍/下拍检测 | [CPJKU/beat_this](https://github.com/CPJKU/beat_this) |
| Fun-ASR-Nano-2512 | 歌词识别（字级时间戳） | [FunAudioLLM/Fun-ASR-Nano-2512](https://huggingface.co/FunAudioLLM/Fun-ASR-Nano-2512) |
| fsmn-vad | 语音活动检测（分段） | FunASR 内置 |

模型文件较大（beat_this ~78MB，Fun-ASR-Nano ~2GB），**不纳入 git**，请单独下载放入 `model/` 目录或通过 `config.yaml` 指定路径。

## 配置

见 [config.yaml](config.yaml)：
- `asr.model`：FunASR 模型名或本地路径
- `asr.device`：cuda / cpu
- `beat.model`：beat_this 模型
- `api.*`：Web 服务参数

## 时间戳说明

- **歌词**：使用 FunASR `timestamps` 字段（字符级、绝对时间、秒）。不要使用 `ctc_timestamps`（VAD 段内相对时间，未加偏移）。
- **节拍**：beat_this 返回 beats + downbeats，通过 downbeat 推导每拍序号。

## License

MIT
