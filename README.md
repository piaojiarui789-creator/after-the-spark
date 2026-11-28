# After the Spark · 字符烟花

用 Python 和 Pygame 把烟花、城市灯火和水面倒影画成一支竖屏短片。画面下方同步滚动真实 Python 源码。

[下载 MP4](after-the-spark.mp4) · [创作提示词](PROMPTS.md) · [制作记录](MAKING-OF.md) · [配乐来源](AUDIO.md)

![烟花画面和源码窗。银蓝色烟花在暗色河面上空绽放，倒影随波纹展开。](poster.jpg)

## 画面怎么展开

| 时间 | 画面 |
| --- | --- |
| 0.00–1.73 秒 | 河岸夜景，第一发烟花升空 |
| 1.73 秒 | 金色主花展开，小花在两侧接力 |
| 4.97 秒 | 银蓝主扇与较小的彩色扇形重叠 |
| 8.43 秒 | 金色主花领场，彩色烟花压轴 |

成片为 12 秒、1080 × 1920、30 fps。按空格暂停预览，按 R 重播，按 Esc 退出。

## 在本机运行

使用 Python 3.9 或更新版本。以下命令适用于 macOS 和 Linux。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

实时预览：

```sh
python fireworks.py preview
```

重新导出 MP4：

```sh
python fireworks.py export --output output/after-the-spark.mp4
```

默认载入仓库自带的配乐。可用 `--mute` 静音，也可以用 `--audio path/to/audio.mp3` 换成本地音频。

## 源码从哪里看

- [fireworks.py](fireworks.py) 编排发射和绽放，计算重力、淡出和倒影。
- [render_runtime.py](render_runtime.py) 处理预览窗口、语法高亮和 MP4 导出。

## 配乐与许可

公开版配乐来自网络，使用 Scott Buckley 的 **Origami**。音乐采用 CC BY 4.0，已剪成 12 秒。[配乐详情与原发布页](AUDIO.md)

Python 源码和项目文档采用 MIT 许可。第三方音乐按上面的音乐许可使用。[MIT 许可](LICENSE)
