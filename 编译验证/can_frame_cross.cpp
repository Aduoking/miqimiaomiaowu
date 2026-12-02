// can_frame_cross.cpp — SocketCAN 代码交叉编译验证（目标 Linux，只编译不运行）
// 证明：本地工具链能编 linux/can.h / sys/socket.h 这套真目标头文件，
// JointInterface 协议层写 SocketCAN 代码时，桌面端就能做类型检查。
// 产物 out/can_frame 是 Linux ELF，拷到 IPC / WSL 里即可运行。
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <linux/can.h>
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <net/if.h>

int main() {
    // 目标帧样式：moteus 式 定时目标帧（位置/速度/前馈力矩三字段示意）
    can_frame f{};
    f.can_id  = 0x141;                 // 某关节的 ID（拿到分配表后换成真值）
    f.can_dlc = 8;
    for (uint8_t i = 0; i < 8; ++i) f.data[i] = i;

    std::printf("frame: id=0x%x dlc=%u d0=%u d7=%u\n",
                f.can_id, f.can_dlc, f.data[0], f.data[7]);
    return 0;
}
