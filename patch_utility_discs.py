    # Match the `CDVD.KEY = %02X,%02X,%02X,%02X,%02X,%02X,%02X` line regardless of logger/spacing
    key_print_pat = re.compile(
        r'(CDVD\.KEY\s*=\s*%02X,%02X,%02X,%02X,%02X,%02X,%02X"[^;]+;)'
    )
    hook_after_key = (
        r'\1\n'
        r'\tif ((DiscSerial.starts_with("PBPX-952") || DiscSerial == "SCUS-97395") && arg2 != 75 && arg2 != 3075)\n'
        r'\t{\n'
        r'\t\tcdvd.Key[5] = static_cast<u8>((arg2 >> 8) & 0xFF);\n'
        r'\t\tcdvd.Key[6] = static_cast<u8>(arg2 & 0xFF);\n'
        r'\t\tConsole.WriteLn("[UtilityDisc] Overrode KELF CDVD.KEY = %02X,%02X,%02X,%02X,%02X,%02X,%02X (arg2=%d)",\n'
        r'\t\t\tcdvd.Key[0], cdvd.Key[1], cdvd.Key[2], cdvd.Key[3], cdvd.Key[4], cdvd.Key[5], cdvd.Key[6], arg2);\n'
        r'\t}'
    )
