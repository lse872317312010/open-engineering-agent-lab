# 固定 PI：电流采样到电压生效延迟 A/B

## 复现

```bash
python -m pip install -e '.[dev]'
python -m unittest discover -s tests -p 'test_foc_actuation_delay.py' -v
python benchmarks/foc_actuation_delay.py --output outputs/foc-actuation-delay
```

结果目录包含 `summary.json`、`matrix.csv`，以及每个工况的 `config.json`、`trace.csv`
和指标摘要。表中记录各工况配置和轨迹的 SHA-256。使用仓库 `examples/foc_step.json` 的
合成 PMSM 参数和 48 V 平均桥。电流环固定 20 kHz；按 2 kHz 的**标称设计频率**计算
同一组 PI 增益，不代表测得 2 kHz 带宽。只改变生效延迟、参考方向与数值积分最大步长。

- 自变量：0、5、25、50 µs，分别对应 0、0.1、0.5、1 个 50 µs 控制周期。
- 每个延迟跑 0→±1 A、最大积分步长 5/2.5 µs，共 16 工况。采用同一电机、母线、
  PI 与参考跳变时间；保留原生自由转子机械模型。
- 数值检查：端点分别等同于旧的零/一整周期延迟；17 µs 独立 d 轴 RL 闭式解检验生效时间。
  对照要求无饱和，步长减半后的电流最大差不超过 2 µA，正负镜像电流差不超过 2 nA。

## 本次结果

取细步长下的正阶跃。调节时间为进入并保持在 ±2% 误差带内的首个 20 kHz 可见点。

| 延迟 | iq 超调 | 2% 调节时间 |
|---:|---:|---:|
| 0 µs | 0.00% | 0.20 ms |
| 5 µs | 0.00% | 0.20 ms |
| 25 µs | 12.39% | 0.30 ms |
| 50 µs | 49.97% | 0.80 ms |

在 Python 3.12.16、NumPy 2.3.5 下，16 组无指令限幅，步长减半的最大差约
2.53e-14 A，正负镜像差为 0 A。上述通过的是**实验一致性检查**，不是 50 µs 对所有应用的
性能合格证明。对该 PI，整周期错过装载的影响远大于 0–5 µs 的差异。0% 仅指采样点，
不等于不存在子周期峰值。未测试载波、双采双更、幅相/稳定裕量、实机或高负载工况。

反向试验在原 CLI 复现了 `positive target and voltage limit required`：电机模型接受负
参考，但旧指标拒绝它。修复后正负阶跃在镜像模型下给出相同的超调和调节时间。
