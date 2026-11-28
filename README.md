# 352 Air - Home Assistant Integration

Home Assistant 自定义集成，支持 [352](https://www.352air.com/) 空气净化器、净水器、加湿器的状态监控和设备控制。

> 本仓库是 [shenxn/hass-air352](https://github.com/shenxn/hass-air352)（源自 [geminiwen/hass-air352](https://github.com/geminiwen/hass-air352)）的自维护分支。相对上游的改动：
> - 轮询间隔默认 5 分钟，可在集成的「配置」选项里调整（30–3600 秒）
> - 合入 [geminiwen/hass-air352#1](https://github.com/geminiwen/hass-air352/pull/1) 的扩展实体（净水器假日模式、UV 杀菌、冲洗等开关，工作状态、故障码等传感器）
> - 云端超时或网络错误时集成进入「稍后重试」，而不是停在「设置失败」
> - 开关下发后 5 秒回读云端状态；调试日志输出设备上报的原始属性

## 支持设备

| 类型 | 传感器 | 控制 |
|------|--------|------|
| 空气净化器 | PM2.5、TVOC、甲醛、CO2、温度、湿度、滤芯寿命 | 电源、童锁、屏幕、负离子、智能模式 |
| 净水器 | 进水TDS、出水TDS、水温、累计净水量、滤芯寿命，以及设备上报时：废水量、使用时长、工作/加热/缺水状态、故障码、TDS 报警 | 童锁，以及设备上报时：假日模式、UV 杀菌、24 小时自动冲洗、强力清洗、低温保护、手动冲洗按钮 |
| 加湿器 | PM2.5、温度、湿度、滤芯寿命 | 电源、童锁、屏幕、智能模式 |

## 安装

### HACS（推荐）

1. HACS → 集成 → 右上角三点 → 自定义仓库
2. 输入 `https://github.com/myliyifei/hass-air352`，类别选 "集成"
3. 搜索 "352 Air" 安装
4. 重启 Home Assistant

### 手动安装

将 `custom_components/air352` 目录复制到 Home Assistant 的 `config/custom_components/` 下，重启 HA。

## 配置

设置 → 设备与服务 → 添加集成 → 搜索 "352 Air" → 输入 352Life App 的手机号和密码。

## 工作原理

1. 通过 352 API 登录获取 access_token
2. 通过阿里云 IoT 生活物联网平台（飞燕）认证获取 iotToken
3. 通过阿里云 IoT API Gateway 获取设备列表和属性
4. 通过 `/thing/properties/set` 下发设备控制指令
5. 默认每 300 秒轮询一次设备状态（集成选项中可改）

## 排查

只有设备实际上报的属性才会生成实体。要查看某台设备上报了哪些属性，在集成页面打开「启用调试日志」，日志里会出现 `Raw properties for <iotId> (<categoryKey>): {...}`。

## 依赖

无外部 Python 依赖，仅使用 Home Assistant 内置的 `aiohttp` 和 Python 标准库。

## License

MIT
