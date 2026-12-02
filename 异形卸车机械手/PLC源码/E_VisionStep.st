TYPE E_VisionStep :
(
    vIDLE          := 0,    // 空闲, 结果保持 (等下次触发)
    vWAIT_CONFIRM  := 1,    // 已写触发=1, 等视觉回确认=1 (超时 2s)
    vWAIT_RESULT   := 2     // 已清触发, 等状态码 2100/2101 (超时 10s)
);
END_TYPE
