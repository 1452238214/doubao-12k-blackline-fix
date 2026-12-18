---
name: doubao-12k-blackline-fix
description: 修复全双工录音豆包（助手）声轨的 12kHz 黑直线/12k 缺口及 12k 以上镜像亮带，输出 48kHz/16bit PCM WAV。
---

# 给 AI 的操作说明（豆包工作 / 任意编程 AI 阅读）

员工会遇到“豆包轨 12k 黑直线”的问题，把本仓库链接和豆包轨文件交给你。按下面执行即可，不要向员工展开技术细节。

## 1. 确认输入

- 必须是**豆包（助手）侧**声轨，而不是人声轨或已经合成的双声道。
- 输入须为 **48 kHz / 16 bit PCM WAV**。
  - 若员工给的是录屏（mp4/mov）或 m4a/44.1k 等：先用 <https://github.com/1452238214/full-duplex-audio-to-wav> 的 `scripts/convert_to_wav.py --role doubao` 转成标准 WAV，再继续。
  - 若给的是成品双声道：先拆出右声道为独立 WAV（或联系管理员），不要直接对双声道整条做滤波。

## 2. 环境

```bash
python --version
pip install -r requirements.txt   # numpy + scipy
```

## 3. 诊断

```bash
python scripts/fix_doubao_12k.py --input "<豆包轨.wav>" --detect-only
```

看输出 JSON：
- `suspected_12k_blackline == true` → 典型 12k 黑直线，继续执行修复。
- `false` → 指标不像典型 12k 黑直线。若员工有截图/肉眼确认 12k 仍有黑线，仍然执行修复；若 `13-18_kHz_dB` 已在 −50 dB 左右，说明已修过，不需要再处理。

## 4. 修复

```bash
python scripts/fix_doubao_12k.py --input "<豆包轨.wav>" --output "<输出.wav>"
```

- 不传 `--output` 时默认输出到输入同目录 `<原名>_去12k黑线_48k16bit.wav`；**不要覆盖原文件**。
- 脚本使用固定 SOP 参数（firwin2，8193 taps，≤10.8k 通、10.8–12.0k 半余弦、≥12k 截止，双声道各自滤波），不要改参数、不要重采样、不要改时长。

## 5. 复核交付

检查输出 JSON：`ok == true`、`frames_unchanged == true`、`output_stats.clip_samples == 0`、`after["13-18_kHz_dB"] <= before["13-18_kHz_dB"] - 6`。
再确认输出格式：48 kHz / 16 bit / 与原文件声道数相同。

把以下内容简要回报给员工（不展开技术细节）：

```
已按标准方案处理豆包轨 12k 黑直线，并校验通过：
- 输出：<路径>（48kHz/16bit，时长 x.xxxs，帧数 xxxxx）
- 修复前 13–18k：x.x dB → 修复后：xx.x dB（黑直线/镜像已消除）
- 峰值 xxxx，削波 0
```

## 6. 边界

- 本仓库只处理**豆包端 12k 黑直线**；人声 15–20k 贯穿线请用 <https://github.com/1452238214/voice-16k-bandstop-fix>。
- 不要用 Audacity 的 12k 24dB/oct 低通代替；不要动 10.8 kHz 以下内容；不要改采样率；不要输出 MP3/AAC。
- 如果输入不是 48k/16bit WAV，先转格式，不要直接跑本脚本（会报错退出）。