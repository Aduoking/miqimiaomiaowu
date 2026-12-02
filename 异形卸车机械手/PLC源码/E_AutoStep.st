TYPE E_AutoStep :
(
    IDLE        := 0,    // 等启动 (startCmd↑)
    SCAN_MOVE   := 1,    // 移到扫描点[scanIdx] (末端到示教点)
    SCAN_WAIT   := 2,    // 等相机结果: 有货→锁存坐标 / 无货→下一点 / 全空→AGV前进
    DESCEND_Z   := 3,    // 高度轴先到位: (pickX-RETRACT_X, pickZ), X 退让待贴
    FEED        := 4,    // X 慢速进给贴近包裹 (Z 不变), 传感器数≥阈值→停
    SUCTION_ON  := 5,    // 开真空 + 延时 SUCTION_TIME
    LIFT        := 6,    // 抬起 APPROACH_H (保持真空)
    PLACE_MOVE  := 7,    // 到固定放料点上方
    PLACE_Z     := 8,    // 降到放料位
    SUCTION_OFF := 9,    // 关真空释放 + 延时 RELEASE_TIME
    NEXT_SCAN   := 10,   // 扫描点索引+1 → 下一扫描点
    AGV_ADVANCE := 11,   // 8 点全空: 回扫描点0 + AGV 前进, 等 cameraDetect
    AGV_SETTLE  := 12    // AGV 停车稳定延时 → 重新开始扫描
);
END_TYPE
