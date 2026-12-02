// ============================================================================
// 分拣机器人小脑 · 协议合同层（A/B 两路线公共件）
// 镜像对象：桥介数物 MotorCmd.msg / MotorState.msg / MotorCmds.msg / MotorStates.msg
// 对照文档：../协议解读_两份ROS2模板.md、../问模组组清单_v2.md
// 状态：⏳ 未编译验证（本机无编译器）；纯声明，无逻辑
// 规则：本文件只放"两帧消息的骨架"——字段名/类型/单位与 msg 逐字段一致，
//       所有 TODO 槽位 = 问模组组清单 v2 的答案，答案回来填空，不改结构。
// SCL 镜像（review 入口）：JointContract_镜像_SCL.scl —— 两边必须一一对应
// ============================================================================
#pragma once
#include <cstdint>
#include <cstddef>

namespace cerebellum::contract {

// ---- mode 枚举：值待模组组答复（清单 #1） ------------------------------
// 模板只给了 uint8 mode，没给编号表。kUndefined 是占位哨兵，不是真实值：
// 阻尼/位置/速度/力矩各是几号、使能失能怎么表达，拿到答案后补全。
enum class JointMode : uint8_t {
    kUndefined = 0xFF,   // TODO(清单#1)：阻尼=? 位置=? 速度=? 力矩=? 使能=?
};

// ---- MotorCmd.msg 的 C++ 镜像（>500Hz 周期下发） ------------------------
struct MotorCmd {
    JointMode mode;   // 控制模式
    float pos;        // 目标位置 [rad]
    float vel;        // 目标速度 [rad/s]
    float tau;        // 前馈力矩 [N·m]
    float kp;         // 位置增益
    float kd;         // 速度/阻尼增益
    // TODO(清单#?)：msg「其余项」里还有什么，逐项补进来
};

// ---- MotorState.msg 的 C++ 镜像（>500Hz 周期回读） ----------------------
struct MotorState {
    JointMode mode;         // 电机模式
    float pos;              // 位置 [rad]
    float vel;              // 速度 [rad/s]
    float tau;              // 扭矩估计 [N·m]
    int8_t temperature;     // 电机温度 [°C]
    // TODO(清单#7)：错误码 / 心跳掉线标志 / 固件版本 / 限位，逐项补进来
};

// ---- 关节规模与身份（下标即关节号） --------------------------------------
// 暂按 M7 拆法：臂 7×2 + 腰 3 + 脖 2 + 手 12×2 = 43，待映射表确认（清单 #6）。
// TODO(清单#3)：灵巧手在不在同一数组/同一话题里？不在则手单开一套合同。
inline constexpr std::size_t kJointCount = 43;

// TODO(清单#6)：下标↔物理关节映射表。到手后展开成显式枚举，
// 例如 LeftShoulderPitch=0, ... LeftWristRoll=6, RightShoulderPitch=7, ...
enum class JointId : uint8_t { kUnmapped = 0xFF };

// ---- 数组级容器（镜像 MotorCmds.msg / MotorStates.msg） ------------------
struct MotorCmds   { MotorCmd   cmds[kJointCount]; };  // Header 在传输层补
struct MotorStates { MotorState states[kJointCount]; };

}  // namespace cerebellum::contract
