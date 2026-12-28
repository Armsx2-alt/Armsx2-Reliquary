#!/usr/bin/env python3
"""Open fixed-size VHD hard disk images. RAW and IMG already work unchanged."""
from pathlib import Path

p = Path("src/pcsx2/DEV9/ATA/ATA_State.cpp")
code = p.read_text(encoding="utf-8")
old = "\t// Open and read the content of the hddid file\n"
new = r'''	// VHD images end in a 512 byte "conectix" footer that is not part of the disk.
	u64 footerBytes = 0;
	if (size >= 512)
	{
		u8 footer[512];
		if (FileSystem::FSeek64(hddImage, size - 512, SEEK_SET) != 0 || std::fread(footer, sizeof(footer), 1, hddImage) != 1)
		{
			Console.Error("DEV9: ATA: Failed to read the end of the HDD image");
			return -1;
		}
		if (std::memcmp(footer, "conectix", 8) == 0)
		{
			// Disk type is big endian at offset 60: 2 = fixed, 3 = dynamic, 4 = differencing
			const u32 type = (footer[60] << 24) | (footer[61] << 16) | (footer[62] << 8) | footer[63];
			if (type != 2)
			{
				Console.Error("DEV9: ATA: Only fixed-size VHD images are supported (type %u)", type);
				return -1;
			}
			footerBytes = 512;
			Console.WriteLn("DEV9: ATA: Fixed VHD image");
		}
		FileSystem::FSeek64(hddImage, 0, SEEK_SET);
	}

'''
if code.count(old) != 1:
    raise SystemExit(f"{p}: expected one hddid comment")
code = code.replace(old, new + old)
old2 = "hddImageSize = static_cast<u64>(size);"
if code.count(old2) != 1:
    raise SystemExit(f"{p}: expected one size assignment")
code = code.replace(old2, "hddImageSize = static_cast<u64>(size) - footerBytes;")
p.write_text(code, encoding="utf-8")
print("Patched fixed VHD support")
