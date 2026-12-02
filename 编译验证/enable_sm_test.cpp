// enable_sm_test.cpp — 关节使能时序状态机（SCL 风格直译）+ 手写单测
// 对应里程碑 3-4 月「单关节收发+使能时序+心跳超时」的桌面验证版：
// 拿到模组组真实协议表后，这里的 TOUT_MS / NACK 次数换成真值即可。
// 纪律（守则第四节第 3 条）：过编译+单测前一律算「未验证」。
#include <cstdint>
#include <cstdio>

// ---- 状态与事件：显式枚举 = SCL 的 CASE 直译 ----
enum class St : uint8_t { IDLE, ENABLING, ENABLED, FAULT };
enum class Ev : uint8_t { NONE, CMD_EN, CMD_DIS, ACK, NACK, TICK };

struct EnableSm {
    St      st       = St::IDLE;
    uint8_t timer_ms = 0;                    // ENABLING 阶段超时计时
    uint8_t nack_cnt = 0;                    // 连续 NACK 计数
    static constexpr uint8_t TOUT_MS    = 200;  // 暂定 200ms，协议表到手后改
    static constexpr uint8_t NACK_LIMIT = 3;    // 连续 3 次 NACK 判故障

    // 每个状态一个 case；每个 case 只认自己关心的事件，其余忽略（杂音免疫）
    St step(Ev ev, uint8_t tick_ms) {
        switch (st) {
        case St::IDLE:
            if (ev == Ev::CMD_EN) { timer_ms = 0; st = St::ENABLING; }
            break;

        case St::ENABLING:
            if (ev == Ev::ACK)          { st = St::ENABLED; }
            else if (ev == Ev::NACK)    { if (++nack_cnt >= NACK_LIMIT) st = St::FAULT; }
            else if (ev == Ev::CMD_DIS) { st = St::IDLE; }
            else if (ev == Ev::TICK) {                      // 超时必有异常分支
                timer_ms += tick_ms;
                if (timer_ms >= TOUT_MS) st = St::FAULT;
            }
            break;

        case St::ENABLED:
            if (ev == Ev::CMD_DIS) { st = St::IDLE; nack_cnt = 0; }
            else if (ev == Ev::NACK) { st = St::FAULT; }    // 运行中回 NACK = 立即故障
            break;

        case St::FAULT:
            if (ev == Ev::CMD_DIS) {                    // 唯一复位路径：显式失能
                st = St::IDLE; nack_cnt = 0; timer_ms = 0;
            }
            break;
        }
        return st;
    }
};

// ---- 手写断言（单测库以后再说，先立闭环）----
#define CHECK(cond) do { ++total; if (!(cond)) { \
    std::printf("  [FAIL] %s (line %d)\n", #cond, __LINE__); return 1; } \
} while (0)

int main() {
    int total = 0;
    std::printf("== enable_sm_test ==\n");

    {   // 1) 正常路径：IDLE → ENABLING → ENABLED → 失能回 IDLE
        EnableSm sm;
        CHECK(sm.st == St::IDLE);
        sm.step(Ev::CMD_EN, 0);
        CHECK(sm.st == St::ENABLING);
        sm.step(Ev::ACK, 0);
        CHECK(sm.st == St::ENABLED);
        sm.step(Ev::CMD_DIS, 0);
        CHECK(sm.st == St::IDLE);
    }
    {   // 2) 使能超时 → FAULT（铁律 2：任何等待都要有超时出口）
        EnableSm sm;
        sm.step(Ev::CMD_EN, 0);
        for (int i = 0; i < 19; ++i) sm.step(Ev::TICK, 10);  // 190ms：还在等
        CHECK(sm.st == St::ENABLING);
        sm.step(Ev::TICK, 10);                               // 200ms：判超时
        CHECK(sm.st == St::FAULT);
        sm.step(Ev::CMD_DIS, 0);                             // FAULT 可复位
        CHECK(sm.st == St::IDLE);
    }
    {   // 3) NACK 三连 → FAULT（重试上限，防止无限重发）
        EnableSm sm;
        sm.step(Ev::CMD_EN, 0);
        sm.step(Ev::NACK, 0);
        sm.step(Ev::NACK, 0);
        CHECK(sm.st == St::ENABLING);                        // 2 次还在重试
        sm.step(Ev::NACK, 0);
        CHECK(sm.st == St::FAULT);                           // 第 3 次判故障
    }
    {   // 4) IDLE 状态对杂音事件完全免疫
        EnableSm sm;
        sm.step(Ev::ACK, 0);
        sm.step(Ev::TICK, 100);
        sm.step(Ev::NACK, 0);
        CHECK(sm.st == St::IDLE);
    }

    std::printf("  [OK] %d checks passed\n", total);
    return 0;
}
