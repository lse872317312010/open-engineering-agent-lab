"""Pointers and deltas to the immutable Track F catalogue. No upstream data in the tree."""

from .inputs import EXCERPT

REVIEWED_HEAD = "4189811326f10cad50785f13413a60c90e13894a"
DATA = "10.34740/KAGGLE/DSV/2161054"
HELPER = ("https://github.com/wkirgsn/thermal-nn/blob/"
          "531f2275adcbb9ad562dd59cb1c8043630ae0e11/matlab/src/helper/projectStartup.m#L19-L23")
# Identity recorded by the earlier OEAL intake. This module does not fetch or unpack it.
INTAKE = {
    "doi": DATA, "csv_name": "measures_v2.csv", "csv_size_bytes": 300061411,
    "csv_sha256": "78f3d150f0f2ad9c5dc7ff24dd12c00d386ad530f48c1589ad24fcd88867d3ad",
    "reported_zip_sha256": "2553ea4d196d3ada62ec0e0492ed30bf949a07691296c50eacd01da167864435",
    "reported_license_sha256": "24490e485816e58a8ab234d47c120906c8132f5d6380087a4791959e4ae56d80",
    "license": "CC BY-SA 4.0", "archive_and_license_rechecked_here": False,
    "author_helper": HELPER, "helper_git_blob": "9c4dd0bd8da8c3665284d7b5807103b0427ac730",
    "benchmark": "benchmarks/f_tnn_real_data.py", "display_source": EXCERPT["source"],
}
MODELS = {
    "thermal": ("heat", "heat_native", "Kirchgässner · 热网络能量闭合"),
    "sheng": ("oltem", "oltem_controls", "Sheng · 热源可辨识性"),
    "wrobel": ("shaft", "shaft_native", "Wróbel · 在途指令与可恢复范围"),
    "yan": ("magnet", "flux", "Yan · 交叉饱和与电压门槛"),
}
# Published source, implemented assumption, next falsifiable step.
BINDING = {
    "thermal": (
        "式 (8)–(9) 的四状态更新、互易热导和非负损耗，§III 的 2 Hz 温度记录。"
        "作者代码指向公开数据，未附出版实验的预训练参数。",
        "原生六节点精确保持、独立热流积分和归一化热端口。按观察源另查冷组储热不等式。",
        "在相同快照、温标和时序上核对一组含权重的原始逐步预测。"
        "若要恢复 J/K，另需独立热源功率或已知热容量锚点。",
    ),
    "sheng": (
        "式 (2)、(4) 的热交换更新及图 10。数据声明给出 2024-11-02 访问的公开数据集，"
        "没有指定快照或原始留出编号。",
        "执行 OEAL 的热平衡端口。逐时逐节点放开系数，区分有向、单调混合与互易约束。",
        "提供版本、分组、归一化和 13 维特征定义，绑定三个输出头与一段对齐轨迹后"
        "再核对表 3 与图 12 的评分窗口。",
    ),
    "wrobel": (
        "式 (1)、§6 和表 3 给出台架参数，T₁=T₂=0.203 s，Tc=0.0026 s，"
        "增量编码器分辨率 36,000 脉冲。未取得同步实测日志。",
        "原生机械轴、既有工程观测器与五级指令。转速 ±0.8 pu、轴矩 ±0.6 pu"
        " 和 5 ms 保持来自 OEAL 工程基准。枚举恢复序列并检查拍内峰值。",
        "用时间同步的转速、驱动指令和负载记录检验延迟、观测误差及持续扰动下的安全性。"
        "复验作者控制器还需真实权重、显式分区和更新周期。",
    ),
    "yan": (
        "式 (14)–(16)、§4 与表 1–2。原文在 MTPA 区近似 Ld 恒定且 f、g 不依赖 id。"
        "文末仅说明数据可向作者索取，本轮未外联。",
        "保留正 iq 轴拟合，以两种工程共能补全比较指定路径的瞬时转矩与电压。"
        "沿用 OEAL 转矩、反电动势和平均 SVPWM 内核。",
        "给出至少一个非零 id 工况的二维磁链和微分电感、母线及电压误差预算，"
        "再判别两种补全。实际跟踪还需控制器、驱动延迟和机械负载。",
    ),
}


def boundary(key, info, observations):
    paper, executable, next_gate = BINDING[key]
    uses = key in ("thermal", "sheng")
    measured = uses and observations["mode"] != "none"
    author = measured and key == "thermal"
    missing = list(info["missing"])
    if key == "thermal":
        # The previous catalogue predates the public archive receipt.
        missing = ["独立功率标定和测量误差范围", *missing[1:]]
    return {
        "published": paper, "executable": executable, "next_gate": next_gate, "missing": missing,
        "author_data_used": author, "author_measurements_used": author,
        "observation_source": observations if uses else None,
        "external_observations_used": measured, "dataset_contract": INTAKE if uses else None,
        "original_experiment_verified": False, "hardware_verified": False,
        "source_sha256": info["source_sha256"], "input_sha256": info["component_input_sha256"],
        "sources": info["sources"], "source_kind": "transcription",
    }
