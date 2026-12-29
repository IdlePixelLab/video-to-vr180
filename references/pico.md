# 在 PICO 上验片

先用本工具的 VR180 左右眼成片。没有设备或没有传输请求时只执行本地检查。

```sh
.venv/bin/python verify.py final_SBS_180.mp4
.venv/bin/python pico.py final_SBS_180.mp4
```

下列两种操作按用户意图选一个。需要已安装的 Android Platform Tools、USB 调试授权和已连接的 PICO Space Pro。脚本只选择 B3110、设备名 swan。多台设备时指定 `--serial`。可以用 `--adb /path/to/adb` 选择已安装的 adb。无需 root。

```sh
.venv/bin/python pico.py final_SBS_180.mp4 --transfer
.venv/bin/python pico.py final_SBS_180.mp4 --play --wait 60
```

- `--transfer` 在头显的 Movies 下创建由摘要命名的文件。校验相同的副本可以直接复用。同名内容不同则保留并报错。重试前先核对存储空间和不完整文件。
- `--play` 包含传输，随后等待头显唤醒并请求系统播放器以 180° 左右眼启动。普通的 Android VIEW 在实测设备上可能打开成平面。此处使用的是播放器 6.4.0 实测接口，更新固件后需重新确认。部分版本会自动循环。
- 没有 ADB 时可手动复制 MP4，选择半球 180°、等距柱状、左右 3D、左眼在左，停用播放器的单目转立体。其他厂牌以其实际菜单为准。
- Android 的启动成功只说明播放器收到请求。若需核实，限定查看本次播放器进程最近的视频日志。核对当前文件、`TYPE_180_3D_LR`、`SIDE_BY_SIDE`、`isMono2StereoEnabled:false`、第一帧和播放进度。不要把完整日志或设备编号贴到公开 issue。中途缓存或解码错误可尝试降低 `--eye` 后另存。
- 看正前方近物的轮廓、转头后的比例、远景稳定度和遮挡时的重影。若出现明显不适，先暂停观看。验证示例用的软件模式不代表所有设备都能自动识别。
