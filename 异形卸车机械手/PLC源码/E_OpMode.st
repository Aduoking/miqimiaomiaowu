TYPE E_OpMode :
(
    INIT   := 0,    // 上电默认: 等使能+标定+耦合
    MANUAL := 1,    // HMI/3D 直接 JOG/定位
    AUTO   := 2     // 工艺自动循环
);
END_TYPE
