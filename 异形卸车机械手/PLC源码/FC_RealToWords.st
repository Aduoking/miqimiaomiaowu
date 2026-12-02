FUNCTION FC_RealToWords : DWORD
// ============================================================================
// 32 位浮点拆双寄存器 (AGV 开环速度写入用, FC_WordsToReal 的逆)
//   返回 DWORD: bit31..16 = wHi, bit15..0 = wLo
//   swap = FALSE: 高字在前 (返回原序, 调用方 [0]=wHi [1]=wLo)
//   swap = TRUE : 低字在前 (返回字交换序, 调用方 [0]=低地址=wLo)
//   与 FC_WordsToReal 的 swap 语义对称
// ============================================================================
VAR_INPUT
    rVal : LREAL;
    swap : BOOL := FALSE;
END_VAR
VAR
    r32   : REAL;
    pDW   : POINTER TO DWORD;
    dw    : DWORD;
END_VAR

r32 := LREAL_TO_REAL(rVal);
pDW := ADR(r32);
dw  := pDW^;

IF swap THEN
    FC_RealToWords := SHL(dw AND 16#FFFF, 16) OR SHR(dw, 16);
ELSE
    FC_RealToWords := dw;
END_IF
