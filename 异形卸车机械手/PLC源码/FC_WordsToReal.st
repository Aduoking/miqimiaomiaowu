FUNCTION FC_WordsToReal : LREAL
// ============================================================================
// 双保持寄存器拼 32 位浮点 (视觉位姿/关节角数据解析用)
//   Modbus 32 位 REAL 跨 2 个寄存器; 字节序现场可换
//   swap = FALSE: 高字在前 (wHi=低地址寄存器)  → DWORD = wHi<<16 | wLo
//   swap = TRUE : 低字在前 (CDAB)             → DWORD = wLo<<16 | wHi
// 指针 reinterpret 绕过数值转换
// ============================================================================
VAR_INPUT
    wHi  : WORD;
    wLo  : WORD;
    swap : BOOL := FALSE;
END_VAR
VAR
    dw   : DWORD;
    pDW  : POINTER TO DWORD;
    rVal : REAL;
END_VAR

IF swap THEN
    dw := SHL(WORD_TO_DWORD(wLo), 16) OR WORD_TO_DWORD(wHi);
ELSE
    dw := SHL(WORD_TO_DWORD(wHi), 16) OR WORD_TO_DWORD(wLo);
END_IF

pDW := ADR(rVal);
pDW^ := dw;
FC_WordsToReal := rVal;
