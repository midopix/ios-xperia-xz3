# Xperia XZ3 (akatsuki) 构建与刷机清单

> 面向本机 Windows + WSL (Ubuntu-26.04) + GitHub Actions。目标：绕开之前让你红屏的
> `your device is corrupt` 组合（UEFI + 自签名 vbmeta），改用 **Sony ABL 直接加载
> boot_a** 的 shim 方案。仓库里已有的 XZ3 专用补丁和 DTB 都已就位。
>
> ⚠️ **刷 `userdata` 会清空手机现有数据。** 刷机前请备份；`boot_b` 保留原 LineageOS
> 可回退（历史上就是这么恢复的）。

---

## 本机已完成（2026-12-31）

| 项目 | 状态 / 位置 |
|---|---|
| 仓库 | `C:\Users\Admin\WorkBuddy\2026-12-31-07-59-20\ios-xperia-xz3`（`buraczeq46/ios-xperia-xz3`，commit `afd66ea`） |
| XZ3 DTB | `dtb/akatsuki/akatsuki.dtb`（619,847 B，已脱敏）+ `hardware.dtb`（97,411 B） |
| DTB 脱敏工具 | `tools/prepare-akatsuki-dtb.sh` + `tools/redact-dtb.py`（从归档提取并抹掉 serialno/IMEI，`dtb/` 仍在 `.gitignore`，**不要提交**） |
| XZ3 构建脚本 | `tools/build-akatsuki.sh`、`tools/akatsuki.env`（原 fajita 版保留，便于同步上游） |
| ADT 参数 | `tools/mkadt.py` 已改为 XZ3：dram `0xa0000000 + 0xddfa0000`、FB `0x9d400000`、1440×2880 / stride 5760、compatible 含 `sony,akatsuki` |
| 生成物 | `shim/out/akatsuki.adt`（12,788 B，已验证参数正确） |

DTB 内存探测结果（来自 DTB，非猜测）：
- `/memory reg = <0 0x80000000 0 0xfe0a0000>` → 单 bank 4 GiB，**没有** fajita 那种 4 GiB 以上的 highmem，所以 `--highmem` 必须去掉。
- splash 保留区 `0x9d400000 + 0x2400000`（到 `0x9f800000`）；其余保留区都在 `0xa0000000` 以下；`debug@ffb00000` / `ramoops@ffc00000` 是 Linux pstore 区，XNU 不读。
- 于是 ADT 给 XNU 的干净 DRAM = `0xa0000000 .. 0x17e0a0000` 减去顶部 1 MiB panic log → `dram-size = 0xddfa0000`（约 3.47 GiB）。

---

## 步骤 0：备份与设备检查（刷机前才做）

```bash
# Windows 命令行（不是 WSL），工具在 D:\tools\platform-tools\
"D:\tools\platform-tools\adb.exe" devices -l
"D:\tools\platform-tools\adb.exe" reboot bootloader
"D:\tools\platform-tools\fastboot.exe" devices -l
"D:\tools\platform-tools\fastboot.exe" getvar current-slot
"D:\tools\platform-tools\fastboot.exe" getvar unlocked
```

确认 `unlocked: yes`、`current-slot: _a`。当前手机未连接 USB，先插上再执行。

---

## 步骤 1：构建 XNU 内核（GitHub Actions，本机无需 macOS）

本机不是 macOS，无法按 README 本地编内核，走 Actions：

1. 把仓库 fork 到你自己的 GitHub 账号（或直接在本仓库有写权限时操作）。
2. 触发 workflow（`.github/workflows/xnu.yml`）：

   - 参数用默认：`macos_version=13.5`（xnu-8796 / iOS 16 时代）、`kernel_config=DEVELOPMENT`、`machine_config=SWEET`、`keep_going=true`。
   - workflow 在 `macos-15` 上运行（注释说明 Xcode 15 的 iig 才匹配 xnu-8796 的 IORPC ABI）。
3. 构建完成后下载 artifact **`xnu-kernel`**，解压出 `kernel.development.sweet`，放到：

   ```
   C:\Users\Admin\WorkBuddy\2026-12-31-07-59-20\ios-xperia-xz3\xnu\out\kernel.development.sweet
   ```

   （注意：之前唯一一次 Actions 构建是失败的，且 artifact 保留 7 天已过期；本次需重新触发。）

4. 本地校验补丁顺序（WSL 里，不需要真编）：

   ```bash
   python3 tools/check-hunk-counts.py
   ```

---

## 步骤 2：制作 iOS root 镜像（16 GiB HFS+，在 WSL 里）

前置依赖：iPhone X **iOS 16.7.16 (20H392)** 的 IPSW，取出 `OS.dmg`、`SystemOS.dmg`、
`AppOS.dmg`；WSL 里需要 `apfs-fuse`、`hfsprogs`、`rsync`、`sudo`。

> `setup-wsl.sh` 是按 Ubuntu 22.04/24.04 写的，本机是 **Ubuntu-26.04**，先读一遍脚本，
> 按提示装包（尤其 `CONFIG_HFSPLUS_FS` 内核模块那条可能要跳过/改）。

```bash
# WSL 内，把三个 dmg 放到固定位置
bash tools/mkiosroot.sh OS.dmg SYSTEMOS.dmg APPOS.dmg ios16-root.img 16G
bash tools/mk-root-with-gpu.sh --in-place ios16-root.img
```

产出 `ios16-root.img`，最后刷到 `userdata`。

GPU 固件（从 XZ3 的 LineageOS 系统里提取，放到 `~/gpu-fw/`）：

```
a630_gmu.bin   a630_sqe.fw   a630_zap.mdt   a630_zap.b02
```

缺这些文件构建脚本会警告，GPU/Metal 那部分功能不可用（早启动阶段仍能进 console）。

---

## 步骤 3：构建 shim boot.img（WSL 里，已为 XZ3 改好）

```bash
cd /mnt/c/Users/Admin/WorkBuddy/2026-12-31-07-59-20/ios-xperia-xz3   # 按实际 WSL 挂载点调整
bash tools/build-akatsuki.sh
```

脚本会：
1. `tools/mkadt.py` 生成 `shim/out/akatsuki.adt`（无 `--highmem`，XZ3 单 bank）。
2. `tools/mkpayload.py` 打包内核 + ADT + boot args + GPU 固件 blobs。
3. `shim/build.sh` 以 **`SHIM_HDR=1`**（header v1、gzip `Image.gz` + 尾部拼接 DTB）生成
   `shim/out/shim-boot.img`；**Sony ABL 不接受 header v2 + raw Image**。

关键 boot args（已在 `tools/build-akatsuki.sh` 里设好，勿照抄旧版 fajita 的）：
- `sweetts=2` → Atmel mXT640U（XZ3 真实触摸芯片；`sweetts=1` 是 fajita 的 Synaptics RMI4，会没触摸）
- `vig0reprogram=1` → VIG0 重配 xRGB8888 / stride 5760（补丁 0231）
- `sweetfb_noconsole=1 sweetecon=1 sweetlog=1` → 面板 console + 持久日志环
- `rd=ufsroot0 ufsrw=1 rootrw=1 ignition_level=1` → 从 userdata 的 HFS+ 挂载 iOS 根

需要 `aarch64-linux-gnu-gcc`、`mkbootimg`、`cpio`、`gzip`（WSL 里装）。

---

## 步骤 4：刷机（Windows fastboot，按顺序）

把 `shim-boot.img` 和 `ios16-root.img` 复制到 Windows 可见路径，然后：

```bat
D:\tools\platform-tools\fastboot.exe devices
D:\tools\platform-tools\fastboot.exe flash userdata <ios16-root.img 的 Windows 路径>
D:\tools\platform-tools\fastboot.exe flash boot_a <shim-boot.img 的 Windows 路径>
D:\tools\platform-tools\fastboot.exe reboot
```

**关键差异（避免历史红屏）**：
- ✅ 只刷 `boot_a` + `userdata`；**不刷 `vbmeta_a`**，也不用自签名 vbmeta。
- ✅ 保留 `boot_b` 的原 LineageOS 作为回退：`fastboot set_active b` 再 reboot 即可回到 Android。
- ❌ 之前 UniXNU 版就是因为 UEFI + 自签名 `vbmeta_a_signed.img` 触发
  `your device is corrupt, it can't be trusted and will not boot`；这条路线绕开它。

Windows 上的 fastboot 必须用 platform-tools 那个；WSL 里的 `fastboot` 多半也是同一个
Windows 二进制，路径要传 Windows 风格（`D:\...` 或 `/d/...`）。

---

## 步骤 5：读日志（排查启动问题）

面板就是第一 console；`sweetlog=1` 把整个 console 流存在 userdata 末尾的 4 MiB 环里：

```bat
fastboot boot <recovery.img>
adb wait-for-device
adb shell < tools/sweet-log-pull.sh > bootlog.txt
adb reboot bootloader
```

（需要一个 OrangeFox recovery.img；`tools/akatsuki-debug/` 还有 XZ3 USB bootlog / panic
解析 CLI，需 Rust 1.95+，本机目前没有。）

---

## 风险与未决事项

1. **内核构建是最大不确定项**：上游 `funnysky943/ios-akatsuki` 最近一次成功构建是 12-15，
   buraczeq46 这份 fork 自己从未构建。补丁 0216/0217/0231 是否都能干净应用，要看
   Actions 的 "Fail on skipped project patches" 步骤结果；有任何 4 位数补丁被跳过都会让
   workflow 失败，这反而是好事（避免刷到缺功能的核）。
2. **`sweetts=2` 触摸 + `vig0reprogram=1` 显示** 是 XZ3 特有，未在真机验证过这套 shim
   组合；第一次启动建议盯面板 console，出现花屏/无触摸时先调这两个 boot arg。
3. **DTB 脱敏**：`akatsuki.dtb` 里的 serialno/IMEI 已用等长零串替换，FDT 结构校验通过。
   但 DTB 仍含这台设备的其他标定信息（如 `lcdid_adc=853500`），`dtb/` 保持在
   `.gitignore` 里，**不要 `git add -f` 提交**。
4. **备用路线**：若 shim 方案仍红屏或内核编不过，可回退到 `D:\XZ3\akatsuki-archive-2026-11-20\artifacts\`
   里现成的 UniXNU `boot.img`（60 MB）+ `vbmeta_a_signed.img`，但那套历史记录会红屏，
   且需要 `boot_b` 回退。
