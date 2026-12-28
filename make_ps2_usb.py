#!/usr/bin/env python3
import os
import struct
import sys

DEFAULT_PATH = "/storage/emulated/0/Android/ArmReliquary/hostfs/fat32.img"

def create_ps2_usb_fat32(output_path: str = DEFAULT_PATH, size_mb: int = 2048, volume_label: str = "PS2USB"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    SECTOR_SIZE = 512
    START_LBA = 2048
    RESERVED_SECTORS = 32
    NUM_FATS = 2
    SECTORS_PER_CLUSTER = 8
    MEDIA_DESCRIPTOR = 0xF8

    total_sectors = (size_mb * 1024 * 1024) // SECTOR_SIZE
    part_sectors = total_sectors - START_LBA
    tmp1 = part_sectors - RESERVED_SECTORS
    tmp2 = (256 * SECTORS_PER_CLUSTER) + NUM_FATS
    fat_size = (tmp1 + (tmp2 - 1)) // tmp2
    data_sectors = part_sectors - RESERVED_SECTORS - (NUM_FATS * fat_size)
    total_clusters = data_sectors // SECTORS_PER_CLUSTER

    with open(output_path, "wb") as f:
        f.truncate(total_sectors * SECTOR_SIZE)

        # Sector 0: DOS MBR with 0x0C (FAT32 LBA) partition at LBA 2048
        mbr = bytearray(SECTOR_SIZE)
        struct.pack_into("<I", mbr, 0x1B8, 0x50533255)
        struct.pack_into("<B3sB3sII", mbr, 0x1BE, 0x00, b"\xFE\xFF\xFF", 0x0C, b"\xFE\xFF\xFF", START_LBA, part_sectors)
        struct.pack_into("<H", mbr, 0x1FE, 0xAA55)
        f.seek(0)
        f.write(mbr)

        # Sector 2048 & 2054: FAT32 VBR / BPB
        vbr = bytearray(SECTOR_SIZE)
        vbr[0:3] = b"\xEB\x58\x90"
        vbr[3:11] = b"MSDOS5.0"
        struct.pack_into("<H", vbr, 11, SECTOR_SIZE)
        vbr[13] = SECTORS_PER_CLUSTER
        struct.pack_into("<H", vbr, 14, RESERVED_SECTORS)
        vbr[16] = NUM_FATS
        vbr[21] = MEDIA_DESCRIPTOR
        struct.pack_into("<H", vbr, 24, 63)
        struct.pack_into("<H", vbr, 26, 255)
        struct.pack_into("<I", vbr, 28, START_LBA)
        struct.pack_into("<I", vbr, 32, part_sectors)
        struct.pack_into("<I", vbr, 36, fat_size)
        struct.pack_into("<I", vbr, 44, 2)
        struct.pack_into("<H", vbr, 48, 1)
        struct.pack_into("<H", vbr, 50, 6)
        vbr[64] = 0x80
        vbr[66] = 0x29
        struct.pack_into("<I", vbr, 67, 0x20261228)
        vbr[71:82] = volume_label.upper().ljust(11)[:11].encode("ascii")
        vbr[82:90] = b"FAT32   "
        struct.pack_into("<H", vbr, 510, 0xAA55)

        f.seek(START_LBA * SECTOR_SIZE)
        f.write(vbr)
        f.seek((START_LBA + 6) * SECTOR_SIZE)
        f.write(vbr)

        # Sector 2049 & 2055: FSInfo
        fsinfo = bytearray(SECTOR_SIZE)
        struct.pack_into("<I", fsinfo, 0, 0x41615252)
        struct.pack_into("<I", fsinfo, 484, 0x61417272)
        struct.pack_into("<I", fsinfo, 488, total_clusters - 1)
        struct.pack_into("<I", fsinfo, 492, 3)
        struct.pack_into("<I", fsinfo, 508, 0xAA550000)

        f.seek((START_LBA + 1) * SECTOR_SIZE)
        f.write(fsinfo)
        f.seek((START_LBA + 7) * SECTOR_SIZE)
        f.write(fsinfo)

        # FAT1 & FAT2 headers (Clusters 0, 1, 2)
        fat_header = struct.pack("<III", 0x0FFFFF00 | MEDIA_DESCRIPTOR, 0x0FFFFFFF, 0x0FFFFFFF)
        f.seek((START_LBA + RESERVED_SECTORS) * SECTOR_SIZE)
        f.write(fat_header)
        f.seek((START_LBA + RESERVED_SECTORS + fat_size) * SECTOR_SIZE)
        f.write(fat_header)

    print(f"Created {output_path} ({size_mb} MB)")

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PATH
    mb = int(sys.argv[2]) if len(sys.argv) > 2 else 2048
    create_ps2_usb_fat32(out, mb)
